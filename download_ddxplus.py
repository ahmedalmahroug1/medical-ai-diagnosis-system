"""
download_ddxplus.py
-------------------
Downloads the DDXPlus English release files from Figshare into a local `ddxplus/`
directory. DDXPlus: Tchango et al., NeurIPS 2022 — https://github.com/mila-iqia/ddxplus
Dataset (English): https://figshare.com/articles/dataset/DDXPlus_Dataset_English_/22687585

Run once before the eval:
    python download_ddxplus.py

Files downloaded:
  ddxplus/release_evidences.json    (~120 KB)
  ddxplus/release_conditions.json   (~21 KB)
  ddxplus/release_test_patients.csv (~19 MB zipped, extracted)
"""
from __future__ import annotations

import sys
import urllib.request
import zipfile
from pathlib import Path

# Figshare direct download URLs (CC BY 4.0)
FILES = [
    ("release_evidences.json",    "https://ndownloader.figshare.com/files/40278013",  False),
    ("release_conditions.json",   "https://ndownloader.figshare.com/files/62561569",  False),
    ("release_test_patients.zip", "https://ndownloader.figshare.com/files/40278016",  True),
]

DEST = Path("ddxplus")


def _download(filename: str, url: str, is_zip: bool) -> None:
    dest = DEST / filename
    final = DEST / filename.replace(".zip", ".csv")

    if final.exists():
        print(f"  [SKIP] {final.name} already exists ({final.stat().st_size // 1024} KB)")
        return
    if dest.exists() and not is_zip:
        print(f"  [SKIP] {filename} already exists ({dest.stat().st_size // 1024} KB)")
        return

    print(f"  [GET]  {filename} ...", end="", flush=True)
    try:
        urllib.request.urlretrieve(url, dest)
        size_kb = dest.stat().st_size // 1024
        print(f" {size_kb} KB")
    except Exception as exc:
        print(f"\n  [FAIL] {exc}")
        sys.exit(1)

    if is_zip:
        print(f"  [UNZIP] {filename} ...")
        with zipfile.ZipFile(dest, "r") as zf:
            zf.extractall(DEST)
        dest.unlink()
        # The zip may extract without the .csv extension — normalise it.
        bare = DEST / final.stem
        if bare.exists() and not final.exists():
            bare.rename(final)
        if final.exists():
            print(f"         -> {final.name} ({final.stat().st_size // 1024} KB)")
        else:
            print(f"  [WARN] Could not find {final.name} after extraction — check {DEST}/")


def main() -> None:
    DEST.mkdir(exist_ok=True)
    print(f"Downloading DDXPlus English release to ./{DEST}/\n")
    for filename, url, is_zip in FILES:
        _download(filename, url, is_zip)
    print(f"\nDone. Set before running the eval:")
    print(f'  $env:DDXPLUS_DIR="{DEST.resolve()}"')


if __name__ == "__main__":
    main()
