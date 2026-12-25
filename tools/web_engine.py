#!/usr/bin/env python3
"""Pack the arche skill's scripts and assets into the zip that the no-install web page runs.

    python3 tools/web_engine.py OUT.zip

The page (docs/web, served at /arche/web/) unpacks the zip into Pyodide's file system and calls
`arche.main` from `skill/scripts`, so the browser runs the same code as `arche run`. The Pages
workflow builds the zip from the commit it deploys.
"""
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "arche"
FOLDERS = ("scripts", "assets")


def files():
    for folder in FOLDERS:
        for path in sorted((SKILL / folder).rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc":
                yield path


def build(out: Path) -> int:
    count = 0
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in files():
            # A fixed date keeps the zip the same for the same files.
            info = zipfile.ZipInfo("skill/" + path.relative_to(SKILL).as_posix(), date_time=(2020, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, path.read_bytes())
            count += 1
    return count


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: web_engine.py OUT.zip")
    print(f"{build(Path(sys.argv[1]))} files")
