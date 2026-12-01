"""Virtual Lab tab for in-silico physical and chemical experimentation & BO benchmarking."""

from typing import Any, Dict, List, Optional

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from src.desktop import service
from src.desktop.widgets.mpl_canvas import MplCanvasWidget


class _CampaignWorker(QThread):
    finished_ok = Signal(dict)
    failed = Signal(str)

    def __init__(
        self,
        simulator_id: str,
        init_trials: int,
        bo_steps: int,
        batch_size: int,
        noise_scale: float,
        failure_rate: float,
    ):
        super().__init__()
        self.simulator_id = simulator_id
        self.init_trials = init_trials
        self.bo_steps = bo_steps
        self.batch_size = batch_size
        self.noise_scale = noise_scale
        self.failure_rate = failure_rate

    def run(self) -> None:
        try:
            res = service.run_virtual_campaign(
                simulator_id=self.simulator_id,
                initial_trials=self.init_trials,
                bo_steps=self.bo_steps,
                batch_size=self.batch_size,
                noise_scale=self.noise_scale,
                failure_rate=self.failure_rate,
            )
            self.finished_ok.emit(res)
        except Exception as exc:
            self.failed.emit(str(exc))


class VirtualLabTab(QWidget):
    """Virtual Lab environment for running in-silico experiments and benchmarking BO savings."""

    protocol_created = Signal(str)
    data_changed = Signal()

    def __init__(self, parent: QWidget = None):
        super().__init__(parent)
        self.simulators: List[Dict[str, Any]] = service.list_lab_simulators()
        self.active_config: Optional[str] = None
        self.active_protocol: Optional[Dict[str, Any]] = None
        self._worker: Optional[_CampaignWorker] = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(8, 8, 8, 8)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        outer.addWidget(scroll)

        container = QWidget()
        self.main_layout = QVBoxLayout(container)
        self.main_layout.setSpacing(20)
        self.main_layout.setContentsMargins(20, 20, 20, 20)
        scroll.setWidget(container)

        # 1. Simulator Selector Group
        sim_group = QGroupBox("Practice with simulated trials")
        sim_layout = QVBoxLayout(sim_group)
        sim_notice = QLabel(
            "All outcomes here are simulated, not measured in a physical lab. Simulated observations added "
            "to a study ledger are marked as VirtualLab and can affect its model."
        )
        sim_notice.setWordWrap(True)
        sim_notice.setStyleSheet(
            "background-color: #fff7ed; border: 1px solid #fdba74; border-radius: 6px; "
            "padding: 8px; color: #9a3412;"
        )
        sim_layout.addWidget(sim_notice)

        sel_row = QHBoxLayout()
        sel_row.addWidget(QLabel("<b>Lab System:</b>"))
        self.sim_combo = QComboBox()
        for sim in self.simulators:
            self.sim_combo.addItem(f"[{sim['domain']}] {sim['name']}", sim["id"])
        self.sim_combo.addItem("[Custom] User-Defined Lab Equation", "custom")
        self.sim_combo.currentIndexChanged.connect(self._on_simulator_changed)
        sel_row.addWidget(self.sim_combo, 1)

        self.load_proto_btn = QPushButton("Open or create practice study")
        self.load_proto_btn.setObjectName("PrimaryButton")
        self.load_proto_btn.clicked.connect(self._on_create_protocol)
        sel_row.addWidget(self.load_proto_btn)
        sim_layout.addLayout(sel_row)

        self.sim_desc_label = QLabel("")
        self.sim_desc_label.setWordWrap(True)
        self.sim_desc_label.setStyleSheet(
            "background-color: #f8fafc; border: 1px solid #cbd5e1; border-radius: 6px; padding: 10px; color: #334155;"
        )
        sim_layout.addWidget(self.sim_desc_label)

        # Custom equation row (hidden unless custom selected)
        self.custom_box = QWidget()
        custom_form = QFormLayout(self.custom_box)
        custom_form.setContentsMargins(0, 4, 0, 0)
        self.custom_expr_edit = QLineEdit("80.0 - 0.05 * (Temperature - 400)**2")
        self.custom_noise_spin = QDoubleSpinBox()
        self.custom_noise_spin.setRange(0.0, 100.0)
        self.custom_noise_spin.setValue(0.5)
        custom_form.addRow("Simulator Formula (asteval):", self.custom_expr_edit)
        custom_form.addRow("Gaussian Noise (std dev):", self.custom_noise_spin)
        self.custom_box.setVisible(False)
        sim_layout.addWidget(self.custom_box)

        # Noise & failure injection row
        noise_row = QHBoxLayout()
        noise_row.addWidget(QLabel("Noise Multiplier:"))
        self.noise_scale_spin = QDoubleSpinBox()
        self.noise_scale_spin.setRange(0.0, 5.0)
        self.noise_scale_spin.setSingleStep(0.1)
        self.noise_scale_spin.setValue(1.0)
        noise_row.addWidget(self.noise_scale_spin)

        noise_row.addWidget(QLabel("Lab Failure Rate (%):"))
        self.failure_spin = QSpinBox()
        self.failure_spin.setRange(0, 50)
        self.failure_spin.setValue(0)
        self.failure_spin.setSuffix("%")
        noise_row.addWidget(self.failure_spin)

        noise_row.addStretch()
        sim_layout.addLayout(noise_row)

        self.main_layout.addWidget(sim_group)

        # 2. In-Silico Campaign Runner (BO vs Random vs Grid Search)
        camp_group = QGroupBox("Synthetic algorithm comparison")
        camp_layout = QVBoxLayout(camp_group)
        camp_note = QLabel(
            "Compares algorithms on a synthetic objective only. Any cost or time difference uses configured "
            "assumptions; it is not evidence of real-world savings."
        )
        camp_note.setWordWrap(True)
        camp_note.setStyleSheet("color: #475569; padding: 4px;")
        camp_layout.addWidget(camp_note)

        cfg_row = QHBoxLayout()
        cfg_row.addWidget(QLabel("Seed Trials:"))
        self.seed_spin = QSpinBox()
        self.seed_spin.setRange(2, 20)
        self.seed_spin.setValue(3)
        cfg_row.addWidget(self.seed_spin)

        cfg_row.addWidget(QLabel("BO Steps:"))
        self.steps_spin = QSpinBox()
        self.steps_spin.setRange(1, 30)
        self.steps_spin.setValue(8)
        cfg_row.addWidget(self.steps_spin)

        cfg_row.addWidget(QLabel("Batch Size (N):"))
        self.batch_spin = QSpinBox()
        self.batch_spin.setRange(1, 8)
        self.batch_spin.setValue(1)
        cfg_row.addWidget(self.batch_spin)

        cfg_row.addStretch()
        self.run_camp_btn = QPushButton("Run Virtual Campaign")
        self.run_camp_btn.setObjectName("PrimaryButton")
        self.run_camp_btn.clicked.connect(self._on_run_campaign)
        cfg_row.addWidget(self.run_camp_btn)
        camp_layout.addLayout(cfg_row)

        self.camp_cards_layout = QHBoxLayout()
        self.camp_cards_layout.setSpacing(14)
        camp_layout.addLayout(self.camp_cards_layout)

        self.camp_canvas = MplCanvasWidget(self, width=7.0, height=3.8)
        self.camp_canvas.setMinimumHeight(320)
        self.camp_canvas.setVisible(False)
        camp_layout.addWidget(self.camp_canvas)

        self.main_layout.addWidget(camp_group)

        # 3. Single Trial Bench for Active Protocol
        trial_group = QGroupBox("Optional: add a synthetic trial to the active study")
        trial_layout = QVBoxLayout(trial_group)
        self.trial_form = QFormLayout()
        trial_layout.addLayout(self.trial_form)
        self.trial_param_widgets: Dict[str, QWidget] = {}

        tbtn_row = QHBoxLayout()
        tbtn_row.addStretch()
        self.run_single_btn = QPushButton("Simulate & log synthetic trial")
        self.run_single_btn.clicked.connect(self._on_run_single_trial)
        tbtn_row.addWidget(self.run_single_btn)
        trial_layout.addLayout(tbtn_row)

        self.single_result_label = QLabel("")
        self.single_result_label.setVisible(False)
        self.single_result_label.setStyleSheet(
            "background-color: #ecfdf5; border: 1px solid #6ee7b7; border-radius: 6px; padding: 8px; color: #065f46;"
        )
        trial_layout.addWidget(self.single_result_label)
        self.main_layout.addWidget(trial_group)

        self.main_layout.addStretch()
        self._on_simulator_changed()

    def current_simulator_config(self) -> Dict[str, Any]:
        return {
            "simulator_id": self.sim_combo.currentData(),
            "noise_scale": self.noise_scale_spin.value(),
            "custom_expr": self.custom_expr_edit.text(),
            "custom_noise": self.custom_noise_spin.value(),
        }

    def load_protocol(self, config_name: str, protocol: Dict[str, Any]) -> None:
        self.active_config = config_name
        self.active_protocol = protocol
        sim_id = protocol.get("simulatorId")
        if sim_id:
            idx = self.sim_combo.findData(sim_id)
            if idx >= 0:
                self.sim_combo.setCurrentIndex(idx)
        self._rebuild_trial_form()

    def _on_simulator_changed(self) -> None:
        sim_id = self.sim_combo.currentData()
        is_custom = sim_id == "custom"
        self.custom_box.setVisible(is_custom)
        self.load_proto_btn.setEnabled(not is_custom)
        self.run_camp_btn.setEnabled(not is_custom)

        if is_custom:
            self.sim_desc_label.setText(
                "<b>Custom Virtual Lab:</b> Enter any safe mathematical expression using the active protocol's parameter names."
            )
            return

        sim = next((s for s in self.simulators if s["id"] == sim_id), None)
        if sim:
            self.sim_desc_label.setText(
                f"<b>{sim['name']}</b> — {sim['description']}<br>"
                f"<b>Configured cost assumption:</b> ${sim['cost_per_trial']:.0f}/trial  •  "
                f"<b>Configured time assumption:</b> {sim['hours_per_trial']:.1f} hrs/trial  •  "
                f"<b>Objective:</b> {sim['objective']['name']} ({sim['objective']['direction'].upper()})"
            )

    def _on_create_protocol(self) -> None:
        sim_id = self.sim_combo.currentData()
        if not sim_id or sim_id == "custom":
            return
        try:
            simulator = next(sim for sim in self.simulators if sim["id"] == sim_id)
            expected_filename = f"{simulator['protocol_name']}.yaml"
            existing = next(
                (protocol for protocol in service.list_protocols()
                 if protocol["filename"] == expected_filename),
                None,
            )
            if existing:
                details = service.get_protocol_detail(expected_filename)
                if details.get("simulatorId") != sim_id:
                    QMessageBox.warning(
                        self,
                        "Study Name Already Used",
                        f"A different study already uses '{expected_filename}'. Open or rename that study "
                        "instead of replacing its design.",
                    )
                    return
                self.protocol_created.emit(expected_filename)
                QMessageBox.information(
                    self,
                    "Practice Study Opened",
                    f"Opened the existing practice study '{expected_filename}'.",
                )
                return

            res = service.create_protocol_from_simulator(sim_id)
            self.protocol_created.emit(res["filename"])
            QMessageBox.information(
                self,
                "Practice Study Created",
                f"Created '{res['filename']}' for this simulator.",
            )
        except Exception as exc:
            QMessageBox.critical(self, "Error", str(exc))

    def _on_run_campaign(self) -> None:
        sim_id = self.sim_combo.currentData()
        if not sim_id or sim_id == "custom":
            return
        self.run_camp_btn.setEnabled(False)
        self.run_camp_btn.setText("Running Simulation...")
        self._worker = _CampaignWorker(
            simulator_id=sim_id,
            init_trials=self.seed_spin.value(),
            bo_steps=self.steps_spin.value(),
            batch_size=self.batch_spin.value(),
            noise_scale=self.noise_scale_spin.value(),
            failure_rate=self.failure_spin.value() / 100.0,
        )
        self._worker.finished_ok.connect(self._on_campaign_done)
        self._worker.failed.connect(self._on_campaign_error)
        self._worker.start()

    def _on_campaign_done(self, res: Dict[str, Any]) -> None:
        self.run_camp_btn.setEnabled(True)
        self.run_camp_btn.setText("Run Virtual Campaign")
        self._render_campaign_results(res)

    def _on_campaign_error(self, msg: str) -> None:
        self.run_camp_btn.setEnabled(True)
        self.run_camp_btn.setText("Run Virtual Campaign")
        QMessageBox.critical(self, "Campaign Error", msg)

    def _render_campaign_results(self, res: Dict[str, Any]) -> None:
        while self.camp_cards_layout.count():
            item = self.camp_cards_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        cards = [
            (f"O.R.B.I.T. best ({res['totalTrials']} synthetic trials)", f"{res['boBest']:.2f}"),
            ("Random / OFAT best", f"{res['randomBest']:.2f} / {res.get('ofatBest', 0.0):.2f}"),
            ("Hypothetical grid cost difference", f"${res['moneySaved']:,.0f}"),
            ("Hypothetical grid time difference", f"{res['hoursSaved']:,.1f} hrs"),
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
            self.camp_cards_layout.addWidget(card)

        self.camp_canvas.setVisible(True)
        self.camp_canvas.clear()
        ax = self.camp_canvas.figure.add_subplot(111)
        steps = list(range(1, res["totalTrials"] + 1))
        ax.plot(steps, res["boTrajectory"], marker="o", linewidth=2.2, color="#1e1b4b", label="O.R.B.I.T. Bayesian Opt.")
        ax.plot(steps, res["randomTrajectory"], marker="s", linestyle="--", linewidth=1.8, color="#64748b", label="Random Search")
        if res.get("ofatTrajectory"):
            ax.plot(steps, res["ofatTrajectory"], marker="^", linestyle=":", linewidth=1.8, color="#d97706", label="OFAT (One-Factor)")
        ax.set_title(f"Synthetic comparison: {res['simulatorName']}", fontsize=11)
        ax.set_xlabel("Synthetic trial number")
        ax.set_ylabel(f"Best simulated {res['objectiveName']}")
        ax.grid(True, linestyle="--", alpha=0.4)
        ax.legend()
        self.camp_canvas.draw()

    def _rebuild_trial_form(self) -> None:
        while self.trial_form.rowCount() > 0:
            self.trial_form.removeRow(0)
        self.trial_param_widgets.clear()

        if not self.active_protocol:
            return

        for p in self.active_protocol["parameters"]:
            label = p["displayName"] + (f" ({p['units']})" if p.get("units") else "")
            if p["type"] == "categorical":
                combo = QComboBox()
                combo.addItems(p.get("categories") or [])
                self.trial_form.addRow(label + ":", combo)
                self.trial_param_widgets[p["name"]] = combo
            elif p["type"] == "integer":
                spin = QSpinBox()
                b = p.get("bounds") or [0, 100000]
                spin.setRange(int(b[0]), int(b[1]))
                spin.setValue(int((b[0] + b[1]) / 2))
                self.trial_form.addRow(label + ":", spin)
                self.trial_param_widgets[p["name"]] = spin
            else:
                dspin = QDoubleSpinBox()
                b = p.get("bounds") or [-1e9, 1e9]
                dspin.setDecimals(4)
                dspin.setRange(float(b[0]), float(b[1]))
                dspin.setValue(float((b[0] + b[1]) / 2.0))
                self.trial_form.addRow(label + ":", dspin)
                self.trial_param_widgets[p["name"]] = dspin

    def _on_run_single_trial(self) -> None:
        if not self.active_config or not self.active_protocol:
            return
        answer = QMessageBox.question(
            self,
            "Add simulated data to this study?",
            "This is synthetic data, not a physical experiment. Adding it to this study will include it "
            "in model fitting and recommendations. Continue?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        params: Dict[str, Any] = {}
        for name, widget in self.trial_param_widgets.items():
            if isinstance(widget, QComboBox):
                params[name] = widget.currentText()
            elif isinstance(widget, (QSpinBox, QDoubleSpinBox)):
                params[name] = widget.value()

        cfg = self.current_simulator_config()
        try:
            ids = service.simulate_and_log_batch(
                config_name=self.active_config,
                simulator_id=cfg["simulator_id"],
                candidates=[params],
                noise_scale=cfg["noise_scale"],
                custom_expr=cfg["custom_expr"],
                custom_noise=cfg["custom_noise"],
            )
            self.single_result_label.setText(
                f"Synthetic observation {ids[0]} added to '{self.active_config}' and will be included in its model."
            )
            self.single_result_label.setVisible(True)
            self.data_changed.emit()
        except Exception as exc:
            QMessageBox.critical(self, "Simulation Error", str(exc))
