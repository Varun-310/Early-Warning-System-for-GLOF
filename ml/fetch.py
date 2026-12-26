"""Resumable, ranged downloads for the open datasets used by the project."""
import json
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"
CHUNK = 4 * 1024 * 1024
ZENODO = {
    "17948783": "hma_lakes",   # Kumar & Vijay, glacial lakes of High Mountain Asia
    "23370149": "glofdb",      # Lutzow, Veh & Korup, global GLOF database v4.2
}
HMA_REPO = "https://api.github.com/repos/fidelsteiner/HMAGLOFDB/contents/Database/GLOFs?ref=main"


def _get(url, start=None, end=None):
    req = urllib.request.Request(url)
    if start is not None:
        req.add_header("Range", f"bytes={start}-{end}")
    with urllib.request.urlopen(req, timeout=90) as r:
        if start is not None and r.status != 206:
            raise OSError("server ignored the byte range")
        return r.read()


def download(url, path: Path, size: int, workers=6):
    """Fetch in chunks; finished chunks survive an interrupted run."""
    if path.exists() and path.stat().st_size == size:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    parts = path.with_name(path.name + ".parts")
    parts.mkdir(exist_ok=True)
    jobs = [(i, s, min(s + CHUNK, size) - 1) for i, s in enumerate(range(0, size, CHUNK))]

    def one(job):
        i, s, e = job
        out = parts / f"{i:05d}"
        if out.exists() and out.stat().st_size == e - s + 1:
            return
        for attempt in range(6):
            try:
                data = _get(url, s, e)
                if len(data) == e - s + 1:
                    out.write_bytes(data)
                    return
            except OSError as err:
                last = err
        raise RuntimeError(f"{path.name} chunk {i}: {last}")

    with ThreadPoolExecutor(workers) as pool:
        list(pool.map(one, jobs))
    with open(path, "wb") as f:
        for i, *_ in jobs:
            f.write((parts / f"{i:05d}").read_bytes())
    for p in parts.iterdir():
        p.unlink()
    parts.rmdir()
    print("done", path.name, size, flush=True)


def main():
    for f in json.loads(_get(HMA_REPO)):
        if f["download_url"]:
            download(f["download_url"], RAW / "hmaglofdb" / f["name"], f["size"], 2)
    for rec, folder in reversed(ZENODO.items()):
        meta = json.loads(_get(f"https://zenodo.org/api/records/{rec}"))
        for f in sorted(meta["files"], key=lambda f: f["size"]):
            if f["key"].startswith("Glacial_Lake_2022."):
                continue  # per-scene outlines; the two median inventories are what we use
            url = f["links"]["self"]
            try:
                download(url, RAW / folder / f["key"], f["size"])
            except RuntimeError as err:
                print("failed", err, file=sys.stderr, flush=True)


if __name__ == "__main__":
    main()
