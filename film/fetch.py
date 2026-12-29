"""Install the public scene inputs or check an existing offline library."""
import argparse
import hashlib
import os
from pathlib import Path
import tempfile
import time
import urllib.request
import zipfile

from .native.offline import ROOT, tool

inputs = tool("inputs")
# The Apollo 11 branch distributes the exact 8K PNG, avoiding PNG encoder drift.
EARTH = ("https://raw.githubusercontent.com/NVlabs/nanolize/"
         "6b9b2b102f9b664ad3478812ff5ce257cb2e2b85/assets/space/earth_topo_8k.png")


def download(url, path, limit):
    """Stream into scratch space. Only verified files reach the asset library."""
    if not url.startswith("https://"):
        raise ValueError("Expected HTTPS")
    request = urllib.request.Request(url, headers={"User-Agent": "Concorde-Assets/1.0"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=180) as src, path.open("wb") as out:
                if not src.url.startswith("https://"):
                    raise ValueError("Expected HTTPS response")
                while block := src.read(1 << 20):
                    if out.tell() + len(block) > limit:
                        raise ValueError("Download exceeds expected size")
                    out.write(block)
                if src.headers.get("Content-Length") and out.tell() != int(src.headers["Content-Length"]):
                    raise OSError("Incomplete download")
            return
        except OSError:
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)


def extract(archive, row, path):
    # Never extract directory entries, permissions or names from an archive.
    with zipfile.ZipFile(archive) as data:
        for entry in data.infolist():
            if entry.file_size == row["bytes"]:
                content = data.read(entry)
                if hashlib.sha256(content).hexdigest() == row["sha256"]:
                    path.write_bytes(content)
                    return
    raise ValueError("The expected map is absent from the archive")


def elevation(row, dest):
    try:
        download(EARTH, dest, row["bytes"])
        if inputs.matches(dest, row):
            return
    except (OSError, ValueError):
        pass
    print("Rebuilding the elevation grid from the NASA source", flush=True)
    from PIL import Image

    source = dest.with_suffix(".tif")
    download(row["source"], source, 256 << 20)
    if inputs.digest(source) != row["source_sha256"]:
        raise ValueError("Unexpected source grid")
    limit = Image.MAX_IMAGE_PIXELS
    try:
        Image.MAX_IMAGE_PIXELS = 21600 * 10800
        with Image.open(source) as img:
            if img.mode not in ("L", "I;16"):
                img = img.convert("L")
            img.resize((8192, 4096), Image.Resampling.LANCZOS).save(dest, format="PNG")
    finally:
        Image.MAX_IMAGE_PIXELS = limit


def fetch():
    archives = {}
    with tempfile.TemporaryDirectory(dir=ROOT) as scratch:
        folder = Path(scratch)
        for name, row in inputs.MANIFEST.items():
            target = ROOT / name
            if not target.resolve().is_relative_to(ROOT / "assets"):
                raise ValueError(f"Unexpected asset path {name}")
            if inputs.matches(target, row):
                continue
            if target.exists() or target.is_symlink():
                raise FileExistsError(f"Move the incorrect input aside first: {name}")
            print("Preparing", name, flush=True)
            url = row["source"]
            temp = folder / "next"
            if row["provider"] == "ambientCG":
                if url not in archives:
                    archive = folder / f"{len(archives)}.zip"
                    download(url, archive, 128 << 20)
                    archives[url] = archive
                extract(archives[url], row, temp)
            elif row["provider"] == "NASA":
                elevation(row, temp)
            else:
                download(url, temp, row["bytes"])
            if not inputs.matches(temp, row):
                raise ValueError(f"Size or SHA-256 differs for {name}")
            target.parent.mkdir(parents=True, exist_ok=True)
            os.link(temp, target)
            temp.unlink()
    inputs.verify()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("fetch", "verify"))
    args = parser.parse_args()
    try:
        if args.action == "fetch":
            fetch()
        else:
            inputs.verify()
    except (OSError, ValueError, zipfile.BadZipFile) as exc:
        raise SystemExit(f"{exc}. Check assets/inputs.json and retry.") from exc


if __name__ == "__main__":
    main()
