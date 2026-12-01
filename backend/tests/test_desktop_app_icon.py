import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from run_desktop import get_asset_path


def test_desktop_icon_assets_load_in_qt():
    app = QApplication.instance() or QApplication([])
    svg_path = get_asset_path("orbit_icon.svg")
    png_path = get_asset_path("orbit_icon.png")
    favicon_path = get_asset_path("favicon.ico")
    inter_font_path = get_asset_path("fonts/Inter-Variable.ttf")
    font_license_path = get_asset_path("fonts/OFL.txt")

    assert svg_path.is_file()
    assert favicon_path.is_file()
    assert inter_font_path.is_file()
    assert font_license_path.is_file()

    icon = QIcon(str(png_path))
    assert not icon.isNull()
    assert not icon.pixmap(32, 32).isNull()
    favicon = QIcon(str(favicon_path))
    assert not favicon.isNull()
    assert not favicon.pixmap(32, 32).isNull()
    app.processEvents()
