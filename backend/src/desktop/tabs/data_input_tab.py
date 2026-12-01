"""Data Input & Observation Log tab."""

from typing import Any, Dict, List, Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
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
    QVBoxLayout,
    QWidget,
)

from src.desktop import service


class DataInputTab(QWidget):
    """Form for logging new observations and viewing/editing the provenance CSV ledger."""

    data_changed = Signal()

    def __init__(self, parent: QWidget = None):
        super().__init__(parent)
        self.config_name: Optional[str] = None
        self.protocol: Optional[Dict[str, Any]] = None
        self.param_widgets: Dict[str, QWidget] = {}
        self.outcome_widgets: Dict[str, QWidget] = {}
        self.edit_unlocked: bool = False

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

        # Observation entry group
        entry_group = QGroupBox("Experimental Observation Data Entry")
        entry_layout = QVBoxLayout(entry_group)

        forms_row = QHBoxLayout()
        forms_row.setSpacing(24)

        self.param_form = QFormLayout()
        self.outcome_form = QFormLayout()

        param_box = QWidget()
        param_box_layout = QVBoxLayout(param_box)
        param_box_layout.setContentsMargins(0, 0, 0, 0)
        param_box_layout.addWidget(QLabel("<b>Protocol Parameters</b>"))
        param_box_layout.addLayout(self.param_form)
        param_box_layout.addStretch()

        outcome_box = QWidget()
        outcome_box_layout = QVBoxLayout(outcome_box)
        outcome_box_layout.setContentsMargins(0, 0, 0, 0)
        outcome_box_layout.addWidget(QLabel("<b>Measurements & Metadata</b>"))
        outcome_box_layout.addLayout(self.outcome_form)
        outcome_box_layout.addStretch()

        forms_row.addWidget(param_box, 1)
        forms_row.addWidget(outcome_box, 1)
        entry_layout.addLayout(forms_row)

        submit_row = QHBoxLayout()
        submit_row.addStretch()
        self.submit_btn = QPushButton("Log Observation")
        self.submit_btn.setObjectName("PrimaryButton")
        self.submit_btn.clicked.connect(self._on_submit)
        submit_row.addWidget(self.submit_btn)
        entry_layout.addLayout(submit_row)

        self.main_layout.addWidget(entry_group)

        # Observation log table group
        log_group = QGroupBox("Observation Provenance Ledger")
        log_layout = QVBoxLayout(log_group)

        table_toolbar = QHBoxLayout()
        self.row_count_label = QLabel("0 observations")
        self.unlock_btn = QPushButton("Unlock Table Editing")
        self.unlock_btn.setCheckable(True)
        self.unlock_btn.toggled.connect(self._on_toggle_edit)
        self.save_table_btn = QPushButton("Save Table Changes")
        self.save_table_btn.setVisible(False)
        self.save_table_btn.clicked.connect(self._on_save_table)

        table_toolbar.addWidget(self.row_count_label)
        table_toolbar.addStretch()
        table_toolbar.addWidget(self.unlock_btn)
        table_toolbar.addWidget(self.save_table_btn)
        log_layout.addLayout(table_toolbar)

        self.log_table = QTableWidget(0, 0)
        self.log_table.setMinimumHeight(280)
        self.log_table.setAlternatingRowColors(True)
        self.log_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        log_layout.addWidget(self.log_table)

        self.main_layout.addWidget(log_group)

    def load_protocol(self, config_name: str, protocol: Dict[str, Any]) -> None:
        self.config_name = config_name
        self.protocol = protocol
        self._rebuild_form()
        self._populate_table()

    def fill_recommendation(self, rec: Dict[str, Any]) -> None:
        """Populate parameter inputs with a recommended experiment vector."""
        if not self.protocol:
            return
        for p in self.protocol["parameters"]:
            name = p["name"]
            if name not in rec or name not in self.param_widgets:
                continue
            widget = self.param_widgets[name]
            val = rec[name]
            if isinstance(widget, QComboBox):
                widget.setCurrentText(str(val))
            elif isinstance(widget, QSpinBox):
                widget.setValue(int(round(float(val))))
            elif isinstance(widget, QDoubleSpinBox):
                widget.setValue(float(val))

    def _clear_layout(self, layout: QFormLayout) -> None:
        while layout.rowCount() > 0:
            layout.removeRow(0)

    def _rebuild_form(self) -> None:
        self._clear_layout(self.param_form)
        self._clear_layout(self.outcome_form)
        self.param_widgets.clear()
        self.outcome_widgets.clear()

        if not self.protocol:
            return

        for p in self.protocol["parameters"]:
            label = p["displayName"]
            if p.get("units"):
                label += f" ({p['units']})"

            if p["type"] == "categorical":
                combo = QComboBox()
                combo.addItems(p.get("categories") or [])
                self.param_form.addRow(label + ":", combo)
                self.param_widgets[p["name"]] = combo
            elif p["type"] == "integer":
                spin = QSpinBox()
                bounds = p.get("bounds") or [0, 1000000]
                spin.setRange(int(bounds[0]), int(bounds[1]))
                spin.setValue(int(bounds[0]))
                self.param_form.addRow(label + ":", spin)
                self.param_widgets[p["name"]] = spin
            else:
                dspin = QDoubleSpinBox()
                bounds = p.get("bounds") or [-1e9, 1e9]
                dspin.setDecimals(4)
                dspin.setRange(float(bounds[0]), float(bounds[1]))
                dspin.setValue(float(bounds[0]))
                self.param_form.addRow(label + ":", dspin)
                self.param_widgets[p["name"]] = dspin

        self.status_combo = QComboBox()
        self.status_combo.addItems(["Completed", "Planned", "Failed", "Excluded"])
        self.param_form.addRow("Execution Status:", self.status_combo)

        obj = self.protocol["objective"]
        if obj.get("derivedFrom"):
            for inp in obj["derivedFrom"]["inputs"]:
                dspin = QDoubleSpinBox()
                dspin.setDecimals(4)
                dspin.setRange(-1e9, 1e9)
                self.outcome_form.addRow(f"{inp} (Raw Input):", dspin)
                self.outcome_widgets[inp] = dspin
        else:
            dspin = QDoubleSpinBox()
            dspin.setDecimals(4)
            dspin.setRange(-1e9, 1e9)
            self.outcome_form.addRow(f"{obj['displayName']}:", dspin)
            self.outcome_widgets[obj["name"]] = dspin

        self.operator_edit = QLineEdit()
        self.operator_edit.setPlaceholderText("Researcher name or initials")
        self.notes_edit = QLineEdit()
        self.notes_edit.setPlaceholderText("Optional experimental notes")
        self.outcome_form.addRow("Operator:", self.operator_edit)
        self.outcome_form.addRow("Notes:", self.notes_edit)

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
                item = QTableWidgetItem(text)
                self.log_table.setItem(r_idx, c_idx, item)

        self.log_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)

    def _on_submit(self) -> None:
        if not self.config_name or not self.protocol:
            return
        try:
            payload: Dict[str, Any] = {
                "Status": self.status_combo.currentText(),
                "Operator": self.operator_edit.text().strip(),
                "Notes": self.notes_edit.text().strip(),
            }
            for name, widget in self.param_widgets.items():
                if isinstance(widget, QComboBox):
                    payload[name] = widget.currentText()
                elif isinstance(widget, (QSpinBox, QDoubleSpinBox)):
                    payload[name] = widget.value()

            for name, widget in self.outcome_widgets.items():
                if isinstance(widget, QDoubleSpinBox):
                    payload[name] = widget.value()

            res = service.log_experiment(self.config_name, payload)
            QMessageBox.information(self, "Observation Logged", res["message"])
            self.data_changed.emit()
        except Exception as exc:
            QMessageBox.critical(self, "Validation Error", str(exc))

    def _on_toggle_edit(self, checked: bool) -> None:
        self.edit_unlocked = checked
        self.save_table_btn.setVisible(checked)
        if checked:
            self.unlock_btn.setText("Lock Table Editing")
            self.log_table.setEditTriggers(
                QTableWidget.EditTrigger.DoubleClicked | QTableWidget.EditTrigger.EditKeyPressed
            )
        else:
            self.unlock_btn.setText("Unlock Table Editing")
            self.log_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)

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
            QMessageBox.information(self, "Saved", "Observation ledger updated.")
            self.unlock_btn.setChecked(False)
            self.data_changed.emit()
        except Exception as exc:
            QMessageBox.critical(self, "Save Error", str(exc))
