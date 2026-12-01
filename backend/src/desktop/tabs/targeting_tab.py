"""Bayesian Experiment Recommendation (Targeting & Batch) tab."""

from typing import Any, Dict, Optional

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from src.desktop import service


class _RecommendationWorker(QThread):
    finished_ok = Signal(dict)
    failed = Signal(str)

    def __init__(self, config_name: str, batch_size: int):
        super().__init__()
        self.config_name = config_name
        self.batch_size = batch_size

    def run(self) -> None:
        try:
            res = service.get_recommendation(self.config_name, self.batch_size)
            self.finished_ok.emit(res)
        except Exception as exc:
            self.failed.emit(str(exc))


class TargetingTab(QWidget):
    """Run single or Kriging Believer batch Bayesian optimization recommendations."""

    fill_requested = Signal(dict)
    simulate_requested = Signal(list)

    def __init__(self, parent: QWidget = None):
        super().__init__(parent)
        self.config_name: Optional[str] = None
        self.protocol: Optional[Dict[str, Any]] = None
        self.batch_size: int = 1
        self.last_recommendation: Optional[Dict[str, Any]] = None
        self._worker: Optional[_RecommendationWorker] = None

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

        # Header & controls
        ctrl_group = QGroupBox("Bayesian Experiment Recommendation")
        ctrl_layout = QVBoxLayout(ctrl_group)

        top_row = QHBoxLayout()
        desc = QLabel("Select trial batch size (N) and optimize acquisition points over protocol parameter bounds.")
        desc.setWordWrap(True)
        top_row.addWidget(desc, 1)

        top_row.addWidget(QLabel("<b>Batch (N):</b>"))
        self.batch_group = QButtonGroup(self)
        self.batch_buttons: Dict[int, QPushButton] = {}
        for n in (1, 2, 4, 8):
            btn = QPushButton(str(n))
            btn.setCheckable(True)
            btn.setFixedWidth(36)
            if n == 1:
                btn.setChecked(True)
            btn.clicked.connect(lambda _=False, val=n: self._set_batch_size(val))
            self.batch_group.addButton(btn, n)
            self.batch_buttons[n] = btn
            top_row.addWidget(btn)

        self.run_btn = QPushButton("Run Optimization (N=1)")
        self.run_btn.setObjectName("PrimaryButton")
        self.run_btn.clicked.connect(self._on_run)
        top_row.addWidget(self.run_btn)
        ctrl_layout.addLayout(top_row)

        self.constraints_label = QLabel("")
        self.constraints_label.setWordWrap(True)
        self.constraints_label.setVisible(False)
        self.constraints_label.setStyleSheet(
            "background-color: #f1f5f9; border: 1px solid #cbd5e1; border-radius: 6px; padding: 8px;"
        )
        ctrl_layout.addWidget(self.constraints_label)

        self.main_layout.addWidget(ctrl_group)

        # Results area
        self.results_container = QWidget()
        self.results_layout = QVBoxLayout(self.results_container)
        self.results_layout.setContentsMargins(0, 0, 0, 0)
        self.results_layout.setSpacing(12)
        self.main_layout.addWidget(self.results_container)
        self.main_layout.addStretch()

        self._show_placeholder('Click "Run Optimization" above to calculate optimal trial parameters.')

    def load_protocol(self, config_name: str, protocol: Dict[str, Any]) -> None:
        self.config_name = config_name
        self.protocol = protocol
        self.last_recommendation = None
        constraints = protocol.get("constraints") or []
        if constraints:
            self.constraints_label.setText(f"<b>Active Constraints ({len(constraints)}):</b> " + " • ".join(constraints))
            self.constraints_label.setVisible(True)
        else:
            self.constraints_label.setVisible(False)
        self._show_placeholder('Click "Run Optimization" above to calculate optimal trial parameters.')

    def _set_batch_size(self, n: int) -> None:
        self.batch_size = n
        self.run_btn.setText(f"Run Optimization (N={n})")

    def _clear_results(self) -> None:
        while self.results_layout.count():
            item = self.results_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def _show_placeholder(self, text: str) -> None:
        self._clear_results()
        lbl = QLabel(text)
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl.setWordWrap(True)
        lbl.setStyleSheet(
            "background-color: #f8fafc; border: 1px solid #cbd5e1; border-radius: 8px; padding: 24px; color: #475569;"
        )
        self.results_layout.addWidget(lbl)

    def _on_run(self) -> None:
        if not self.config_name:
            return
        self.run_btn.setEnabled(False)
        self.run_btn.setText("Calculating...")
        self._worker = _RecommendationWorker(self.config_name, self.batch_size)
        self._worker.finished_ok.connect(self._on_worker_success)
        self._worker.failed.connect(self._on_worker_error)
        self._worker.start()

    def _on_worker_success(self, res: Dict[str, Any]) -> None:
        self.run_btn.setEnabled(True)
        self.run_btn.setText(f"Run Optimization (N={self.batch_size})")
        self.last_recommendation = res
        self._render_results(res)

    def _on_worker_error(self, msg: str) -> None:
        self.run_btn.setEnabled(True)
        self.run_btn.setText(f"Run Optimization (N={self.batch_size})")
        self._show_placeholder(f"Error calculating recommendation: {msg}")

    def _render_results(self, res: Dict[str, Any]) -> None:
        self._clear_results()
        if res.get("status") != "success" or not res.get("recommendation"):
            self._show_placeholder(res.get("message") or "At least 2 completed experiments are required.")
            return

        if not self.protocol:
            return

        # Primary banner with Fill button
        banner = QFrame()
        banner.setStyleSheet("background-color: #f8fafc; border: 1px solid #cbd5e1; border-radius: 8px; padding: 10px;")
        banner_layout = QHBoxLayout(banner)
        title_text = (
            f"<b>Optimal Candidate 1 of {self.batch_size} (Kriging Believer Batch)</b>"
            if self.batch_size > 1
            else "<b>Recommended Candidate</b>"
        )
        banner_layout.addWidget(QLabel(title_text))
        banner_layout.addStretch()
        sim_btn = QPushButton("Simulate Batch in Virtual Lab")
        sim_btn.setObjectName("PrimaryButton")
        batch_recs = [c["recommendation"] for c in (res.get("batch") or [{"recommendation": res["recommendation"]}])]
        sim_btn.clicked.connect(lambda: self.simulate_requested.emit(batch_recs))
        banner_layout.addWidget(sim_btn)
        fill_btn = QPushButton("Fill Data Entry Form →")
        fill_btn.clicked.connect(lambda: self.fill_requested.emit(res["recommendation"]))
        banner_layout.addWidget(fill_btn)
        self.results_layout.addWidget(banner)

        # Primary parameter cards
        cards_grid = QGridLayout()
        cards_grid.setSpacing(10)
        rec = res["recommendation"]
        col = 0
        for p in self.protocol["parameters"]:
            val = rec.get(p["name"])
            val_str = f"{val:.3f}" if isinstance(val, float) else str(val)
            card = self._make_metric_card(p["displayName"], val_str)
            cards_grid.addWidget(card, col // 4, col % 4)
            col += 1

        acq_val = res.get("acquisition", {}).get("value", 0.0)
        cards_grid.addWidget(self._make_metric_card("Acquisition Value", f"{acq_val:.4f}"), col // 4, col % 4)
        self.results_layout.addLayout(cards_grid)

        # Parallel batch cards
        batch = res.get("batch") or []
        if self.batch_size > 1 and len(batch) > 1:
            batch_group = QGroupBox(f"Parallel Trial Batch ({len(batch)} Non-Redundant Candidates)")
            batch_grid = QGridLayout(batch_group)
            for idx, cand in enumerate(batch):
                cand_frame = QFrame()
                cand_frame.setStyleSheet(
                    "background-color: #ffffff; border: 1px solid #cbd5e1; border-radius: 8px; padding: 8px;"
                )
                cf_layout = QVBoxLayout(cand_frame)
                mean_val = cand["prediction"]["mean"]
                cf_layout.addWidget(QLabel(f"<b>Candidate #{cand['candidateIndex']}</b> — Predicted Mean: {mean_val:.3f}"))
                details = [
                    f"{p['displayName']}: {cand['recommendation'][p['name']]:.3f}"
                    if isinstance(cand["recommendation"][p["name"]], float)
                    else f"{p['displayName']}: {cand['recommendation'][p['name']]}"
                    for p in self.protocol["parameters"]
                ]
                cf_layout.addWidget(QLabel("  |  ".join(details)))
                batch_grid.addWidget(cand_frame, idx // 2, idx % 2)
            self.results_layout.addWidget(batch_group)

        # Decision rationale
        rationale_group = QGroupBox("Decision Rationale")
        r_layout = QVBoxLayout(rationale_group)
        r_lbl = QLabel(res.get("rationale", ""))
        r_lbl.setWordWrap(True)
        r_layout.addWidget(r_lbl)
        self.results_layout.addWidget(rationale_group)

    def _make_metric_card(self, title: str, value: str) -> QFrame:
        card = QFrame()
        card.setStyleSheet("background-color: #f8fafc; border: 1px solid #cbd5e1; border-radius: 8px; padding: 10px;")
        layout = QVBoxLayout(card)
        t_lbl = QLabel(title.upper())
        t_lbl.setStyleSheet("color: #64748b; font-size: 8pt; font-weight: bold;")
        v_lbl = QLabel(value)
        v_lbl.setWordWrap(True)
        v_lbl.setStyleSheet("color: #0f172a; font-size: 13.5pt; font-weight: bold;")
        layout.addWidget(t_lbl)
        layout.addWidget(v_lbl)
        return card
