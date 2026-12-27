"""Download today's public phishing / malware link lists into data/blocklists/ (one file per list per day).

  python scripts/fetch_blocklists.py
"""
import datetime
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
# URLhaus (malware links) needs a free abuse.ch Auth-Key since 21 Oct 2026; add it here once one is made
LISTS = {"openphish": "https://openphish.com/feed.txt"}


def main():
    day = datetime.date.today().isoformat()
    out = ROOT / "data" / "blocklists"
    out.mkdir(parents=True, exist_ok=True)
    for name, url in LISTS.items():
        r = requests.get(url, timeout=60, headers={"User-Agent": "saydo-research"})
        r.raise_for_status()
        links = [u.strip() for u in r.text.splitlines() if u.startswith("http")]
        assert links, f"{name}: no links in the download"
        (out / f"{name}_{day}.txt").write_text("\n".join(links) + "\n", encoding="utf-8")
        print(f"{name}: {len(links)} links")


if __name__ == "__main__":
    main()
