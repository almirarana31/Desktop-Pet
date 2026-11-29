"""Build, verify and publish one local Windows release archive."""
from hashlib import file_digest
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile
import os
import re
import subprocess
import sys
import tomllib


ROOT = Path(__file__).resolve().parents[1]
NAME = re.compile(r"PocketCompanion-v\d+\.\d+\.\d+-Windows\.zip")


def python(*args, env=None):
    subprocess.run([sys.executable, *args], cwd=ROOT, env=env, check=True)


def checksum(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def package(bundle, output):
    runtime = bundle / "_internal"
    assets = runtime / "pocket_companion" / "assets"
    if not all((assets / name).is_file() for name in ("manifest.json", "layers.json", "anatomy.json")):
        raise RuntimeError("Missing bundled sprite metadata")
    if not (bundle / "PocketCompanion.exe").is_file() or not list(runtime.glob("python3*.dll")):
        raise RuntimeError("Missing executable or bundled Python runtime")
    with ZipFile(output, "w", ZIP_DEFLATED) as archive:
        for path in sorted(bundle.rglob("*")):
            if path.is_file():
                archive.write(path, path.relative_to(bundle.parent))


def smoke(archive_path, clean):
    with ZipFile(archive_path) as archive:
        names = archive.namelist()
        if archive.testzip() or any(
            not name.startswith("PocketCompanion/") or ".." in Path(name).parts
            or "__pycache__" in Path(name).parts or name.endswith((".py", ".log"))
            or (name.endswith(".zip") and name != "PocketCompanion/_internal/base_library.zip")
            for name in names
        ):
            raise RuntimeError("Invalid release archive contents")
        archive.extractall(clean)
    folder = clean / "PocketCompanion"
    environment = {key: value for key, value in os.environ.items()
                   if key.upper() not in {"PYTHONPATH", "PYTHONHOME", "QT_QPA_PLATFORM", "QT_PLUGIN_PATH"}}
    subprocess.run([str(folder / "PocketCompanion.exe"), "--smoke-test"],
                   cwd=folder, env=environment, check=True, timeout=30)


def main():
    if sys.platform != "win32" or sys.maxsize <= 2**32:
        raise RuntimeError("Build with 64-bit Python on Windows")
    if sys.version_info[:2] not in ((3, 12), (3, 13)):
        raise RuntimeError("Use the project's Python 3.12 toolchain or the verified 3.13 fallback")
    for package_name in ("PySide6-Essentials", "shiboken6", "pytest", "PyInstaller"):
        print(f"{package_name} {version(package_name)}", flush=True)
    contents = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    app_version = contents["project"]["version"]
    name = f"PocketCompanion-v{app_version}-Windows.zip"
    if not NAME.fullmatch(name):
        raise RuntimeError("Invalid release version")
    python("tools/generate_assets.py")
    for backend in ("offscreen", "windows"):
        print(f"Testing with Qt backend {backend}", flush=True)
        python("-m", "pytest", "-q", env={**os.environ, "QT_QPA_PLATFORM": backend})

    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=build, prefix="release-stage-") as directory:
        stage = Path(directory)
        output = stage / "package"
        python("-m", "PyInstaller", "--noconfirm", "--log-level", "WARN",
               "--workpath", str(stage / "work"), "--distpath", str(output),
               "packaging/pocket_companion.spec")
        bundle = output / "PocketCompanion"
        for name_in_bundle in ("README.txt", "LICENSE.txt"):
            (bundle / name_in_bundle).write_bytes((ROOT / "packaging" / name_in_bundle).read_bytes())
        archive = stage / name
        package(bundle, archive)
        smoke(archive, stage / "clean")
        digest = checksum(archive)
        release = ROOT / "release"
        release.mkdir(exist_ok=True)
        target = release / name
        archive.replace(target)
        for prior in release.glob("*.zip"):
            if prior != target and NAME.fullmatch(prior.name):
                history = build / "release-history"
                history.mkdir(exist_ok=True)
                prior.replace(history / f"{prior.stem}-{checksum(prior)[:12]}.zip")
        print(f"Native clean-extraction smoke passed.\nRelease {target}\nSHA-256 {digest}", flush=True)


if __name__ == "__main__":
    main()
