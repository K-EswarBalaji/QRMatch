"""Small-shop test: do genuine small businesses' own websites get a wrong warning?
Random Indian shops, cafes, restaurants, clinics and hotels from OpenStreetMap that list a name and a website
(chains left out). The claim is the business name, as printed on a poster; every link is opened in the safe box.

  python scripts/small_shop_test.py [--n 60] [--workers 4] [--seed 1]

Businesses used by an earlier run are skipped. Writes data/live/shops_<seed>.jsonl and reports/small_shops_<seed>.md.
"""
import argparse
import collections
import json
import random
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit

import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
from saydo.web import check_website, site, verdict  # noqa: E402
from snapshot_links import docker_cmd, lan_block, visit  # noqa: E402

NOPE = "Can't tell"
POOL = ROOT / "data" / "cache" / "osm_shops.json"
QUERY = """[out:json][timeout:170];area["ISO3166-1"="IN"][admin_level=2]->.a;
(nwr["shop"]["website"]["name"][!"brand"](area.a);
 nwr["amenity"~"^(cafe|restaurant|clinic|dentist)$"]["website"]["name"][!"brand"](area.a);
 nwr["tourism"~"^(hotel|guest_house)$"]["website"]["name"][!"brand"](area.a););out tags;"""


def pool():
    if not POOL.exists():
        r = requests.post("https://overpass-api.de/api/interpreter", data={"data": QUERY}, timeout=180,
                          headers={"User-Agent": "saydo-research/1.0"})
        r.raise_for_status()
        POOL.write_text(json.dumps([e["tags"] for e in r.json()["elements"]]), encoding="utf-8")
    seen, out = collections.Counter(), []
    for t in json.loads(POOL.read_text(encoding="utf-8")):
        url = t["website"].split(";")[0].strip()
        url = url if url.startswith("http") else "https://" + url
        name = t.get("name:en") or t["name"]
        host = urlsplit(url).hostname or ""
        if "." in host and name.isascii():
            out.append((name, url, site(host)[0]))
            seen[site(host)[0]] += 1
    return sorted({o: (n, u) for n, u, o in out if seen[o] == 1}.values())  # one owner on many places = a chain or a portal


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=60)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--seed", type=int, default=1)
    a = ap.parse_args()
    out = ROOT / "data" / "live" / f"shops_{a.seed}.jsonl"
    used = {json.loads(l)["url"] for f in out.parent.glob("shops_*.jsonl") if f != out for l in open(f, encoding="utf-8")}
    shops = [s for s in pool() if s[1] not in used]
    print(len(shops), "businesses to pick from")
    docker, to_mount = docker_cmd()
    lan_block(to_mount)
    lock = threading.Lock()  # the lookup caches are single files

    def one(s):
        name, url = s
        folder, note = visit(url, docker, to_mount)
        f = folder / "result.json"
        page = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {"error": note}
        with lock:
            found = check_website(url, name, page)
        return {"name": name, "url": url, "folder": folder.name, "verdict": verdict(found), "title": page.get("title"),
                "findings": [[x.level, x.code, x.why] for x in found]}

    rows = []
    with ThreadPoolExecutor(a.workers) as ex, open(out, "w", encoding="utf-8") as fo:
        for r in ex.map(one, random.Random(a.seed).sample(shops, a.n)):
            rows.append(r)
            fo.write(json.dumps(r) + "\n")
            fo.flush()
            print(r["verdict"], "|", r["name"], "|", r["url"][:70], "|", ",".join(c for l, c, _ in r["findings"] if l != "ok"), flush=True)
    c = collections.Counter(r["verdict"] for r in rows)
    text = [f"# Small-shop test, seed {a.seed}", "", f"{len(rows)} genuine small businesses in India (OpenStreetMap), claim = the business name.", "",
            "| Safe | Caution | Stop | Can't tell |", "|---|---|---|---|", f"| {c['Safe']} | {c['Caution']} | {c['Stop']} | {c[NOPE]} |", ""]
    text += [f"- {r['verdict']}: {r['name']} `{r['url'][:80]}` " + "; ".join(w for l, _, w in r["findings"] if l in ("stop", "caution"))
             for r in rows if r["verdict"] in ("Stop", "Caution")]
    (ROOT / "reports" / f"small_shops_{a.seed}.md").write_text("\n".join(text) + "\n", encoding="utf-8")
    print(c)


if __name__ == "__main__":
    main()
