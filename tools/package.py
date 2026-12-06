"""Builds the file to upload: dist/SpamFolder-<version>.zip with the SpamFolder folder at its root.

usage: python -I -X utf8 tools/package.py
The version is read from SpamFolder/SpamFolder.toc.  The files the TOC lists, the TOC itself and the icon go into the zip.
"""
import pathlib
import re
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
ADDON = ROOT / "SpamFolder"
toc = (ADDON / "SpamFolder.toc").read_text(encoding="utf-8")
version = re.search(r"^## Version: *(\S+)", toc, re.M).group(1)
names = ["SpamFolder.toc"] + [line.strip() for line in toc.splitlines() if line.strip() and not line.startswith("#")]
names += [extra for extra in ("Icon.tga",) if (ADDON / extra).exists()]  # files the TOC names in a tag
out = ROOT / "dist" / f"SpamFolder-{version}.zip"
out.parent.mkdir(exist_ok=True)
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
    for name in names:
        archive.write(ADDON / name, f"SpamFolder/{name}")
    if (ROOT / "LICENSE").exists():
        archive.write(ROOT / "LICENSE", "SpamFolder/LICENSE.txt")
with zipfile.ZipFile(out) as archive:
    print(out, "-", ", ".join(archive.namelist()))
