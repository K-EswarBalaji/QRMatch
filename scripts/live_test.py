"""Live test: fetch phishing links that were reported in the last hours, visit them at once in the safe box,
and check them with no poster claim (a bare QR sticker). Popular websites from the Tranco list are the
harmless side, to count false alarms.

  python scripts/live_test.py [--harmful 60] [--harmless 40] [--workers 4]

Writes data/live/<time>/results.jsonl and reports/live_<time>.md. The blocklist is not used:
it would be the same feed the harmful links come from.
"""
import argparse
import collections
import datetime
import io
import json
import random
import sys
import threading
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from saydo.web import check_website, verdict  # noqa: E402
from snapshot_links import docker_cmd, lan_block, visit  # noqa: E402

FEED = "https://openphish.com/feed.txt"
TRANCO = "https://tranco-list.eu/top-1m.csv.zip"


def harmless_sites(n, rnd):
    z = zipfile.ZipFile(io.BytesIO(requests.get(TRANCO, timeout=120).content))
    top = [line.split(",")[1].strip() for line in z.read("top-1m.csv").decode().splitlines()[:20000]]
    return [f"https://{d}/" for d in rnd.sample(top, n)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--harmful", type=int, default=60)
    ap.add_argument("--harmless", type=int, default=40)
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    stamp = datetime.datetime.now().strftime("%Y-%m-%d_%H%M")
    out = ROOT / "data" / "live" / stamp
    out.mkdir(parents=True, exist_ok=True)
    rnd = random.Random(stamp)

    fetched = time.time()
    feed = [u.strip() for u in requests.get(FEED, timeout=60, headers={"User-Agent": "saydo-research"}).text.splitlines()
            if u.startswith("http")]
    (out / "feed.txt").write_text("\n".join(feed) + "\n", encoding="utf-8")
    # links from earlier live runs are left out, so each run is checked on links SayDo was never tuned on
    used = {json.loads(l)["url"] for f in (ROOT / "data" / "live").glob("*/results.jsonl") for l in open(f, encoding="utf-8")}
    fresh = [u for u in feed if u not in used]
    links = [(u, "harmful") for u in rnd.sample(fresh, min(a.harmful, len(fresh)))]
    links += [(u, "harmless") for u in harmless_sites(a.harmless + len(used), rnd) if u not in used][:a.harmless]
    print(f"feed: {len(feed)} links, {len(fresh)} not used before; visiting {len(links)}")

    docker, to_mount = docker_cmd()
    lan_block(to_mount)

    lock = threading.Lock()  # the website-age cache is one file; check one link at a time

    def one(item):
        url, label = item
        started = time.time()
        folder, note = visit(url, docker, to_mount)
        f = folder / "result.json"
        page = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {"error": note}
        with lock:
            found = check_website(url, None, page)
        return {"url": url, "label": label, "folder": folder.name, "minutes_after_fetch": round((started - fetched) / 60, 1),
                "seconds": round(time.time() - started, 1), "verdict": verdict(found),
                "findings": [x.code for x in found if x.level != "ok"], "title": page.get("title"), "error": page.get("error")}

    rows = []
    with ThreadPoolExecutor(a.workers) as pool, open(out / "results.jsonl", "w", encoding="utf-8") as fo:
        for i, r in enumerate(pool.map(one, links), 1):
            rows.append(r)
            fo.write(json.dumps(r) + "\n")
            print(f"[{i}/{len(links)}] {r['label']:8} {r['verdict']:10} {r['url'][:60]}  {','.join(r['findings'])[:60]}")
    report(rows, stamp)


def report(rows, stamp):
    by = collections.defaultdict(collections.Counter)
    fired = collections.defaultdict(collections.Counter)
    for r in rows:
        by[r["label"]][r["verdict"]] += 1
        for c in set(r["findings"]):
            fired[c][r["label"]] += 1
    n = {k: sum(v.values()) for k, v in by.items()}
    secs = sorted(r["seconds"] for r in rows)
    out = [f"# Live test {stamp}", "",
           "Phishing links from the OpenPhish feed, visited minutes after it was downloaded, checked with no poster claim. "
           "Harmless side: random sites from the Tranco top 20,000 (some are infrastructure names with no home page).", "",
           "| | Stop | Caution | Can't tell | Safe |", "|---|---|---|---|---|"]
    for k in ("harmful", "harmless"):
        out.append(f"| {k} ({n.get(k, 0)}) | " + " | ".join(str(by[k][v]) for v in ("Stop", "Caution", "Can't tell", "Safe")) + " |")
    out += ["", f"Visit time per link: median {secs[len(secs) // 2]} s, slowest {secs[-1]} s. "
            f"Last visit started {max(r['minutes_after_fetch'] for r in rows)} min after the feed was downloaded.", "",
            "| warning sign | harmful | harmless |", "|---|---|---|"]
    out += [f"| {c} | {v['harmful']} | {v['harmless']} |" for c, v in sorted(fired.items(), key=lambda kv: -sum(kv[1].values()))]
    out += ["", "## Not right", ""]
    out += [f"- {r['label']} {r['verdict']} `{r['url'][:80]}` {r['title'] or r['error'] or ''}"[:200]
            for r in rows if (r["label"] == "harmful") == (r["verdict"] in ("Safe", "Can't tell"))]
    (ROOT / "reports" / f"live_{stamp}.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    print("\n".join(out[:12]))


if __name__ == "__main__":
    main()
