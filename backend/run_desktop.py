"""Entry point for the O.R.B.I.T. Desktop Application."""

import sys
from pathlib import Path

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

# Ensure backend/ is on sys.path when launched from repo root or IDE
BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from src.desktop.main_window import OrbitMainWindow


def get_asset_path(filename: str) -> Path:
    """Resolve an app asset in both source and PyInstaller builds."""
    bundle_dir = Path(getattr(sys, "_MEIPASS", BACKEND_DIR))
    return bundle_dir / "assets" / filename


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("O.R.B.I.T.")
    app.setApplicationDisplayName("O.R.B.I.T.")
    app_icon = QIcon(str(get_asset_path("orbit_icon.png")))
    app.setWindowIcon(app_icon)
    window = OrbitMainWindow()
    window.setWindowIcon(app_icon)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
