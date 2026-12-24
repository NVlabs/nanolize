"""Fetch verified surface, model and typeface inputs and prepare the Blender model library."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
import urllib.request
import zipfile


HERE = Path(__file__).resolve().parent
SOURCES = json.loads((HERE / "sources.json").read_text())
USER_AGENT = "RallySceneBuilder/1.0 (public asset retrieval)"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def valid(path, expected):
    return path.is_file() and digest(path.read_bytes()) == expected


def store(path, data, expected=None):
    if expected and digest(data) != expected:
        raise ValueError(f"Checksum mismatch for {path.name}. The upstream file may have changed.")
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        stream.write(data)
    os.replace(stream.name, path)


def fetch(url):
    print("Fetching", url, flush=True)
    if not url.startswith("https://"):
        raise ValueError("Expected HTTPS")
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(request, timeout=180) as response:
                return response.read()
        except OSError:
            if attempt == 3:
                raise
            time.sleep(2 ** attempt)


def surface_maps(root):
    metadata = {}
    for row in SOURCES["maps"]:
        if "asset" not in row:
            continue
        target = root / row["path"]
        if valid(target, row["sha256"]):
            continue
        name = row["asset"]
        if name not in metadata:
            metadata[name] = json.loads(fetch(f"https://api.polyhaven.com/files/{name}"))
        info = metadata[name][row["channel"]]["2k"][target.suffix[1:]]
        store(target, fetch(info["url"]), row["sha256"])


def archive_files(root, cache):
    groups = {}
    for row in SOURCES["maps"] + SOURCES["fonts"]:
        if "member" in row and not valid(root / row["path"], row["sha256"]):
            groups.setdefault(row["url"], []).append(row)
    for url, rows in groups.items():
        path = cache / (digest(url.encode()) + ".zip")
        expected = rows[0].get("archive_sha256")
        if not path.exists() or (expected and not valid(path, expected)):
            store(path, fetch(url), expected)
        with zipfile.ZipFile(path) as source:
            # Use just the requested members. Never expand directory names from a remote archive.
            for row in rows:
                member = row["member"]
                if member not in source.namelist():
                    matches = [p for p in source.namelist() if Path(p).name == Path(member).name]
                    if len(matches) != 1:
                        raise ValueError(f"Cannot locate {member} in {url}")
                    member = matches[0]
                store(root / row["path"], source.read(member), row["sha256"])


def check_inputs(root):
    for row in SOURCES["maps"] + SOURCES["fonts"]:
        path = root / row["path"]
        if not valid(path, row["sha256"]):
            raise ValueError(f"Missing or changed file: {path}")


def make_models(root, cache, blender, threads):
    for record in SOURCES["model_files"]:
        path = cache / record["path"]
        if not valid(path, record["sha256"]):
            store(path, fetch(record["url"]), record["sha256"])
    for name in SOURCES["models"]:
        subprocess.run([blender, "-b", "--factory-startup", "--disable-autoexec", "-t", str(threads),
                        "--python-exit-code", "1", "-P", str(HERE / "prepare_models.py"), "--",
                        str(cache), str(root), name], check=True)


def check_models(root):
    for name in SOURCES["models"]:
        path = root / "models" / name / f"{name}.blend"
        if not path.is_file() or not path.stat().st_size:
            raise FileNotFoundError(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--blender", default="blender", help="Blender 4.5.17 executable")
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--check", action="store_true", help="Check prepared files locally without downloading")
    args = parser.parse_args()
    root = Path(os.environ.get("C2V_ASSETS") or HERE / "assets").resolve()
    cache = root / ".sources"
    index = root / "index.json"
    if not args.check:
        if index.exists() and json.loads(index.read_text()) != SOURCES["index"]:
            parser.error("Choose a dedicated C2V_ASSETS directory. A different index already exists.")
        surface_maps(root)
        archive_files(root, cache)
        make_models(root, cache, args.blender, args.threads)
        store(index, (json.dumps(SOURCES["index"], indent=2) + "\n").encode())
    check_inputs(root)
    check_models(root)
    if json.loads(index.read_text()) != SOURCES["index"]:
        raise ValueError(f"Unexpected asset catalog: {index}")
    print("Verified all surface maps and typefaces. Found all seven Blender model libraries.")


if __name__ == "__main__":
    main()
