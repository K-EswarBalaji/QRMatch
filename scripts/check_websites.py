"""Score the website checks on the dev test collection and write reports/website_checks.md.

  python scripts/check_websites.py

Each website case is checked twice: with the brand its poster claims, and with no claim at all
(a bare sticker), to show what the website checks find on their own. Saved safe-box visits are used
when the link was visited. Dev set only: the final set stays locked until phase 6.
"""
import collections
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from saydo.web import check_website, load_blocklist, verdict  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SNAP = ROOT / "data" / "snapshots"


def pages():
    latest = {}
    for line in open(SNAP / "index.jsonl", encoding="utf-8"):
        r = json.loads(line)
        latest[r["url"]] = r
    out = {}
    for url, r in latest.items():
        f = SNAP / r["folder"] / "result.json"
        if r["saved"] and f.exists():
            out[url] = json.loads(f.read_text(encoding="utf-8"))
    return out


def main():
    cases = [c for c in map(json.loads, open(ROOT / "data/benchmark/dev/cases.jsonl", encoding="utf-8"))
             if c["kind"] == "website"]
    seen, block = pages(), load_blocklist()
    lines = ["# Website checks on the dev test collection", "",
             f"{len(cases)} website cases; {sum(c['qr_text'] in seen for c in cases)} have a saved safe-box visit "
             f"(real links only). Blocklist: {len(block)} links.", "",
             "**Read with care.** (1) Every harmful dev case names a brand, and SayDo's brand list includes all dev brands, "
             "so 'with the claim' is the easy case; the locked final set uses brands SayDo doesn't know. "
             "(2) Made-up harmful links point to names nobody has registered, so 'unregistered' catches them; a real scam "
             "would register its name, so no-claim scores on made-up links are too kind. "
             "(3) The free OpenPhish feed keeps only the latest 300 links, so a blocklist downloaded today shares no link "
             "with yesterday's test links; it only helps if refreshed often.", ""]
    for mode in ("with the poster's claim", "no claim (bare sticker)"):
        rows, fired, wrong = collections.Counter(), collections.defaultdict(collections.Counter), []
        for c in cases:
            org = c["claim"]["org"] if mode.startswith("with") else None
            f = check_website(c["qr_text"], org, seen.get(c["qr_text"]), block)
            v = verdict(f)
            src = c["link_source"]
            rows[(c["label"], src, v)] += 1
            for x in f:
                if x.level != "ok":
                    fired[x.code][c["label"]] += 1
            if v not in c["acceptable"]:
                wrong.append((c, v, f))
        lines += [f"## {mode}", "", "| case | links | Stop | Caution | Can't tell | Safe | right |", "|---|---|---|---|---|---|---|"]
        for label, src in sorted({(l, s) for l, s, _ in rows}):
            n = {v: rows[(label, src, v)] for v in ("Stop", "Caution", "Can't tell", "Safe")}
            right = n["Safe"] if label == "harmless" else n["Stop"] + n["Caution"]
            lines.append(f"| {label}, {src} | {sum(n.values())} | {n['Stop']} | {n['Caution']} | {n["Can't tell"]} | {n['Safe']} | {right} |")
        lines += ["", "| warning sign | harmful cases | harmless cases |", "|---|---|---|"]
        lines += [f"| {k} | {v['harmful']} | {v['harmless']} |" for k, v in sorted(fired.items(), key=lambda kv: -sum(kv[1].values()))]
        lines += ["", f"Not right: {len(wrong)} (a 'Can't tell' counts as not right)", ""]
        for c, v, f in wrong:
            lines.append(f"- {c['id']} {c['label']} `{c['qr_text'][:70]}` claims {c['claim']['org'] if mode.startswith('with') else '-'}"
                         f" -> {v}: " + "; ".join(x.why for x in f if x.level != "ok")[:300])
        lines.append("")
    (ROOT / "reports" / "website_checks.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
