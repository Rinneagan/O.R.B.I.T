"""Unified Experiment Workbench tab: DoE Starter, CSV Import, Observation Entry, Targeting & Convergence."""

from typing import Any, Dict, List, Optional

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from src.desktop import service
from src.desktop.widgets.mpl_canvas import MplCanvasWidget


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


class _DiagnosticsWorker(QThread):
    finished_ok = Signal(dict)
    failed = Signal(str)

    def __init__(self, config_name: str):
        super().__init__()
        self.config_name = config_name

    def run(self) -> None:
        try:
            self.finished_ok.emit(service.get_diagnostics(self.config_name))
        except Exception as exc:
            self.failed.emit(str(exc))


class WorkbenchTab(QWidget):
    """Guided but flexible workspace for planning, recording, and choosing trials."""

    data_changed = Signal()
    stage_requested = Signal(int)

    def __init__(self, parent: QWidget = None):
        super().__init__(parent)
        self.config_name: Optional[str] = None
        self.protocol: Optional[Dict[str, Any]] = None
        self.param_widgets: Dict[str, QWidget] = {}
        self.outcome_widgets: Dict[str, QWidget] = {}
        self.batch_size: int = 1
        self.editing_experiment_id: Optional[str] = None
        self._worker: Optional[_RecommendationWorker] = None
        self._diagnostics_worker: Optional[_DiagnosticsWorker] = None

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(12)

        self.workflow_tabs = QTabWidget()
        self.workflow_tabs.addTab(self._build_plan_page(), "1. Plan trials")
        self.workflow_tabs.addTab(self._build_record_page(), "2. Record results")
        self.workflow_tabs.addTab(self._build_recommendation_page(), "3. Choose next trial")
        root.addWidget(self.workflow_tabs)

    def _build_plan_page(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)

        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setSpacing(12)
        layout.setContentsMargins(4, 4, 8, 4)

        intro = QLabel(
            "Start with a small, space-filling set of trial settings, or import an existing "
            "observation file. Generated trials are saved as Planned; run them in your lab "
            "before recording results."
        )
        intro.setWordWrap(True)
        intro.setStyleSheet("color: #475569; padding: 4px;")
        layout.addWidget(intro)

        doe_group = QGroupBox("Create an initial design")
        doe_layout = QHBoxLayout(doe_group)
        doe_layout.addWidget(QLabel("Starter Trials:"))
        self.doe_count_spin = QSpinBox()
        self.doe_count_spin.setRange(2, 20)
        self.doe_count_spin.setValue(4)
        doe_layout.addWidget(self.doe_count_spin)

        doe_btn = QPushButton("Create planned trials")
        doe_btn.setObjectName("PrimaryButton")
        doe_btn.clicked.connect(self._on_generate_doe)
        doe_layout.addWidget(doe_btn)

        import_btn = QPushButton("Import existing results...")
        import_btn.clicked.connect(self._on_import_csv)
        doe_layout.addWidget(import_btn)
        layout.addWidget(doe_group)

        layout.addStretch()
        scroll.setWidget(container)
        return scroll

    def _build_record_page(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)

        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setSpacing(12)
        layout.setContentsMargins(8, 8, 8, 8)

        intro = QLabel(
            "Record measured outcomes against the actual trial settings. Planned settings are not "
            "observations; mark a row Completed only after collecting its results."
        )
        intro.setWordWrap(True)
        intro.setStyleSheet("color: #475569; padding: 4px;")
        layout.addWidget(intro)

        entry_group = QGroupBox("Record a trial")
        entry_layout = QVBoxLayout(entry_group)
        self.param_form = QFormLayout()
        self.outcome_form = QFormLayout()
        entry_layout.addLayout(self.param_form)
        entry_layout.addLayout(self.outcome_form)

        self.measurement_hint = QLabel(
            "Measured outcomes are enabled only for Completed trials. Choose Completed after collecting the result."
        )
        self.measurement_hint.setWordWrap(True)
        self.measurement_hint.setStyleSheet(
            "color: #92400e; background-color: #fffbeb; border: 1px solid #fcd34d; "
            "border-radius: 6px; padding: 8px;"
        )
        entry_layout.addWidget(self.measurement_hint)

        submit_row = QHBoxLayout()
        submit_row.addStretch()
        self.submit_btn = QPushButton("Save trial record")
        self.submit_btn.setObjectName("PrimaryButton")
        self.submit_btn.clicked.connect(self._on_submit)
        submit_row.addWidget(self.submit_btn)
        entry_layout.addLayout(submit_row)
        layout.addWidget(entry_group)

        log_group = QGroupBox("Study records")
        log_layout = QVBoxLayout(log_group)
        self.row_count_label = QLabel("0 observations")
        self.record_selected_btn = QPushButton("Record results for selected planned trial")
        self.record_selected_btn.clicked.connect(self._on_load_selected_planned_trial)
        self.unlock_btn = QPushButton("Unlock Editing")
        self.unlock_btn.setCheckable(True)
        self.unlock_btn.toggled.connect(self._on_toggle_edit)
        self.save_table_btn = QPushButton("Save Changes")
        self.save_table_btn.setVisible(False)
        self.save_table_btn.clicked.connect(self._on_save_table)
        self.remove_selected_btn = QPushButton("Remove Selected")
        self.remove_selected_btn.setObjectName("DangerButton")
        self.remove_selected_btn.setEnabled(False)
        self.remove_selected_btn.setToolTip(
            "Remove selected rows from the ledger. Use Excluded to retain a row for the audit trail."
        )
        self.remove_selected_btn.clicked.connect(self._on_remove_selected_rows)
        self.restore_backup_btn = QPushButton("Restore Previous Ledger")
        self.restore_backup_btn.setToolTip("Replace the current ledger with its validated .bak copy.")
        self.restore_backup_btn.clicked.connect(self._on_restore_backup)
        tbar = QGridLayout()
        tbar.addWidget(self.row_count_label, 0, 0)
        tbar.addWidget(self.record_selected_btn, 0, 1)
        tbar.addWidget(self.unlock_btn, 0, 2)
        tbar.addWidget(self.save_table_btn, 0, 3)
        tbar.addWidget(self.remove_selected_btn, 1, 1)
        tbar.addWidget(self.restore_backup_btn, 1, 2)
        log_layout.addLayout(tbar)

        self.log_table = QTableWidget(0, 0)
        self.log_table.setMinimumHeight(230)
        self.log_table.setAlternatingRowColors(True)
        self.log_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.log_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.log_table.setSelectionMode(QTableWidget.SelectionMode.ExtendedSelection)
        self.log_table.selectionModel().selectionChanged.connect(
            self._update_remove_button_state
        )
        log_layout.addWidget(self.log_table)
        layout.addWidget(log_group, 1)

        scroll.setWidget(container)
        return scroll

    def _build_recommendation_page(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)

        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setSpacing(12)
        layout.setContentsMargins(8, 4, 4, 4)

        intro = QLabel(
            "Use completed observations to estimate promising settings. Review the uncertainty "
            "and diagnostics, then decide whether a candidate is suitable for your study."
        )
        intro.setWordWrap(True)
        intro.setStyleSheet("color: #475569; padding: 4px;")
        layout.addWidget(intro)

        rec_group = QGroupBox("Explore candidate settings")
        rec_layout = QVBoxLayout(rec_group)

        ctrl_row = QHBoxLayout()
        ctrl_row.addWidget(QLabel("<b>Batch (N):</b>"))
        self.batch_group = QButtonGroup(self)
        for n in (1, 2, 4, 8):
            btn = QPushButton(str(n))
            btn.setCheckable(True)
            btn.setFixedWidth(34)
            if n == 1:
                btn.setChecked(True)
            btn.clicked.connect(lambda _=False, val=n: self._set_batch_size(val))
            self.batch_group.addButton(btn, n)
            ctrl_row.addWidget(btn)

        ctrl_row.addStretch()
        self.run_btn = QPushButton("Find candidate settings (N=1)")
        self.run_btn.setObjectName("PrimaryButton")
        self.run_btn.clicked.connect(self._on_run_recommendation)
        ctrl_row.addWidget(self.run_btn)
        rec_layout.addLayout(ctrl_row)

        self.constraints_label = QLabel("")
        self.constraints_label.setWordWrap(True)
        self.constraints_label.setVisible(False)
        self.constraints_label.setStyleSheet(
            "background-color: #f1f5f9; border: 1px solid #cbd5e1; border-radius: 6px; padding: 6px; font-size: 9pt;"
        )
        rec_layout.addWidget(self.constraints_label)

        self.safety_label = QLabel(
            "Protocol constraints are enforced by the optimizer and trial entry. They are not a "
            "certification of physical safety; review candidates against your lab's approved procedures."
        )
        self.safety_label.setWordWrap(True)
        self.safety_label.setStyleSheet(
            "background-color: #fff7ed; border: 1px solid #fdba74; border-radius: 6px; "
            "padding: 7px; color: #9a3412; font-size: 9pt;"
        )
        rec_layout.addWidget(self.safety_label)

        reliability_row = QHBoxLayout()
        self.check_diagnostics_btn = QPushButton("Check LOO Model Diagnostics")
        self.check_diagnostics_btn.clicked.connect(self._on_check_diagnostics)
        self.model_reliability_label = QLabel("Model reliability has not been checked.")
        self.model_reliability_label.setWordWrap(True)
        reliability_row.addWidget(self.check_diagnostics_btn)
        reliability_row.addWidget(self.model_reliability_label, 1)
        rec_layout.addLayout(reliability_row)

        self.rec_results_widget = QWidget()
        self.rec_results_layout = QVBoxLayout(self.rec_results_widget)
        self.rec_results_layout.setContentsMargins(0, 0, 0, 0)
        self.rec_results_layout.setSpacing(8)
        rec_layout.addWidget(self.rec_results_widget)
        layout.addWidget(rec_group)

        conv_group = QGroupBox("Best observed result across completed trials")
        conv_layout = QVBoxLayout(conv_group)
        self.conv_canvas = MplCanvasWidget(self, width=5.5, height=3.2, show_toolbar=False)
        self.conv_canvas.setMinimumHeight(250)
        conv_layout.addWidget(self.conv_canvas)
        layout.addWidget(conv_group)

        layout.addStretch()
        scroll.setWidget(container)
        self._show_rec_placeholder('Choose "Find candidate settings" when the study has enough completed results.')
        return scroll

    def load_protocol(self, config_name: str, protocol: Dict[str, Any]) -> None:
        self.config_name = config_name
        self.protocol = protocol
        self.editing_experiment_id = None
        self.submit_btn.setText("Save trial record")
        self.model_reliability_label.setText("Model reliability has not been checked.")
        self.check_diagnostics_btn.setEnabled(True)
        self._rebuild_form()
        self._populate_table()
        self._refresh_convergence()

        constraints = protocol.get("constraints") or []
        if constraints:
            self.constraints_label.setText(f"<b>Active Constraints ({len(constraints)}):</b> " + " • ".join(constraints))
            self.constraints_label.setVisible(True)
        else:
            self.constraints_label.setVisible(False)
        self._show_rec_placeholder('Select "Find candidate settings" when at least two completed observations are available.')

    def _clear_form_layout(self, layout: QFormLayout) -> None:
        while layout.rowCount() > 0:
            layout.removeRow(0)

    def _rebuild_form(self) -> None:
        self._clear_form_layout(self.param_form)
        self._clear_form_layout(self.outcome_form)
        self.param_widgets.clear()
        self.outcome_widgets.clear()

        if not self.protocol:
            return

        for p in self.protocol["parameters"]:
            label = p["displayName"] + (f" ({p['units']})" if p.get("units") else "")
            if p["type"] == "categorical":
                combo = QComboBox()
                combo.addItems(p.get("categories") or [])
                self.param_form.addRow(label + ":", combo)
                self.param_widgets[p["name"]] = combo
            elif p["type"] == "integer":
                spin = QSpinBox()
                b = p.get("bounds") or [0, 1000000]
                spin.setRange(int(b[0]), int(b[1]))
                spin.setValue(int(b[0]))
                self.param_form.addRow(label + ":", spin)
                self.param_widgets[p["name"]] = spin
            else:
                dspin = QDoubleSpinBox()
                b = p.get("bounds") or [-1e9, 1e9]
                dspin.setDecimals(4)
                dspin.setRange(float(b[0]), float(b[1]))
                dspin.setValue(float(b[0]))
                self.param_form.addRow(label + ":", dspin)
                self.param_widgets[p["name"]] = dspin

        self.status_combo = QComboBox()
        self.status_combo.addItems(["Planned", "Completed", "Failed", "Excluded"])
        self.status_combo.setToolTip(
            "Leave new trial settings as Planned. Mark Completed only after entering the measured result."
        )
        self.status_combo.currentTextChanged.connect(self._on_status_changed)
        self.param_form.addRow("Status:", self.status_combo)

        for obj in self.protocol.get("objectives") or [self.protocol["objective"]]:
            if obj.get("derivedFrom"):
                for inp in obj["derivedFrom"]["inputs"]:
                    if inp not in self.outcome_widgets:
                        dspin = QDoubleSpinBox()
                        dspin.setDecimals(4)
                        dspin.setRange(-1e9, 1e9)
                        self.outcome_form.addRow(f"{inp}:", dspin)
                        self.outcome_widgets[inp] = dspin
            else:
                dspin = QDoubleSpinBox()
                dspin.setDecimals(4)
                dspin.setRange(-1e9, 1e9)
                self.outcome_form.addRow(f"{obj['displayName']}:", dspin)
                self.outcome_widgets[obj["name"]] = dspin

        self.operator_edit = QLineEdit()
        self.operator_edit.setPlaceholderText("Researcher")
        self.notes_edit = QLineEdit()
        self.notes_edit.setPlaceholderText("Optional notes")
        self.outcome_form.addRow("Operator:", self.operator_edit)
        self.outcome_form.addRow("Notes:", self.notes_edit)
        self._on_status_changed(self.status_combo.currentText())

    def _on_status_changed(self, status: str) -> None:
        for widget in self.outcome_widgets.values():
            widget.setEnabled(status == "Completed")
        self.measurement_hint.setVisible(status != "Completed")
        if self.editing_experiment_id:
            self.submit_btn.setText(
                "Save measured results" if status == "Completed" else "Update planned trial"
            )
        else:
            button_labels = {
                "Planned": "Save planned trial",
                "Completed": "Save completed result",
                "Failed": "Save failed trial",
                "Excluded": "Save excluded trial",
            }
            self.submit_btn.setText(button_labels.get(status, "Save trial record"))

    def _populate_table(self) -> None:
        if not self.protocol:
            self.log_table.setRowCount(0)
            self.log_table.setColumnCount(0)
            return

        cols = self.protocol["columns"]
        headers = self.protocol["columnDisplayNames"]
        rows = self.protocol["log"]

        self.row_count_label.setText(f"{len(rows)} observation(s)")
        self.log_table.setColumnCount(len(cols))
        self.log_table.setHorizontalHeaderLabels(headers)
        self.log_table.setRowCount(len(rows))

        for r_idx, row_data in enumerate(rows):
            for c_idx, col_name in enumerate(cols):
                val = row_data.get(col_name)
                text = "" if val is None else (f"{val:.4g}" if isinstance(val, float) else str(val))
                self.log_table.setItem(r_idx, c_idx, QTableWidgetItem(text))

        self.log_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)

    def _refresh_convergence(self) -> None:
        if not self.config_name:
            return
        try:
            eval_data = service.get_evaluation_data(self.config_name)
        except Exception:
            return
        history = eval_data.get("convergenceHistory") or []
        self.conv_canvas.clear()
        ax = self.conv_canvas.figure.add_subplot(111)
        if history:
            steps = [h["step"] for h in history]
            vals = [h["bestObserved"] for h in history]
            ax.plot(steps, vals, marker="o", color="#1e1b4b", linewidth=2.2, markersize=5, label="Best Observed")
            ax.set_xticks(steps)
            ax.legend(fontsize=8)
        else:
            ax.text(0.5, 0.5, "No completed trials yet", ha="center", va="center", color="#64748b")
        ax.set_xlabel("Completed Trial")
        ax.set_ylabel(eval_data.get("objectiveName", "Objective"))
        ax.grid(True, linestyle="--", alpha=0.4)
        self.conv_canvas.draw()

    def _fill_form(self, rec: Dict[str, Any]) -> None:
        if not self.protocol:
            return
        for p in self.protocol["parameters"]:
            name = p["name"]
            if name not in rec or name not in self.param_widgets:
                continue
            w = self.param_widgets[name]
            val = rec[name]
            if isinstance(w, QComboBox):
                w.setCurrentText(str(val))
            elif isinstance(w, QSpinBox):
                w.setValue(int(round(float(val))))
            elif isinstance(w, QDoubleSpinBox):
                w.setValue(float(val))
        self.status_combo.setCurrentText("Planned")
        self.workflow_tabs.setCurrentIndex(1)
        self.stage_requested.emit(1)

    def _on_generate_doe(self) -> None:
        if not self.config_name or not self.protocol:
            return
        try:
            cands = service.generate_starter_design(
                config_name=self.config_name,
                n_trials=self.doe_count_spin.value(),
                simulate=False,
            )
            QMessageBox.information(
                self,
                "Planned Trials Created",
                f"Created {len(cands)} planned trial settings. Run them in your lab, then record the measured results.",
            )
            self.data_changed.emit()
        except Exception as exc:
            QMessageBox.critical(self, "DoE Error", str(exc))

    def _on_import_csv(self) -> None:
        if not self.config_name:
            return
        path, _ = QFileDialog.getOpenFileName(self, "Import Lab CSV", "", "CSV Files (*.csv)")
        if not path:
            return
        try:
            count = service.import_csv(self.config_name, path)
            QMessageBox.information(self, "Import Complete", f"Imported {count} row(s) into observation ledger.")
            self.data_changed.emit()
        except Exception as exc:
            QMessageBox.critical(self, "Import Error", str(exc))

    def _on_submit(self) -> None:
        if not self.config_name or not self.protocol:
            return
        try:
            status = self.status_combo.currentText()
            payload: Dict[str, Any] = {
                "Status": status,
                "Operator": self.operator_edit.text().strip(),
                "Notes": self.notes_edit.text().strip(),
            }
            for name, w in self.param_widgets.items():
                if isinstance(w, QComboBox):
                    payload[name] = w.currentText()
                elif isinstance(w, (QSpinBox, QDoubleSpinBox)):
                    payload[name] = w.value()
            if status == "Completed":
                for name, w in self.outcome_widgets.items():
                    if isinstance(w, QDoubleSpinBox):
                        payload[name] = w.value()

            if self.editing_experiment_id:
                updated_rows = [dict(row) for row in self.protocol["log"]]
                matching_rows = [
                    row for row in updated_rows
                    if str(row.get("Experiment_ID")) == self.editing_experiment_id
                ]
                if len(matching_rows) != 1:
                    raise ValueError("The selected planned trial could not be found in the current study.")
                original_notes = matching_rows[0].get("Notes")
                matching_rows[0].update(payload)
                matching_rows[0]["Notes"] = payload["Notes"] or original_notes or ""
                service.update_experiment_log(self.config_name, updated_rows)
                message = f"Updated planned trial {self.editing_experiment_id} with its measured results."
                self.editing_experiment_id = None
                self.submit_btn.setText("Save trial record")
            else:
                res = service.log_experiment(self.config_name, payload)
                message = res["message"]
            QMessageBox.information(self, "Trial Record Saved", message)
            self.data_changed.emit()
        except Exception as exc:
            QMessageBox.critical(self, "Validation Error", str(exc))

    def _on_load_selected_planned_trial(self) -> None:
        if not self.protocol:
            return
        row_index = self.log_table.currentRow()
        rows = self.protocol.get("log") or []
        if row_index < 0 or row_index >= len(rows):
            QMessageBox.information(self, "Select a Trial", "Select a row in Study records first.")
            return

        selected = rows[row_index]
        if selected.get("Status") != "Planned":
            QMessageBox.information(
                self,
                "Trial Is Not Planned",
                "Choose a Planned row to enter its measured results.",
            )
            return

        experiment_id = selected.get("Experiment_ID")
        if not experiment_id:
            QMessageBox.critical(self, "Trial Record Error", "The selected row has no experiment ID.")
            return

        for parameter in self.protocol["parameters"]:
            name = parameter["name"]
            value = selected.get(name)
            widget = self.param_widgets.get(name)
            if value is None or widget is None:
                continue
            if isinstance(widget, QComboBox):
                widget.setCurrentText(str(value))
            elif isinstance(widget, QSpinBox):
                widget.setValue(int(float(value)))
            elif isinstance(widget, QDoubleSpinBox):
                widget.setValue(float(value))

        for widget in self.outcome_widgets.values():
            if isinstance(widget, QDoubleSpinBox):
                widget.setValue(0.0)
        self.operator_edit.setText(str(selected.get("Operator") or ""))
        self.notes_edit.setText(str(selected.get("Notes") or ""))
        self.editing_experiment_id = str(experiment_id)
        self.status_combo.setCurrentText("Completed")
        self.workflow_tabs.setCurrentIndex(1)
        self.stage_requested.emit(1)
    def _on_toggle_edit(self, checked: bool) -> None:
        self.save_table_btn.setVisible(checked)
        if checked:
            self.unlock_btn.setText("Lock Editing")
            self.log_table.setEditTriggers(
                QTableWidget.EditTrigger.DoubleClicked | QTableWidget.EditTrigger.EditKeyPressed
            )
        else:
            self.unlock_btn.setText("Unlock Editing")
            self.log_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._update_remove_button_state()

    def _update_remove_button_state(self, *_args: Any) -> None:
        has_selection = bool(self.log_table.selectionModel().selectedRows())
        self.remove_selected_btn.setEnabled(
            has_selection and not self.unlock_btn.isChecked()
        )

    def _on_remove_selected_rows(self) -> None:
        if not self.config_name or not self.protocol or self.unlock_btn.isChecked():
            return

        selected_rows = sorted(
            {index.row() for index in self.log_table.selectionModel().selectedRows()}
        )
        if not selected_rows:
            return

        ledger_rows = self.protocol.get("log") or []
        if any(index >= len(ledger_rows) for index in selected_rows):
            QMessageBox.critical(
                self,
                "Remove Trial Records",
                "The selected table rows do not match the current study ledger. Refresh the study and try again.",
            )
            return

        answer = QMessageBox.question(
            self,
            "Remove Trial Records",
            f"Remove {len(selected_rows)} selected record(s) from this study? "
            "The current ledger will be saved as the previous-ledger backup.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return

        selected = set(selected_rows)
        remaining_rows = [
            dict(row) for index, row in enumerate(ledger_rows) if index not in selected
        ]
        try:
            service.update_experiment_log(self.config_name, remaining_rows)
            self.protocol["log"] = remaining_rows
            self._populate_table()
            self.data_changed.emit()
            QMessageBox.information(
                self,
                "Trial Records Removed",
                f"Removed {len(selected_rows)} record(s) from the study ledger.",
            )
        except Exception as exc:
            QMessageBox.critical(self, "Remove Trial Records Error", str(exc))

    def _on_save_table(self) -> None:
        if not self.config_name or not self.protocol:
            return
        try:
            cols = self.protocol["columns"]
            rows: List[Dict[str, Any]] = []
            for r in range(self.log_table.rowCount()):
                row_dict: Dict[str, Any] = {}
                for c, col_name in enumerate(cols):
                    item = self.log_table.item(r, c)
                    raw = item.text().strip() if item else ""
                    if raw == "":
                        row_dict[col_name] = None
                    else:
                        try:
                            row_dict[col_name] = float(raw) if "." in raw else int(raw)
                        except ValueError:
                            row_dict[col_name] = raw
                rows.append(row_dict)
            service.update_experiment_log(self.config_name, rows)
            self.unlock_btn.setChecked(False)
            self.data_changed.emit()
        except Exception as exc:
            QMessageBox.critical(self, "Save Error", str(exc))

    def _on_restore_backup(self) -> None:
        if not self.config_name:
            return
        answer = QMessageBox.question(
            self,
            "Restore Previous Ledger",
            "Replace the current ledger with the previous validated version? "
            "The current ledger will become the new backup.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            restored = service.restore_previous_ledger(self.config_name)
            QMessageBox.information(
                self,
                "Ledger Restored",
                f"Restored {restored} observation(s) from the previous ledger.",
            )
            self.data_changed.emit()
        except Exception as exc:
            QMessageBox.critical(self, "Restore Error", str(exc))

    def _set_batch_size(self, n: int) -> None:
        self.batch_size = n
        self.run_btn.setText(f"Find candidate settings (N={n})")

    def _clear_rec_results(self) -> None:
        while self.rec_results_layout.count():
            item = self.rec_results_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def _show_rec_placeholder(self, text: str) -> None:
        self._clear_rec_results()
        lbl = QLabel(text)
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl.setWordWrap(True)
        lbl.setStyleSheet(
            "background-color: #f8fafc; border: 1px solid #cbd5e1; border-radius: 8px; padding: 18px; color: #475569;"
        )
        self.rec_results_layout.addWidget(lbl)

    def _on_run_recommendation(self) -> None:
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
        self.run_btn.setText(f"Find candidate settings (N={self.batch_size})")
        self._render_recommendations(res)

    def _on_worker_error(self, msg: str) -> None:
        self.run_btn.setEnabled(True)
        self.run_btn.setText(f"Find candidate settings (N={self.batch_size})")
        self._show_rec_placeholder(f"Error: {msg}")

    def _on_check_diagnostics(self) -> None:
        if not self.config_name:
            return
        self.check_diagnostics_btn.setEnabled(False)
        self.model_reliability_label.setText("Calculating leave-one-out diagnostics...")
        self._diagnostics_worker = _DiagnosticsWorker(self.config_name)
        self._diagnostics_worker.finished_ok.connect(self._on_diagnostics_success)
        self._diagnostics_worker.failed.connect(self._on_diagnostics_error)
        self._diagnostics_worker.start()

    def _on_diagnostics_success(self, result: Dict[str, Any]) -> None:
        self.check_diagnostics_btn.setEnabled(True)
        if result.get("status") != "success" or not result.get("metrics"):
            self.model_reliability_label.setText(
                result.get("message", "Diagnostics are unavailable for the current data.")
            )
            return
        metrics = result["metrics"]
        self.model_reliability_label.setText(
            f"LOO (n={result['nSamples']}): MAE {metrics['mae']:.3g}, "
            f"RMSE {metrics['rmse']:.3g}, R² {metrics['r2Score']:.3f}, "
            f"95% interval coverage {metrics['picpCoverage']:.1f}%. "
            "Internal cross-validation only; not independent validation."
        )

    def _on_diagnostics_error(self, message: str) -> None:
        self.check_diagnostics_btn.setEnabled(True)
        self.model_reliability_label.setText(f"Could not calculate diagnostics: {message}")

    def _render_recommendations(self, res: Dict[str, Any]) -> None:
        self._clear_rec_results()
        if res.get("status") != "success" or not res.get("recommendation"):
            self._show_rec_placeholder(res.get("message") or "At least two completed observations are required.")
            return
        if not self.protocol:
            return

        # Candidate review actions
        banner = QFrame()
        banner.setStyleSheet("background-color: #f8fafc; border: 1px solid #cbd5e1; border-radius: 8px; padding: 8px;")
        bl = QHBoxLayout(banner)
        fill_btn = QPushButton("Use candidate as a planned trial")
        fill_btn.setObjectName("PrimaryButton")
        fill_btn.clicked.connect(lambda: self._fill_form(res["recommendation"]))
        bl.addWidget(QLabel(f"<b>{len(res.get('batch') or [])} candidate(s) based on {res.get('nObservations', '?')} completed observations</b>"))
        bl.addStretch()
        bl.addWidget(fill_btn)
        self.rec_results_layout.addWidget(banner)

        # Candidate grid
        grid = QGridLayout()
        for idx, cand in enumerate(res.get("batch") or []):
            frame = QFrame()
            frame.setStyleSheet("background-color: #ffffff; border: 1px solid #cbd5e1; border-radius: 6px; padding: 8px;")
            fl = QVBoxLayout(frame)
            fl.addWidget(
                QLabel(
                    f"<b>Candidate #{cand['candidateIndex']}</b> — estimated mean "
                    f"{cand['prediction']['mean']:.3f} "
                    f"(approx. 95% model interval {cand['prediction']['pi_lower']:.3f} to "
                    f"{cand['prediction']['pi_upper']:.3f})"
                )
            )
            vals = [
                f"{p['displayName']}: {cand['recommendation'][p['name']]:.3f}"
                if isinstance(cand["recommendation"][p["name"]], float)
                else f"{p['displayName']}: {cand['recommendation'][p['name']]}"
                for p in self.protocol["parameters"]
            ]
            lbl = QLabel(" | ".join(vals))
            lbl.setWordWrap(True)
            fl.addWidget(lbl)
            grid.addWidget(frame, idx // 2, idx % 2)
        grid_w = QWidget()
        grid_w.setLayout(grid)
        self.rec_results_layout.addWidget(grid_w)

        # Rationale
        r_lbl = QLabel(f"<b>Rationale:</b> {res.get('rationale', '')}")
        r_lbl.setWordWrap(True)
        r_lbl.setStyleSheet("background-color: #f8fafc; border: 1px solid #e2e8f0; border-radius: 6px; padding: 8px;")
        self.rec_results_layout.addWidget(r_lbl)
