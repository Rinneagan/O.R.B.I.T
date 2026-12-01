"""Build script to package O.R.B.I.T. as a standalone Windows desktop application using PyInstaller."""

import shutil
import subprocess
import sys
from pathlib import Path


def main() -> int:
    backend_dir = Path(__file__).resolve().parent
    dist_app_dir = backend_dir / "dist" / "ORBIT"
    assets_dir = backend_dir / "assets"

    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--windowed",
        "--name",
        "ORBIT",
        "--icon",
        str(assets_dir / "favicon.ico"),
        "--add-data",
        f"{assets_dir / 'orbit_icon.png'};assets",
        "--add-data",
        f"{assets_dir / 'fonts'};assets/fonts",
        "--paths",
        str(backend_dir),
        "--hidden-import",
        "sklearn.gaussian_process",
        "--hidden-import",
        "sklearn.gaussian_process.kernels",
        "--hidden-import",
        "asteval",
        str(backend_dir / "run_desktop.py"),
    ]

    print("Running PyInstaller...")
    result = subprocess.run(cmd, cwd=str(backend_dir))
    if result.returncode != 0:
        return result.returncode

    # Copy editable configs/ and results/ alongside ORBIT.exe
    for folder_name in ("configs", "results"):
        src = backend_dir / folder_name
        dst = dist_app_dir / folder_name
        if src.exists():
            if dst.exists():
                shutil.rmtree(dst)
            shutil.copytree(src, dst)

    print(f"\nBuild complete! Executable located at:\n  {dist_app_dir / 'ORBIT.exe'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
