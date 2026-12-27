"""Summarise saved safe-box visits into reports/snapshots.md:  python scripts/snapshot_report.py"""
import collections
import json
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
SNAP = ROOT / "data" / "snapshots"
# hosting companies' takedown / missing-page notices, seen on day-old phishing links
GONE = ["suspected phishing", "site not found", "page not found", "deployment unavailable",
        "deployment has been disabled", "this site has been suspended"]
SECRETS = {"password", "card", "otp", "upi_pin"}


def status(res):
    if res.get("error") or (res.get("final_url") or "").startswith("chrome-error"):
        return "dead"
    seen = ((res.get("title") or "") + " " + (res.get("text") or "")[:300]).lower()
    gone = any(g in seen for g in GONE) or "404" in (res.get("title") or "")  # 404 in body text is too loose
    return "taken down" if gone else "live"


def rows():
    latest = {}
    for line in open(SNAP / "index.jsonl", encoding="utf-8"):
        r = json.loads(line)
        latest[r["url"]] = r  # a re-visit replaces the earlier one
    for r in latest.values():
        f = SNAP / r["folder"] / "result.json"
        res = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {"error": "no result"}
        start, end = urlsplit(r["url"]).hostname, urlsplit(res.get("final_url") or "").hostname
        yield {**r, **res,
               "status": status(res),
               "moved_host": bool(end) and end != start,
               # first page plus the page after the one click
               "asks": sorted(set(res.get("asks_for", [])) | set((res.get("click") or {}).get("asks_for", []))),
               "redirects": max(len(res.get("hops", [])) - 1, 0)}


def main():
    by = collections.defaultdict(list)
    for r in rows():
        by[r["label"]].append(r)
    out = ["# Safe-box visits of real benchmark links", "",
           "| | harmful | harmless |", "|---|---|---|"]
    def line(name, fn):
        out.append(f"| {name} | " + " | ".join(
            f"{sum(map(fn, by[k]))} / {len(by[k])}" for k in ("harmful", "harmless")) + " |")
    line("dead (no answer, bad address)", lambda r: r["status"] == "dead")
    line("taken down / warning page", lambda r: r["status"] == "taken down")
    line("live page", lambda r: r["status"] == "live")
    line("ended on a different website", lambda r: r["moved_host"])
    line("clicked a main button", lambda r: bool((r.get("click") or {}).get("button")))
    line("asks for a password", lambda r: "password" in r["asks"])
    line("asks for card / OTP / UPI PIN", lambda r: bool({"card", "otp", "upi_pin"} & set(r["asks"])))
    line("asks for any login id", lambda r: "login_id" in r["asks"])
    line("asks for personal details (name, birth date, ID)", lambda r: "personal" in r["asks"])
    line("secret asked only after the click", lambda r: bool(SECRETS & set(r["asks"]) - set(r.get("asks_for", []))))
    line("tried to push a download", lambda r: bool(r.get("downloads")))
    out += ["", "## Every link", "", "| label | status | link | final site | button clicked | asks for | error |", "|---|---|---|---|---|---|---|"]
    for k in ("harmful", "harmless"):
        for r in by[k]:
            out.append(f"| {k} | {r['status']} | `{r['url'][:60]}` | {urlsplit(r.get('final_url') or '').hostname or ''} | "
                       f"{(r.get('click') or {}).get('button') or ''} | {', '.join(r['asks'])} | {(r.get('error') or '')[:50]} |")
    (ROOT / "reports" / "snapshots.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    print("\n".join(out[:13]))


if __name__ == "__main__":
    main()
