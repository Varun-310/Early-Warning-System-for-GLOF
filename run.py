"""Start Brim: builds the interface when needed, then serves everything on one port.

    python run.py              open http://localhost:8000
    python run.py --port 9000
"""
import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WEB = ROOT / "Frontend" / "brim"
VENV = ROOT / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--port", type=int, default=8000)
    p.add_argument("--host", default="127.0.0.1")
    a = p.parse_args()
    if VENV.exists() and Path(sys.executable).resolve() != VENV.resolve():
        sys.exit(subprocess.call([str(VENV), __file__, *sys.argv[1:]]))
    built = WEB / "dist" / "index.html"
    newest = max(f.stat().st_mtime for f in [*(WEB / "src").rglob("*.*"), WEB / "index.html"])
    if not built.exists() or built.stat().st_mtime < newest:
        npm = shutil.which("npm")
        if not npm:
            sys.exit("Node.js is needed once, to build the interface: https://nodejs.org")
        if not (WEB / "node_modules").exists():
            subprocess.check_call([npm, "ci"], cwd=WEB)
        subprocess.check_call([npm, "run", "build"], cwd=WEB)
    try:
        import uvicorn
    except ImportError:
        sys.exit("Install the Python packages first: python -m pip install -r requirements.txt")
    print(f"Brim is starting on http://localhost:{a.port}")
    uvicorn.run("brim.app:app", app_dir=str(ROOT / "Backend"), host=a.host, port=a.port, log_level="warning")


if __name__ == "__main__":
    main()
