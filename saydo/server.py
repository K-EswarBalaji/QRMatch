"""The SayDo server the phone app talks to.

  python -m saydo.server [--host 0.0.0.0] [--port 8000]

POST /api/scan (a photo, screenshot, PDF or .eml) starts a scan and returns its id; GET /api/scan/{id} returns
'running' or the result. POST /share is the phone's "Share to SayDo" target. Scans run in the background
because reading the claim and visiting the link take 10-25 s. Uploads are untrusted: size-limited, only known
file types, saved under a name the server picks, never run.
"""
import argparse
import json
import os
import secrets
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from saydo import agent, safebox

ROOT = Path(__file__).resolve().parents[1]
SCANS = ROOT / "data" / "scans"
STATIC = Path(__file__).resolve().parent / "static"
TYPES = {".jpg", ".jpeg", ".png", ".webp", ".pdf", ".eml"}
MAX_BYTES = 15 * 2**20
PICTURES = {"screenshot.png", "after_click.png"}  # the only files the app may fetch back from a safe-box visit

app = FastAPI(title="QRMatch")
jobs = ThreadPoolExecutor(2)  # the laptop runs one AI model; more scans at once would only queue inside it
state = {"safebox": False, "key": None}  # key: set when other devices may connect (--host 0.0.0.0)
progress = {}  # scan id -> steps finished so far, while the scan runs


@app.middleware("http")
async def need_key(request: Request, call_next):
    """On a shared network (college Wi-Fi) only the phone that opened the link with the key may scan."""
    path = request.url.path
    if state["key"] and (path.startswith("/api/scan") or path == "/share"):
        if not secrets.compare_digest(request.cookies.get("saydo_key", ""), state["key"]):
            return JSONResponse({"detail": "Open QRMatch with the link the laptop printed (it carries a key)."}, status_code=401)
    return await call_next(request)


def blank(png):
    """Heavy sites can still be white when the safe box takes its picture; showing that helps nobody."""
    im = cv2.imread(str(png), cv2.IMREAD_GRAYSCALE)
    return im is None or im.std() < 3


def run(scan_id, path):
    folder = path.parent
    visit = (lambda url: safebox.open_link(url, out=folder)) if state["safebox"] else None
    try:
        r = agent.scan(path, visit=visit, on_step=lambda s: progress.__setitem__(scan_id, s))
        for s in r.get("steps", []):  # tell the app whether the safe box took a picture of the page
            if s["tool"] == "safe_visit":
                r["pictures"] = sorted(p.name for p in folder.glob("*/*.png") if p.name in PICTURES and not blank(p))
    except Exception:  # a scan that crashes must still answer the phone
        traceback.print_exc()
        r = {"verdict": "Can't tell", "reason": "QRMatch hit a problem while checking this. Please try again.", "steps": []}
    r["id"], r["finished"] = scan_id, time.time()
    (folder / "result.json").write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
    progress.pop(scan_id, None)


async def start(file: UploadFile):
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in TYPES:
        raise HTTPException(415, "Send a photo, screenshot, PDF or email (.eml).")
    data = await file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "That file is too big (15 MB at most).")
    scan_id = time.strftime("%Y%m%d-%H%M%S-") + secrets.token_hex(3)
    folder = SCANS / scan_id
    folder.mkdir(parents=True)
    path = folder / f"input{suffix}"
    path.write_bytes(data)
    jobs.submit(run, scan_id, path)
    return scan_id


def folder_of(scan_id):
    folder = (SCANS / scan_id).resolve()
    if folder.parent != SCANS.resolve() or not folder.is_dir():  # no ../ tricks
        raise HTTPException(404, "No such scan.")
    return folder


@app.post("/api/scan")
async def scan(file: UploadFile = File(...)):
    return {"id": await start(file)}


@app.get("/api/scan/{scan_id}")
def result(scan_id: str):
    f = folder_of(scan_id) / "result.json"
    if f.exists():
        return json.loads(f.read_text(encoding="utf-8"))
    return {"id": scan_id, "status": "running", "steps": progress.get(scan_id, [])}


@app.get("/api/scan/{scan_id}/{name}")
def picture(scan_id: str, name: str):
    if name not in PICTURES:
        raise HTTPException(404, "No such picture.")
    found = sorted(folder_of(scan_id).glob(f"*/{name}"))
    if not found:
        raise HTTPException(404, "No such picture.")
    return FileResponse(found[0], media_type="image/png")


@app.post("/share")
async def share(file: UploadFile = File(...)):
    """Android's share sheet posts the shared picture here (manifest share_target); show its result page."""
    return RedirectResponse(f"/?id={await start(file)}", status_code=303)


@app.get("/api/health")
def health():
    return {"ok": True, "safebox": state["safebox"]}


app.mount("/", StaticFiles(directory=STATIC, html=True), name="app")


def main():
    import uvicorn
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1", help="0.0.0.0 to let a phone on the same network connect")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--no-safebox", action="store_true", help="check links without opening them")
    a = ap.parse_args()
    SCANS.mkdir(parents=True, exist_ok=True)
    if a.host not in ("127.0.0.1", "localhost"):
        import socket
        state["key"] = os.environ.get("SAYDO_KEY") or secrets.token_urlsafe(8)  # SAYDO_KEY keeps the phone link across restarts
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))  # no packet is sent; this only asks which network card would be used
        print(f"\nOn your phone (same Wi-Fi), open:  http://{s.getsockname()[0]}:{a.port}/?key={state['key']}\n", flush=True)
    if not a.no_safebox:
        try:
            safebox.lan_block(safebox.docker_cmd()[1])
            state["safebox"] = True
        except Exception as e:  # Docker or WSL not running: still scan, just without visiting links
            print("Safe box not available, links will be checked without opening them:", e)
    uvicorn.run(app, host=a.host, port=a.port)


if __name__ == "__main__":
    main()
