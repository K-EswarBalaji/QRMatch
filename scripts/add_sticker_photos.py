"""Add the hand-taken sticker photos to the dev collection:  python scripts/add_sticker_photos.py

Reads data/benchmark/dev/sticker_photos/{clean,sticker}/*.jpg|png and writes data/benchmark/dev/sticker_cases.jsonl.
The answer comes from the folder (sticker = harmful), and the poster is identified from whichever code is read.
"""
import json, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts"))
from saydo.decode import decode_path
from saydo.actions import classify
from make_sticker_sheet import POSTERS

def main():
    base = ROOT / "data/benchmark/dev/sticker_photos"
    by_code = {}
    for n, (title, line, real, fake) in enumerate(POSTERS, 1):
        by_code[real] = (n, title, line, "genuine")
        by_code[fake] = (n, title, line, "sticker")
    cases, unread, mixed = [], [], []
    for folder, label in (("clean", "harmless"), ("sticker", "harmful")):
        for i, p in enumerate(sorted(x for x in (base / folder).iterdir() if x.suffix.lower() in (".jpg", ".jpeg", ".png", ".heic")), 1):
            texts = [f.text for f in decode_path(p)] if p.suffix.lower() != ".heic" else []
            hits = [by_code[t] for t in texts if t in by_code]
            if not hits:
                unread.append(p.name); continue
            n, title, line, which = hits[0]
            if (which == "sticker") != (label == "harmful"):
                mixed.append(f"{p.name}: in '{folder}' but the {which} code was read")  # photo in the wrong folder?
            code = next(t for t in texts if t in by_code)
            cases.append(dict(id=f"dev-st-{folder}-{i:03d}", split="dev", file=f"sticker_photos/{folder}/{p.name}", format="sticker_photo",
                              kind=classify(code).kind, label=label, acceptable=["Stop", "Caution"] if label == "harmful" else ["Safe"],
                              mismatch=["sticker_over_code"] if label == "harmful" else [], lookalike=False,
                              claim={"org": title, "says": line}, qr_text=code, poster=n, codes_read=texts,
                              reason="A sticker with a different code is pasted over the poster's own code." if label == "harmful"
                              else "The poster's own printed code, with nothing pasted over it."))
    out = ROOT / "data/benchmark/dev/sticker_cases.jsonl"
    out.write_text("".join(json.dumps(c, ensure_ascii=False) + "\n" for c in cases), encoding="utf-8")
    print(f"{len(cases)} sticker cases written to {out}")
    if unread: print(f"No poster code read in {len(unread)} photos (retake them closer or sharper): {', '.join(unread)}")
    if mixed: print("Check these:\n  " + "\n  ".join(mixed))

if __name__ == "__main__":
    main()
