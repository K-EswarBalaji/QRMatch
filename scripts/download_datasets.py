"""Download the phase 1 datasets into data/raw/<name>/ and write data/raw/MANIFEST.json.

    python scripts/download_datasets.py            # all
    python scripts/download_datasets.py trad mendeley_qr1000

Re-running skips files already complete and resumes partial ones (the connection is slow).
CIC-Trap4Phish is not here: its site requires a personal registration form, filled in by hand.
"""
import hashlib, json, pathlib, sys, zipfile, subprocess
import requests

ROOT = pathlib.Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
M = "https://data.mendeley.com/public-files/datasets"
SOURCES = {
    "mendeley_qr1000": [("qr1000.rar", f"{M}/cmhh7744sp/files/ac1af3dc-ae95-4446-8f99-38b7afd8fdfc/file_downloaded")],
    "trad": [("QuishingDataset.zip", "https://github.com/fouadtrad/Detecting-Quishing-Attacks-with-Machine-Learning-Techniques-Through-QR-Code-Analysis/raw/main/QuishingDataset.zip")],
    "banglaqr": [("README.txt", f"{M}/pz95pr8pyd/files/d7bf76d5-5e42-48ad-99d2-9b116e6b2d74/file_downloaded"),
                 ("metadata.csv", f"{M}/pz95pr8pyd/files/618de5cc-e12e-4d33-a479-9d133c874dd6/file_downloaded"),
                 ("benign.zip", f"{M}/pz95pr8pyd/files/4436ac91-2104-41a6-a844-e920bcac2cb7/file_downloaded"),
                 ("malicious.zip", f"{M}/pz95pr8pyd/files/06d05641-d377-489a-8894-035d054df568/file_downloaded")],
    "qr_surfaces": [("qr_codes_in_surfaces.zip", f"{M}/m6mfwc52vk/files/67b47b85-0e10-4095-8c61-331de5039791/file_downloaded")],
}

def fetch(url, dest):
    """Download with resume; returns final size."""
    have = dest.stat().st_size if dest.exists() else 0
    head = requests.head(url, allow_redirects=True, timeout=60)
    total = int(head.headers.get("content-length", 0))
    if total and have == total:
        return have
    if have > total:
        have = 0
    hdr = {"Range": f"bytes={have}-"} if have else {}
    with requests.get(url, headers=hdr, stream=True, timeout=120, allow_redirects=True) as r:
        r.raise_for_status()
        mode = "ab" if have and r.status_code == 206 else "wb"
        with open(dest, mode) as f:
            for chunk in r.iter_content(1 << 20):
                f.write(chunk)
    size = dest.stat().st_size
    if total and size != total:
        raise IOError(f"{dest.name}: got {size} of {total} bytes; re-run to resume")
    return size

def extract(path):
    out = path.with_suffix("")
    if out.exists():
        return
    if path.suffix == ".zip":
        with zipfile.ZipFile(path) as z:
            z.extractall(out)
    elif path.suffix == ".rar":
        out.mkdir()
        subprocess.run(["tar", "-xf", str(path), "-C", str(out)], check=True)  # Windows tar (libarchive) reads rar

def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()

def main(names):
    mf_path = RAW / "MANIFEST.json"
    manifest = json.loads(mf_path.read_text()) if mf_path.exists() else {}
    for name in names:
        d = RAW / name
        d.mkdir(parents=True, exist_ok=True)
        for fname, url in SOURCES[name]:
            dest = d / fname
            print(f"{name}/{fname} ...", flush=True)
            size = fetch(url, dest)
            extract(dest)
            manifest[f"{name}/{fname}"] = {"url": url, "bytes": size, "sha256": sha256(dest)}
            mf_path.write_text(json.dumps(manifest, indent=1))
            print(f"  ok {size:,} bytes", flush=True)

if __name__ == "__main__":
    main(sys.argv[1:] or list(SOURCES))
