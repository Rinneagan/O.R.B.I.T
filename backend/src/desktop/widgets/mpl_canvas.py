"""Embedded Matplotlib canvas widget for PySide6."""

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg, NavigationToolbar2QT
from matplotlib.figure import Figure
from PySide6.QtWidgets import QVBoxLayout, QWidget


class MplCanvasWidget(QWidget):
    """A self-contained Matplotlib figure canvas with an optional navigation toolbar."""

    def __init__(self, parent: QWidget = None, width: float = 6.0, height: float = 4.5, dpi: int = 100, show_toolbar: bool = True):
        super().__init__(parent)
        self.figure = Figure(figsize=(width, height), dpi=dpi, facecolor="#FFFFFF")
        self.canvas = FigureCanvasQTAgg(self.figure)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)

        if show_toolbar:
            self.toolbar = NavigationToolbar2QT(self.canvas, self)
            layout.addWidget(self.toolbar)
        else:
            self.toolbar = None

        layout.addWidget(self.canvas)

    def clear(self) -> None:
        self.figure.clear()

    def draw(self) -> None:
        self.figure.tight_layout()
        self.canvas.draw()
