"""After changing the website or sender checks: re-score a test set's website and email cases from the saved claims
and saved visits (no AI, nothing opened). A regression check only, never a new score: these sets have been seen.

  python scripts/recheck_saved.py dev|final|final2|final3
"""
import hashlib
import json
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
from check_websites import pages  # noqa: E402
from saydo import web  # noqa: E402
from saydo.agent import sender_check  # noqa: E402

split = sys.argv[1]
tmp = Path(tempfile.mkdtemp())  # own copies of the lookup caches, so several sets can run at once
web.CACHE, web.WIKI = (Path(shutil.copy(f, tmp)) for f in (web.CACHE, web.WIKI))
saved = {r["id"]: r for r in map(json.loads, open(ROOT / f"data/cache/final_test_{split}.jsonl", encoding="utf-8"))}
seen = pages()
n = {"harmful": [0, 0, 0], "harmless": [0, 0, 0]}  # cases, warned before, warned now
CHECKED = {"two_codes", "sticker"}
for c in map(json.loads, open(ROOT / f"data/benchmark/{split}/cases.jsonl", encoding="utf-8")):
    old = saved[c["id"]]
    claim, was = old["claim"] or {}, old["verdict"]
    if c["kind"] == "website":
        f = ROOT / "data/snapshots" / hashlib.sha1(c["qr_text"].encode()).hexdigest()[:12] / "result.json"
        page = json.loads(f.read_text(encoding="utf-8")) if split in ("final2", "final3") and f.exists() else seen.get(c["qr_text"])
        found = web.check_website(c["qr_text"], claim.get("org"), page)
        found += [web.Finding(**f) for f in old["findings"] if any(k in f["code"] for k in CHECKED)]
    else:
        found = [web.Finding(**f) for f in old["findings"] if f["code"] != "sender_not_brand"]
    if s := sender_check(claim):
        found.append(s)
    now = web.verdict(found)
    k = n[c["label"]]
    k[0] += 1
    k[1] += was in ("Stop", "Caution") and was not in c["acceptable"] if c["label"] == "harmless" else was in ("Stop", "Caution")
    k[2] += now in ("Stop", "Caution") and now not in c["acceptable"] if c["label"] == "harmless" else now in ("Stop", "Caution")
    if now != was:
        print(f"{c['id']} {c['label']} {was} -> {now} | {claim.get('org')} | {c['qr_text'][:60]} | {','.join(f.code for f in found if f.level != 'ok')}")
print(split, {k: f"{v[0]} cases, wrong/caught before {v[1]}, now {v[2]}" for k, v in n.items()})
shutil.rmtree(tmp)
