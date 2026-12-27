"""Visit every real link in the benchmark once, inside the safe box, and keep what it showed.

Real phishing links die within days, so this saves each page while it still works.
Each link gets a fresh container that is thrown away after one visit.

  python scripts/snapshot_links.py            # all real links not yet saved
  python scripts/snapshot_links.py --build    # build the safe-box image first
  python scripts/snapshot_links.py --url https://example.com   # one link, for a quick test
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from saydo.safebox import DISTRO, IMAGE, NETWORK, OUT, docker_cmd, lan_block, visit  # noqa: E402,F401
REAL = {"openphish", "mendeley"}


def real_links():
    links = {}
    for split in ("dev", "final"):
        for line in open(ROOT / "data" / "benchmark" / split / "cases.jsonl", encoding="utf-8"):
            c = json.loads(line)
            if c.get("link_source") in REAL:
                links.setdefault(c["qr_text"], {"label": c["label"], "source": c["link_source"],
                                                "cases": []})["cases"].append(c["id"])
    return links


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--url")
    ap.add_argument("--again", action="store_true", help="re-visit links already saved")
    a = ap.parse_args()
    docker, to_mount = docker_cmd()
    if a.build:
        subprocess.run(docker + ["build", "-t", IMAGE, to_mount(str(ROOT / "sandbox"))], check=True)
    lan_block(to_mount)

    links = {a.url: {"label": "?", "source": "manual", "cases": []}} if a.url else real_links()
    index = OUT / "index.jsonl"
    done = set()
    if index.exists() and not a.again:
        # only saved visits count, so a Docker failure doesn't mark links as done
        done = {r["url"] for r in map(json.loads, open(index, encoding="utf-8")) if r["saved"]}
    todo = [u for u in links if u not in done]
    print(f"{len(links)} links, {len(todo)} to visit")
    for i, url in enumerate(todo, 1):
        folder, note = visit(url, docker, to_mount)
        saved = (folder / "result.json").exists()
        with open(index, "a", encoding="utf-8") as f:
            f.write(json.dumps({"url": url, "folder": folder.name, "saved": saved, **links[url]}) + "\n")
        print(f"[{i}/{len(todo)}] {'ok ' if saved else 'FAIL'} {url[:70]}  {note[:120]}")


if __name__ == "__main__":
    main()
