from pathlib import Path

root = Path(SPECPATH).parent
package = root / "src" / "pocket_companion"
assets = package / "assets"
runtime_data = [(str(assets / name), "pocket_companion/assets") for name in (
    "anatomy.json", "coats.json", "layers.json", "manifest.json", "patterns.json",
)]
runtime_data.append((str(assets / "sprites"), "pocket_companion/assets/sprites"))
analysis = Analysis(
    [str(package / "__main__.py")],
    pathex=[str(root / "src")],
    datas=runtime_data,
    excludes=["PyQt5", "PyQt6", "tkinter"],
)
archive = PYZ(analysis.pure)
executable = EXE(
    archive, analysis.scripts, [],
    exclude_binaries=True,
    name="PocketCompanion",
    console=False,
    upx=False,
    icon=str(package / "assets" / "companion.ico"),
)
bundle = COLLECT(
    executable, analysis.binaries, analysis.datas,
    name="PocketCompanion", upx=False,
)
