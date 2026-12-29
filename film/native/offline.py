"""Prepare a writable asset library without modifying the checkout."""
import importlib.util
import json
import os
from pathlib import Path
import shutil
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[2]


def read(relative):
    return json.loads((ROOT / relative).read_text(encoding="utf-8"))


def tool(name):
    # Some Python distributions have an unrelated installed package named tools.
    spec = importlib.util.spec_from_file_location(name, ROOT / "tools" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def stage(out):
    # The scene builder resolves the library relative to tools/run.py.
    # Give it a writable root for the motion bake and keep the artwork in place.
    out.mkdir(parents=True, exist_ok=True)
    if out.samefile(ROOT):
        raise ValueError("Choose a work directory separate from the source tree")
    for name in ("kit", "scenes", "reference", "captions"):
        link = out / name
        if link.is_symlink() and link.resolve() == (ROOT / name).resolve():
            continue
        if link.exists() or link.is_symlink():
            raise FileExistsError(f"Use a fresh work directory. Unexpected path {link}")
        link.symlink_to(os.path.relpath(ROOT / name, out), target_is_directory=True)

    sources = [Path("tools") / f"{name}.py" for name in (
        "run", "inputs", "motion", "build", "lock", "lookpass", "render", "captions", "gfxlib")]
    sources += [Path("assets") / name for name in (
        "index.json", "hdri_light.json", "inputs.json", "archive/MANIFEST.json",
        "mocap/MANIFEST.json", "mocap/recipes.json")]
    for name in ("fonts/Inter", "archive/files/fonts", "foam"):
        sources.extend(p.relative_to(ROOT) for p in (ROOT / "assets" / name).iterdir() if p.is_file())
    for path in sources:
        dest = out / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        if dest.is_symlink() or not dest.resolve().is_relative_to(out):
            raise ValueError(f"Unsafe staging path {dest}")
        data = (ROOT / path).read_bytes()
        if not dest.exists() or dest.read_bytes() != data:
            with tempfile.NamedTemporaryFile(dir=dest.parent, delete=False) as tmp:
                tmp.write(data)
            os.replace(tmp.name, dest)


def install_zip(bundle, out, manifest, matches):
    # Read only manifest entries. No archive paths, permissions or links are extracted.
    with zipfile.ZipFile(bundle) as archive, tempfile.TemporaryDirectory(dir=out) as scratch:
        names = archive.namelist()
        if len(names) != len(manifest) or set(names) != set(manifest):
            raise ValueError("Expected exactly the files in assets/inputs.json")
        for name, row in manifest.items():
            target = out / name
            if not target.resolve().is_relative_to(out / "assets"):
                raise ValueError(f"Invalid input path {name}")
            if matches(target, row):
                continue
            if target.exists() or target.is_symlink():
                raise FileExistsError(f"Move the incorrect input aside first: {target}")
            info = archive.getinfo(name)
            if info.file_size != row["bytes"]:
                raise ValueError(f"Wrong input size for {name}")
            temp = Path(scratch) / "next"
            with archive.open(info) as src, temp.open("xb") as dst:
                shutil.copyfileobj(src, dst, 1 << 20)
            if not matches(temp, row):
                raise ValueError(f"Wrong SHA-256 for {name}")
            target.parent.mkdir(parents=True, exist_ok=True)
            os.link(temp, target)
            temp.unlink()


def prepare_inputs(out, source, run):
    inputs = tool("inputs")
    manifest = inputs.MANIFEST
    if len(manifest) != 47 or sum(row["bytes"] for row in manifest.values()) != 1041834608:
        raise ValueError("Unexpected external input manifest")
    if source and source.is_file():
        install_zip(source, out, manifest, inputs.matches)
        return
    if source and not source.is_dir():
        raise FileNotFoundError(source)
    # The local installer validates existing inputs.
    source = source or ROOT
    missing = [name for name in manifest if not (out / name).is_file()]
    if missing:
        absent = [name for name in missing if not (source / name).is_file()]
        if absent:
            raise FileNotFoundError(
                f"{len(absent)} missing input(s), starting with {absent[0]}. "
                "Run ./run_all.sh fetch or pass --inputs with a ZIP or directory containing assets/.")
        run("fetch", "--from-dir", source)
