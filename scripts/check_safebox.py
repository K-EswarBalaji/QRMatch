"""Prove the safe box is still sealed and still sees forms hidden behind a button.

  python scripts/check_safebox.py

1. a server on the laptop (WSL) must be unreachable from the box, the internet reachable;
2. a fake "Start Verification" page must show a password form only after the one click.
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from snapshot_links import DISTRO, IMAGE, NETWORK, docker_cmd, lan_block  # noqa: E402

PROBE = """
import socket, sys
def ok(h, p):
    try: socket.create_connection((h, p), timeout=4).close(); return True
    except OSError: return False
print(ok(sys.argv[1], 8765), ok("example.com", 443))
"""
FAKE = ('data:text/html,<title>Meta Verified</title><button style="padding:20px" onclick="document.body.innerHTML='
        '%27<form><input name=email><input type=password name=pass></form>%27">Start Verification</button>')


def main():
    docker, to_mount = docker_cmd()
    lan_block(to_mount)
    wsl_ip = subprocess.run(["wsl", "-d", DISTRO, "--exec", "hostname", "-I"],
                            capture_output=True, text=True).stdout.split()[0]
    # a listener that stops by itself, so nothing is left running
    server = subprocess.Popen(["wsl", "-d", DISTRO, "--exec", "timeout", "40", "python3", "-m", "http.server",
                               "8765", "--bind", "0.0.0.0"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        laptop = subprocess.run(docker + ["run", "--rm", "--entrypoint", "python", "--network", "bridge", IMAGE,
                                          "-c", PROBE, wsl_ip], capture_output=True, text=True).stdout.split()
        out = subprocess.run(docker + ["run", "--rm", "--entrypoint", "python", "--network", NETWORK, IMAGE,
                                       "-c", PROBE, wsl_ip], capture_output=True, text=True).stdout.split()
    finally:
        server.wait()
    assert laptop[0] == "True", f"test server not reachable even on the normal network, test is broken: {laptop}"
    assert out == ["False", "True"], f"safe box network wrong (laptop reachable, internet reachable) = {out}"
    print("ok  network: laptop blocked, internet open")

    with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parents[1] / "data") as d:
        subprocess.run(docker + ["run", "--rm", "--network", NETWORK, "--read-only", "--tmpfs", "/tmp",
                                 "--tmpfs", "/home/visitor", "--cap-drop", "ALL", "--shm-size", "512m",
                                 "-v", f"{to_mount(d)}:/out", IMAGE, FAKE], capture_output=True, timeout=90)
        r = json.loads((Path(d) / "result.json").read_text(encoding="utf-8"))
    assert "password" not in r["asks_for"] and "password" in r["click"]["asks_for"], r.get("click")
    print(f"ok  click: pressed '{r['click']['button']}', then saw {r['click']['asks_for']}")


if __name__ == "__main__":
    main()
