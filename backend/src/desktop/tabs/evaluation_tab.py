"""Campaign Performance & Pareto Evaluation tab."""

from typing import Any, Dict, Optional

from PySide6.QtWidgets import (
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from src.desktop import service
from src.desktop.widgets.mpl_canvas import MplCanvasWidget


class EvaluationTab(QWidget):
    """Displays completed trial metrics, Pareto frontier ledger, and convergence trajectory."""

    def __init__(self, parent: QWidget = None):
        super().__init__(parent)
        self.config_name: Optional[str] = None
        self.protocol: Optional[Dict[str, Any]] = None

        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        outer_layout.addWidget(scroll)

        container = QWidget()
        self.main_layout = QVBoxLayout(container)
        self.main_layout.setSpacing(16)
        self.main_layout.setContentsMargins(16, 16, 16, 16)
        scroll.setWidget(container)

        # Metric cards row
        self.cards_layout = QHBoxLayout()
        self.cards_layout.setSpacing(12)
        self.main_layout.addLayout(self.cards_layout)

        # Pareto Frontier Ledger
        self.pareto_group = QGroupBox("Pareto Non-Dominated Frontier Ledger")
        p_layout = QVBoxLayout(self.pareto_group)
        self.pareto_summary = QLabel("")
        p_layout.addWidget(self.pareto_summary)
        self.pareto_table = QTableWidget(0, 0)
        self.pareto_table.setMinimumHeight(180)
        self.pareto_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        p_layout.addWidget(self.pareto_table)
        self.main_layout.addWidget(self.pareto_group)

        # Convergence trajectory plot
        self.conv_group = QGroupBox("Algorithmic Convergence Trajectory")
        c_layout = QVBoxLayout(self.conv_group)
        self.conv_canvas = MplCanvasWidget(self, width=7.0, height=4.0)
        self.conv_canvas.setMinimumHeight(340)
        c_layout.addWidget(self.conv_canvas)
        self.main_layout.addWidget(self.conv_group)

        self.main_layout.addStretch()

    def load_protocol(self, config_name: str, protocol: Dict[str, Any]) -> None:
        self.config_name = config_name
        self.protocol = protocol
        self.refresh()

    def refresh(self) -> None:
        if not self.config_name or not self.protocol:
            return
        try:
            eval_data = service.get_evaluation_data(self.config_name)
        except Exception:
            return

        try:
            pareto_data = service.get_pareto_frontier(self.config_name)
        except Exception:
            pareto_data = None

        self._render_cards(eval_data, pareto_data)
        self._render_pareto(pareto_data)
        self._render_convergence(eval_data)

    def _render_cards(self, eval_data: Dict[str, Any], pareto_data: Optional[Dict[str, Any]]) -> None:
        while self.cards_layout.count():
            item = self.cards_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        pareto_count = pareto_data.get("paretoCount", 0) if pareto_data and pareto_data.get("status") == "success" else 0
        cards = [
            ("Completed Trials", str(eval_data["totalCompleted"])),
            (f"Best {eval_data['objectiveName']}", f"{eval_data['bestObserved']:.2f}"),
            ("Pareto Frontier Set", str(pareto_count)),
        ]
        for title, val in cards:
            card = QFrame()
            card.setStyleSheet("background-color: #f8fafc; border: 1px solid #cbd5e1; border-radius: 8px; padding: 12px;")
            lay = QVBoxLayout(card)
            t = QLabel(title.upper())
            t.setStyleSheet("color: #64748b; font-size: 8pt; font-weight: bold;")
            v = QLabel(val)
            v.setWordWrap(True)
            v.setStyleSheet("color: #0f172a; font-size: 15pt; font-weight: bold;")
            lay.addWidget(t)
            lay.addWidget(v)
            self.cards_layout.addWidget(card)

    def _render_pareto(self, pareto_data: Optional[Dict[str, Any]]) -> None:
        if not pareto_data or pareto_data.get("status") != "success" or not pareto_data.get("paretoPoints"):
            self.pareto_group.setVisible(False)
            return

        self.pareto_group.setVisible(True)
        self.pareto_summary.setText(
            f"{pareto_data['paretoCount']} Pareto points / {pareto_data['totalCompleted']} completed trials"
        )

        params = self.protocol["parameters"]
        obj = self.protocol["objective"]
        headers = ["Trial #"] + [
            f"{p['displayName']} ({p['units']})" if p.get("units") else p["displayName"] for p in params
        ] + [obj["displayName"]]

        points = pareto_data["paretoPoints"]
        self.pareto_table.setColumnCount(len(headers))
        self.pareto_table.setHorizontalHeaderLabels(headers)
        self.pareto_table.setRowCount(len(points))

        for r_idx, pt in enumerate(points):
            self.pareto_table.setItem(r_idx, 0, QTableWidgetItem(f"#{pt.get('Experiment_ID') or r_idx + 1}"))
            for c_idx, p in enumerate(params, start=1):
                val = pt.get(p["name"])
                text = f"{val:.2f}" if isinstance(val, float) else str(val)
                self.pareto_table.setItem(r_idx, c_idx, QTableWidgetItem(text))
            obj_val = pt.get(obj["name"])
            obj_text = f"{obj_val:.2f}" if isinstance(obj_val, float) else str(obj_val)
            self.pareto_table.setItem(r_idx, len(headers) - 1, QTableWidgetItem(obj_text))

        self.pareto_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)

    def _render_convergence(self, eval_data: Dict[str, Any]) -> None:
        history = eval_data.get("convergenceHistory") or []
        if not history:
            self.conv_group.setVisible(False)
            return

        self.conv_group.setVisible(True)
        self.conv_canvas.clear()
        ax = self.conv_canvas.figure.add_subplot(111)
        steps = [h["step"] for h in history]
        vals = [h["bestObserved"] for h in history]
        ax.plot(steps, vals, marker="o", color="#1e1b4b", linewidth=2.2, markersize=6, label="Best Observed")
        ax.set_xlabel("Completed Trial Count")
        ax.set_ylabel(eval_data["objectiveName"])
        ax.set_xticks(steps)
        ax.grid(True, linestyle="--", alpha=0.4)
        ax.legend()
        self.conv_canvas.draw()
