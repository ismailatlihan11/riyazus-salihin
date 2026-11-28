"""Drop Qt and test files the Widgets application does not load.

The Windows installer stays offline and smaller. Platform plugin qwindows.dll,
Qt6Core, Qt6Gui and Qt6Widgets stay in place.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path


def remove(path: Path) -> None:
    if not path.exists():
        return
    if path.is_dir():
        shutil.rmtree(path)
    else:
        path.unlink()


def main() -> None:
    pkgs = Path(sys.argv[1])
    side = pkgs / "PySide6"
    for name in ("qml", "translations", "metatypes", "include"):
        remove(side / name)
    for path in side.glob("*.pyi"):
        remove(path)
    for path in side.glob("*.exe"):
        remove(path)
    for path in list(side.glob("Qt6Qml*.dll")) + list(side.glob("Qt6Quick*.dll")) + list(side.glob("Qt6Designer*.dll")) + list(side.glob("Qt6Labs*.dll")):
        remove(path)
    remove(side / "opengl32sw.dll")
    for package in ("numpy", "matplotlib", "pandas", "PIL", "fontTools"):
        tests = pkgs / package / "tests"
        remove(tests)
    remove(pkgs / "numpy" / "_core" / "tests")


if __name__ == "__main__":
    main()
