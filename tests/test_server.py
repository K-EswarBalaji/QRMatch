import time
from pathlib import Path

from fastapi.testclient import TestClient

from saydo import server

client = TestClient(server.app)
DEV = Path(__file__).resolve().parents[1] / "data" / "benchmark" / "dev" / "files"


def test_rejects_unknown_files_and_path_tricks():
    assert client.post("/api/scan", files={"file": ("run.exe", b"MZ", "application/octet-stream")}).status_code == 415
    assert client.get("/api/scan/..%2F..%2Fsaydo").status_code == 404
    assert client.get("/api/scan/x/page.html").status_code == 404  # only the two safe-box pictures can be fetched


def test_scan_payment_photo_end_to_end():
    server.state["safebox"] = False  # a payment code needs no visit
    sid = client.post("/api/scan", files={"file": ("p.jpg", (DEV / "dev-0017.jpg").read_bytes(), "image/jpeg")}).json()["id"]
    for _ in range(120):
        r = client.get(f"/api/scan/{sid}").json()
        if "verdict" in r:
            break
        time.sleep(1)
    assert r["verdict"] == "Stop" and "Fatima Shaikh" in r["reason"]
    assert client.get("/").status_code == 200 and "QRMatch" in client.get("/").text


def test_key_needed_on_shared_network():
    server.state["key"] = "k123"
    try:
        assert client.post("/api/scan", files={"file": ("a.jpg", b"x", "image/jpeg")}).status_code == 401
        client.cookies.set("saydo_key", "k123")
        assert client.get("/api/scan/nope").status_code == 404  # key accepted, scan simply doesn't exist
    finally:
        server.state["key"] = None
        client.cookies.clear()
