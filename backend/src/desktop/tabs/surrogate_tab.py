"""Model Explorer tab: interactive axis/slice controls, LOO diagnostics, 3D/2D/1D plots & Pareto frontier."""

from typing import Any, Dict, Optional

import numpy as np
from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from src.desktop import service
from src.desktop.widgets.mpl_canvas import MplCanvasWidget


class _SurrogateWorker(QThread):
    finished_ok = Signal(str, dict)
    failed = Signal(str, str)

    def __init__(
        self,
        config_name: str,
        x_param: Optional[str],
        y_param: Optional[str],
        fixed_values: Dict[str, Any],
    ):
        super().__init__()
        self.config_name = config_name
        self.x_param = x_param
        self.y_param = y_param
        self.fixed_values = fixed_values

    def run(self) -> None:
        try:
            result = service.get_surrogate_model(
                self.config_name,
                x_param=self.x_param,
                y_param=self.y_param,
                fixed_values=self.fixed_values,
            )
            self.finished_ok.emit(self.config_name, result)
        except Exception as exc:
            self.failed.emit(self.config_name, str(exc))


class SurrogateModelTab(QWidget):
    """Interactive surrogate model explorer with axis selectors, LOO diagnostics, and Pareto ledger."""

    def __init__(self, parent: QWidget = None):
        super().__init__(parent)
        self.config_name: Optional[str] = None
        self.protocol: Optional[Dict[str, Any]] = None
        self.fixed_widgets: Dict[str, QWidget] = {}
        self._needs_refresh = False
        self._model_worker: Optional[_SurrogateWorker] = None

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

        explanation = QLabel(
            "Compare completed observations with the model's estimates. Predictions and intervals are uncertain, "
            "not promises. The model-based search currently optimizes the first listed objective; the Pareto view "
            "summarizes observed trade-offs for multiple objectives."
        )
        explanation.setWordWrap(True)
        explanation.setStyleSheet(
            "background-color: #f1f5f9; border: 1px solid #cbd5e1; border-radius: 8px; "
            "padding: 10px; color: #334155;"
        )
        self.main_layout.addWidget(explanation)

        # Interactive Slice Controls
        self.controls_group = QGroupBox("Interactive Slice & Axis Controls")
        ctrl_layout = QVBoxLayout(self.controls_group)
        axis_row = QHBoxLayout()
        axis_row.addWidget(QLabel("<b>X Axis:</b>"))
        self.x_combo = QComboBox()
        axis_row.addWidget(self.x_combo)
        axis_row.addWidget(QLabel("<b>Y Axis:</b>"))
        self.y_combo = QComboBox()
        axis_row.addWidget(self.y_combo)
        axis_row.addStretch()
        self.update_slice_btn = QPushButton("Update model view")
        self.update_slice_btn.setObjectName("PrimaryButton")
        self.update_slice_btn.clicked.connect(self._on_update_slice_clicked)
        axis_row.addWidget(self.update_slice_btn)
        ctrl_layout.addLayout(axis_row)

        self.fixed_row = QHBoxLayout()
        ctrl_layout.addLayout(self.fixed_row)
        self.main_layout.addWidget(self.controls_group)

        # Status / error banner
        self.status_label = QLabel("")
        self.status_label.setWordWrap(True)
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status_label.setStyleSheet(
            "background-color: #f8fafc; border: 1px solid #cbd5e1; border-radius: 8px; padding: 20px; color: #475569;"
        )
        self.main_layout.addWidget(self.status_label)

        # Diagnostics group
        self.diag_group = QGroupBox("Surrogate Model LOO Diagnostics")
        diag_layout = QVBoxLayout(self.diag_group)
        self.diag_note = QLabel("")
        self.diag_note.setWordWrap(True)
        self.diag_note.setStyleSheet("color: #475569;")
        diag_layout.addWidget(self.diag_note)
        self.diag_grid = QHBoxLayout()
        diag_layout.addLayout(self.diag_grid)
        self.main_layout.addWidget(self.diag_group)

        # 3D Response surface
        self.surface_group = QGroupBox("Predictive Mean Surface")
        s_layout = QVBoxLayout(self.surface_group)
        self.surface_canvas = MplCanvasWidget(self, width=7.0, height=5.0)
        self.surface_canvas.setMinimumHeight(440)
        s_layout.addWidget(self.surface_canvas)
        self.main_layout.addWidget(self.surface_group)

        # 2D Uncertainty contour
        self.contour_group = QGroupBox("Model Uncertainty Contour (Standard Deviation)")
        c_layout = QVBoxLayout(self.contour_group)
        self.contour_canvas = MplCanvasWidget(self, width=7.0, height=4.2)
        self.contour_canvas.setMinimumHeight(380)
        c_layout.addWidget(self.contour_canvas)
        self.main_layout.addWidget(self.contour_group)

        # 1D Marginal Slices
        self.slices_group = QGroupBox("1D Marginal Effect Slices (95% Prediction Interval)")
        sl_layout = QVBoxLayout(self.slices_group)
        self.slices_canvas = MplCanvasWidget(self, width=7.0, height=4.0)
        self.slices_canvas.setMinimumHeight(340)
        sl_layout.addWidget(self.slices_canvas)
        self.main_layout.addWidget(self.slices_group)

        # Pareto Non-Dominated Frontier
        self.pareto_group = QGroupBox("Pareto Non-Dominated Frontier Ledger")
        p_layout = QVBoxLayout(self.pareto_group)
        self.pareto_summary = QLabel("")
        p_layout.addWidget(self.pareto_summary)
        self.pareto_table = QTableWidget(0, 0)
        self.pareto_table.setMinimumHeight(180)
        self.pareto_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        p_layout.addWidget(self.pareto_table)
        self.main_layout.addWidget(self.pareto_group)

        self.main_layout.addStretch()
        self._show_message("Select a study to view its fitted surrogate model.")

    def load_protocol(self, config_name: str, protocol: Dict[str, Any]) -> None:
        self.config_name = config_name
        self.protocol = protocol
        self._rebuild_axis_controls()
        self._needs_refresh = True
        self._show_message("Open Model & Decisions to fit the surrogate model.")

    def _rebuild_axis_controls(self) -> None:
        self.x_combo.blockSignals(True)
        self.y_combo.blockSignals(True)
        self.x_combo.clear()
        self.y_combo.clear()

        while self.fixed_row.count():
            item = self.fixed_row.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self.fixed_widgets.clear()

        if not self.protocol:
            return

        cont = [p for p in self.protocol["parameters"] if p["type"] in ("continuous", "integer")]
        for p in cont:
            self.x_combo.addItem(p["displayName"], p["name"])
            self.y_combo.addItem(p["displayName"], p["name"])
        if len(cont) >= 2:
            self.x_combo.setCurrentIndex(0)
            self.y_combo.setCurrentIndex(1)

        self.x_combo.blockSignals(False)
        self.y_combo.blockSignals(False)

        for p in self.protocol["parameters"]:
            lbl = QLabel(f"{p['displayName']}:")
            self.fixed_row.addWidget(lbl)
            if p["type"] == "categorical":
                cb = QComboBox()
                cb.addItems(p.get("categories") or [])
                self.fixed_row.addWidget(cb)
                self.fixed_widgets[p["name"]] = cb
            else:
                spin = QDoubleSpinBox()
                b = p.get("bounds") or [-1e9, 1e9]
                spin.setRange(float(b[0]), float(b[1]))
                spin.setValue(float((b[0] + b[1]) / 2.0))
                self.fixed_row.addWidget(spin)
                self.fixed_widgets[p["name"]] = spin
        self.fixed_row.addStretch()

    def _on_update_slice_clicked(self) -> None:
        self.refresh(force=True)

    def refresh(self, force: bool = False) -> None:
        if not self.config_name:
            return
        if self._model_worker and self._model_worker.isRunning():
            return
        if not force and not self._needs_refresh:
            return

        fixed_vals: Dict[str, Any] = {}
        for name, w in self.fixed_widgets.items():
            fixed_vals[name] = w.currentText() if isinstance(w, QComboBox) else w.value()

        self._needs_refresh = False
        self.update_slice_btn.setEnabled(False)
        self.update_slice_btn.setText("Fitting model...")
        self._show_message("Fitting the surrogate model...")
        self._model_worker = _SurrogateWorker(
            self.config_name,
            self.x_combo.currentData(),
            self.y_combo.currentData(),
            fixed_vals,
        )
        self._model_worker.finished_ok.connect(self._on_model_success)
        self._model_worker.failed.connect(self._on_model_error)
        self._model_worker.finished.connect(self._on_model_worker_finished)
        self._model_worker.finished.connect(self._model_worker.deleteLater)
        self._model_worker.start()

    def _on_model_success(self, config_name: str, surrogate: Dict[str, Any]) -> None:
        if config_name != self.config_name:
            self._needs_refresh = True
            return

        self.update_slice_btn.setEnabled(True)
        self.update_slice_btn.setText("Update model view")
        self._render_pareto()

        if surrogate.get("status") != "success":
            self._show_message(surrogate.get("message", "Insufficient completed data to render surrogate model."))
            return

        self.status_label.setVisible(False)
        self.surface_group.setVisible(True)
        self.contour_group.setVisible(True)
        self.slices_group.setVisible(True)

        self._render_diagnostics(
            {
                "status": "not_requested",
                "message": (
                    "LOO diagnostics are not computed automatically because they refit the model once per "
                    "observation. For an explicit check, use Plan & Record → 3. Choose next trial → "
                    "Check LOO Model Diagnostics; it runs in the background."
                ),
            }
        )
        self._render_plots(surrogate)

    def _on_model_error(self, config_name: str, message: str) -> None:
        if config_name != self.config_name:
            self._needs_refresh = True
            return
        self.update_slice_btn.setEnabled(True)
        self.update_slice_btn.setText("Update model view")
        self._show_message(f"Error fitting surrogate model: {message}")

    def _on_model_worker_finished(self) -> None:
        self._model_worker = None
        if self._needs_refresh and self.isVisible():
            self.refresh()

    def _show_message(self, msg: str) -> None:
        self.status_label.setText(msg)
        self.status_label.setVisible(True)
        self.diag_group.setVisible(False)
        self.surface_group.setVisible(False)
        self.contour_group.setVisible(False)
        self.slices_group.setVisible(False)

    def _render_diagnostics(self, diag: Optional[Dict[str, Any]]) -> None:
        while self.diag_grid.count():
            item = self.diag_grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        if not diag or diag.get("status") != "success" or not diag.get("metrics"):
            self.diag_group.setVisible(True)
            self.diag_note.setText(
                (diag or {}).get("message", "Diagnostics are not available for this study.")
            )
            return

        self.diag_group.setVisible(True)
        self.diag_group.setTitle(f"Surrogate Model LOO Diagnostics ({diag['nSamples']} Observations)")
        self.diag_note.setText(
            "Leave-one-out predictions are internal cross-validation checks, not independent validation or guarantees."
        )
        m = diag["metrics"]
        cards = [
            ("R² Fit Score", f"{m['r2Score']:.3f}"),
            ("MAE (Error)", f"{m['mae']:.2f}"),
            ("RMSE", f"{m['rmse']:.2f}"),
            ("95% PICP Coverage", f"{m['picpCoverage']:.1f}%"),
        ]
        for title, val in cards:
            card = QFrame()
            card.setStyleSheet("background-color: #f8fafc; border: 1px solid #cbd5e1; border-radius: 8px; padding: 10px;")
            lay = QVBoxLayout(card)
            t = QLabel(title.upper())
            t.setStyleSheet("color: #64748b; font-size: 8pt; font-weight: bold;")
            v = QLabel(val)
            v.setWordWrap(True)
            v.setStyleSheet("color: #0f172a; font-size: 13.5pt; font-weight: bold;")
            lay.addWidget(t)
            lay.addWidget(v)
            self.diag_grid.addWidget(card)

    def _render_pareto(self) -> None:
        if not self.config_name or not self.protocol:
            self.pareto_group.setVisible(False)
            return
        try:
            pareto_data = service.get_pareto_frontier(self.config_name)
        except Exception:
            pareto_data = None

        if not pareto_data or pareto_data.get("status") != "success" or not pareto_data.get("paretoPoints"):
            self.pareto_group.setVisible(False)
            return

        self.pareto_group.setVisible(True)
        self.pareto_summary.setText(
            f"{pareto_data['paretoCount']} Pareto points / {pareto_data['totalCompleted']} completed trials"
        )
        params = self.protocol["parameters"]
        objs = self.protocol.get("objectives") or [self.protocol["objective"]]
        headers = (
            ["Trial #"]
            + [f"{p['displayName']} ({p['units']})" if p.get("units") else p["displayName"] for p in params]
            + [o["displayName"] for o in objs]
        )

        points = pareto_data["paretoPoints"]
        self.pareto_table.setColumnCount(len(headers))
        self.pareto_table.setHorizontalHeaderLabels(headers)
        self.pareto_table.setRowCount(len(points))

        for r_idx, pt in enumerate(points):
            self.pareto_table.setItem(r_idx, 0, QTableWidgetItem(f"#{pt.get('Experiment_ID') or r_idx + 1}"))
            col = 1
            for p in params:
                val = pt.get(p["name"])
                self.pareto_table.setItem(r_idx, col, QTableWidgetItem(f"{val:.2f}" if isinstance(val, float) else str(val)))
                col += 1
            for o in objs:
                val = pt.get(o["name"])
                self.pareto_table.setItem(r_idx, col, QTableWidgetItem(f"{val:.2f}" if isinstance(val, float) else str(val)))
                col += 1

        self.pareto_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)

    def _render_plots(self, data: Dict[str, Any]) -> None:
        p1 = data["p1"]
        p2 = data["p2"]
        obj = data["objective"]
        X1, X2 = np.meshgrid(p1["vals"], p2["vals"])
        Z_mean = np.array(data["zMean"])
        Z_std = np.array(data["zStd"])
        obs = data.get("observations") or []

        self.surface_canvas.clear()
        ax3d = self.surface_canvas.figure.add_subplot(111, projection="3d")
        surf = ax3d.plot_surface(X1, X2, Z_mean, cmap="viridis", alpha=0.88, edgecolor="none")
        if obs:
            ax3d.scatter(
                [o[p1["name"]] for o in obs],
                [o[p2["name"]] for o in obs],
                [o[obj["name"]] for o in obs],
                color="#dc2626",
                s=45,
                label="Observations",
                depthshade=False,
            )
            ax3d.legend(loc="upper right")
        ax3d.set_xlabel(p1["displayName"])
        ax3d.set_ylabel(p2["displayName"])
        ax3d.set_zlabel(obj["displayName"])
        self.surface_canvas.figure.colorbar(surf, ax=ax3d, shrink=0.6, pad=0.1, label=f"Mean {obj['displayName']}")
        self.surface_canvas.draw()

        self.contour_canvas.clear()
        ax2d = self.contour_canvas.figure.add_subplot(111)
        cf = ax2d.contourf(X1, X2, Z_std, levels=20, cmap="Blues")
        if obs:
            ax2d.scatter(
                [o[p1["name"]] for o in obs],
                [o[p2["name"]] for o in obs],
                color="#dc2626",
                s=35,
                edgecolor="white",
                label="Observations",
            )
            ax2d.legend(loc="upper right")
        ax2d.set_xlabel(p1["displayName"])
        ax2d.set_ylabel(p2["displayName"])
        self.contour_canvas.figure.colorbar(cf, ax=ax2d, label="Std Dev")
        self.contour_canvas.draw()

        slices = data.get("slices1D") or []
        self.slices_canvas.clear()
        if not slices:
            self.slices_group.setVisible(False)
            return

        n_slices = len(slices)
        for idx, sl in enumerate(slices):
            ax = self.slices_canvas.figure.add_subplot(1, n_slices, idx + 1)
            x = np.array(sl["x"])
            mean = np.array(sl["mean"])
            upper = np.array(sl["piUpper"])
            lower = np.array(sl["piLower"])
            ax.plot(x, mean, color="#1e1b4b", linewidth=2, label="Predicted Mean")
            ax.fill_between(x, lower, upper, color="#6366f1", alpha=0.2, label="95% PI")
            if sl.get("observations"):
                ax.scatter(
                    [o["x"] for o in sl["observations"]],
                    [o["y"] for o in sl["observations"]],
                    color="#dc2626",
                    s=25,
                    zorder=5,
                    label="Observed",
                )
            ax.set_title(sl["paramDisplayName"], fontsize=10)
            ax.set_xlabel(sl["paramDisplayName"])
            if idx == 0:
                ax.set_ylabel(obj["displayName"])
                ax.legend(fontsize=8)
            ax.grid(True, linestyle="--", alpha=0.4)
        self.slices_canvas.draw()
