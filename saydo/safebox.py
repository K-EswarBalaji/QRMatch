"""The safe box: one throw-away Docker container (inside WSL Ubuntu) opens one link with no access to the laptop's
files or the local network, then is deleted. Used by the scan server and by the snapshot and live-test scripts.
"""
import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "snapshots"
IMAGE = "saydo-safebox"
DISTRO = "Ubuntu-24.04"
NETWORK = "saydo-visit"


def docker_cmd():
    """Docker Engine inside WSL Ubuntu, plus a mapper from Windows paths to /mnt paths."""
    # --exec: no Linux shell in between, so characters like & ; $ in a link are never run as commands
    return ["wsl", "-d", DISTRO, "--exec", "docker"], lambda p: "/mnt/" + p[0].lower() + p[2:].replace("\\", "/")


def lan_block(to_mount):
    """Create the internet-only network and its firewall rules (WSL drops them on restart)."""
    subprocess.run(["wsl", "-d", DISTRO, "-u", "root", "--exec", "sh",
                    to_mount(str(ROOT / "sandbox" / "lan_block.sh"))], check=True)


def visit(url, docker, to_mount, out=OUT):
    folder = out / hashlib.sha1(url.encode()).hexdigest()[:12]
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.iterdir():  # a failed re-visit must not look saved because of the last run's files
        old.unlink()
    cmd = docker + [
        "run", "--rm", "--name", f"saydo-visit-{folder.name}", "--read-only", "--tmpfs", "/tmp", "--tmpfs", "/home/visitor",
        "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
        "--memory", "1g", "--cpus", "1", "--pids-limit", "256", "--shm-size", "512m",
        "--network", NETWORK,  # internet only: no laptop, no home/college LAN (sandbox/lan_block.sh)
        "-v", f"{to_mount(str(folder))}:/out", IMAGE, url]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
        note = p.stdout.strip().splitlines()[-1] if p.stdout.strip() else p.stderr.strip()[-300:]
    except subprocess.TimeoutExpired:
        # killing the client leaves the container running, so remove it explicitly
        subprocess.run(docker + ["rm", "-f", f"saydo-visit-{folder.name}"], capture_output=True)
        note = "timed out after 90 s"
    return folder, note


def open_link(url, out=OUT):
    """Visit url in the safe box; returns the page dict (title, final_url, asks_for, ...) plus 'folder', or {'error'}."""
    docker, to_mount = docker_cmd()
    folder, note = visit(url, docker, to_mount, out)
    f = folder / "result.json"
    page = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {"error": note}
    page["folder"] = str(folder)
    return page
