"""Build script to package O.R.B.I.T. as a standalone Windows desktop application using PyInstaller."""

import shutil
import subprocess
import sys
from pathlib import Path

# Demo data ledgers bundled with the release (public UCI data only).
SHIPPED_LEDGERS = ("qsar_toxicity_demo.csv",)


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

    # Ship a clean workspace beside ORBIT.exe: demo protocols plus only the
    # data ledgers in SHIPPED_LEDGERS. Dev milestone configs, benchmark output,
    # figures, test runs and .bak backups stay out of the release.
    configs_dst = dist_app_dir / "configs"
    results_dst = dist_app_dir / "results"
    for dst in (configs_dst, results_dst):
        if dst.exists():
            shutil.rmtree(dst)

    configs_dst.mkdir(parents=True)
    for config in sorted((backend_dir / "configs").glob("*.yaml")):
        if "milestone" not in config.name:
            shutil.copy2(config, configs_dst / config.name)

    data_dst = results_dst / "data"
    data_dst.mkdir(parents=True)
    for ledger in SHIPPED_LEDGERS:
        src = backend_dir / "results" / "data" / ledger
        if src.exists():
            shutil.copy2(src, data_dst / ledger)

    print(f"\nBuild complete! Executable located at:\n  {dist_app_dir / 'ORBIT.exe'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
