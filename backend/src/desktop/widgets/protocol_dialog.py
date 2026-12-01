"""Modal dialog for building and saving a multi-objective O.R.B.I.T. YAML protocol."""

from typing import Any, Dict, List, Optional

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from src.desktop import service


class ProtocolBuilderDialog(QDialog):
    """Interactive dialog to define parameters, multiple objectives, budget, and simulator."""

    def __init__(self, parent: QWidget = None, template: Optional[str] = None):
        super().__init__(parent)
        self.setWindowTitle("Create a Study")
        self.resize(820, 680)
        self.created_filename: str = ""

        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        template_names = {
            "sugar_dissolution": "sugar_dissolution_new",
            "process_optimization": "process_optimization_new",
            "blank": "new_study",
        }
        introduction = QLabel(
            "A study captures the settings you control, the outcomes you measure, and optional rules "
            "for allowed settings. Template values are starting points: review and adapt them to your "
            "approved study before collecting data."
        )
        introduction.setWordWrap(True)
        introduction.setStyleSheet("color: #475569; padding: 4px;")
        layout.addWidget(introduction)

        # Study metadata & budget assumptions
        meta_form = QFormLayout()
        self.name_edit = QLineEdit(template_names.get(template or "blank", "new_study"))
        self.noise_combo = QComboBox()
        self.noise_combo.addItems(["gaussian", "heteroscedastic"])
        self.noise_combo.setToolTip(
            "Choose a measurement-noise assumption for the model; it does not estimate lab error automatically."
        )

        budget_row = QHBoxLayout()
        self.cost_spin = QDoubleSpinBox()
        self.cost_spin.setRange(0.0, 1_000_000.0)
        self.cost_spin.setValue(250.0)
        self.cost_spin.setPrefix("$")
        self.hours_spin = QDoubleSpinBox()
        self.hours_spin.setRange(0.0, 10000.0)
        self.hours_spin.setValue(4.0)
        self.hours_spin.setSuffix(" hrs")
        self.budget_spin = QDoubleSpinBox()
        self.budget_spin.setRange(0.0, 10_000_000.0)
        self.budget_spin.setValue(0.0)
        self.budget_spin.setPrefix("$")
        self.budget_spin.setSpecialValueText("Unlimited")
        budget_row.addWidget(QLabel("Cost/Trial:"))
        budget_row.addWidget(self.cost_spin)
        budget_row.addWidget(QLabel("Time/Trial:"))
        budget_row.addWidget(self.hours_spin)
        budget_row.addWidget(QLabel("Budget Limit:"))
        budget_row.addWidget(self.budget_spin)

        self.sim_combo = QComboBox()
        self.sim_combo.addItem("None (physical laboratory workflow)", None)
        for sim in service.list_lab_simulators():
            self.sim_combo.addItem(f"Virtual Lab: {sim['name']}", sim["id"])

        meta_form.addRow("Study Name:", self.name_edit)
        meta_form.addRow("Measurement noise assumption:", self.noise_combo)
        meta_form.addRow("Estimated trial cost and time:", budget_row)
        meta_form.addRow("Optional Virtual Lab:", self.sim_combo)
        layout.addLayout(meta_form)

        # Parameters table
        param_header = QHBoxLayout()
        param_header.addWidget(QLabel("<b>What can you change?</b>"))
        param_header.addStretch()
        add_param_btn = QPushButton("+ Add Parameter")
        add_param_btn.clicked.connect(self._add_default_param_row)
        remove_param_btn = QPushButton("Remove Selected")
        remove_param_btn.clicked.connect(self._remove_selected_param)
        param_header.addWidget(add_param_btn)
        param_header.addWidget(remove_param_btn)
        layout.addLayout(param_header)

        self.param_table = QTableWidget(0, 6)
        self.param_table.setHorizontalHeaderLabels(
            ["Name", "Type", "Min Bound", "Max Bound", "Categories (comma-sep)", "Units"]
        )
        self.param_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.param_table.setMinimumHeight(140)
        layout.addWidget(self.param_table)

        if template == "sugar_dissolution":
            self._add_param_row("Water Temp", "continuous", "20.0", "40.0", "", "C")
            self._add_param_row("Stirring Speed", "continuous", "100.0", "400.0", "", "rpm")
        elif template == "process_optimization":
            self._add_param_row("Temperature", "continuous", "20.0", "100.0", "", "C")
            self._add_param_row("Concentration", "continuous", "0.1", "10.0", "", "g/L")
        else:
            self._add_param_row("Temperature", "continuous", "300.0", "500.0", "", "K")
            self._add_param_row("Dosage", "continuous", "10.0", "100.0", "", "mg/L")

        # Objectives table (supports multi-objective Pareto analysis)
        obj_header = QHBoxLayout()
        obj_header.addWidget(QLabel("<b>What do you measure?</b>"))
        obj_header.addStretch()
        add_obj_btn = QPushButton("+ Add Objective")
        add_obj_btn.clicked.connect(self._add_default_obj_row)
        remove_obj_btn = QPushButton("Remove Selected")
        remove_obj_btn.clicked.connect(self._remove_selected_obj)
        obj_header.addWidget(add_obj_btn)
        obj_header.addWidget(remove_obj_btn)
        layout.addLayout(obj_header)

        self.obj_table = QTableWidget(0, 4)
        self.obj_table.setHorizontalHeaderLabels(
            ["Objective Name", "Direction", "Derived Expression (Optional)", "Derived Inputs (comma-sep)"]
        )
        self.obj_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.obj_table.setMinimumHeight(110)
        layout.addWidget(self.obj_table)
        if template == "sugar_dissolution":
            self._add_obj_row("Dissolution Time", "minimize", "", "")
        elif template == "process_optimization":
            self._add_obj_row("Response", "maximize", "", "")
        else:
            self._add_obj_row("Yield", "maximize", "", "")

        # Constraints
        c_form = QFormLayout()
        self.constraints_edit = QLineEdit()
        self.constraints_edit.setPlaceholderText("Optional; separate conditions with commas")
        self.constraints_edit.setToolTip(
            "Software constraints filter allowed settings; they do not establish physical laboratory safety."
        )
        c_form.addRow("Allowed-setting rules:", self.constraints_edit)
        layout.addLayout(c_form)

        # Action buttons
        btn_row = QHBoxLayout()
        btn_row.addStretch()
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        create_btn = QPushButton("Create Study")
        create_btn.setObjectName("PrimaryButton")
        create_btn.clicked.connect(self._on_create)
        btn_row.addWidget(cancel_btn)
        btn_row.addWidget(create_btn)
        layout.addLayout(btn_row)

    def _add_default_param_row(self) -> None:
        idx = self.param_table.rowCount() + 1
        self._add_param_row(f"Param_{idx}", "continuous", "0.0", "100.0", "", "")

    def _add_param_row(self, name: str, ptype: str, min_b: str, max_b: str, cats: str, units: str) -> None:
        row = self.param_table.rowCount()
        self.param_table.insertRow(row)
        self.param_table.setItem(row, 0, QTableWidgetItem(name))

        type_combo = QComboBox()
        type_combo.addItems(["continuous", "integer", "categorical"])
        type_combo.setCurrentText(ptype)
        self.param_table.setCellWidget(row, 1, type_combo)

        self.param_table.setItem(row, 2, QTableWidgetItem(min_b))
        self.param_table.setItem(row, 3, QTableWidgetItem(max_b))
        self.param_table.setItem(row, 4, QTableWidgetItem(cats))
        self.param_table.setItem(row, 5, QTableWidgetItem(units))

    def _remove_selected_param(self) -> None:
        row = self.param_table.currentRow()
        if row >= 0:
            self.param_table.removeRow(row)

    def _add_default_obj_row(self) -> None:
        idx = self.obj_table.rowCount() + 1
        self._add_obj_row(f"Objective_{idx}", "minimize", "", "")

    def _add_obj_row(self, name: str, direction: str, expr: str, inputs: str) -> None:
        row = self.obj_table.rowCount()
        self.obj_table.insertRow(row)
        self.obj_table.setItem(row, 0, QTableWidgetItem(name))

        dir_combo = QComboBox()
        dir_combo.addItems(["maximize", "minimize"])
        dir_combo.setCurrentText(direction)
        self.obj_table.setCellWidget(row, 1, dir_combo)

        self.obj_table.setItem(row, 2, QTableWidgetItem(expr))
        self.obj_table.setItem(row, 3, QTableWidgetItem(inputs))

    def _remove_selected_obj(self) -> None:
        if self.obj_table.rowCount() <= 1:
            return
        row = self.obj_table.currentRow()
        if row >= 0:
            self.obj_table.removeRow(row)

    def _on_create(self) -> None:
        try:
            params: List[Dict[str, Any]] = []
            for r in range(self.param_table.rowCount()):
                name = self.param_table.item(r, 0).text().strip()
                ptype = self.param_table.cellWidget(r, 1).currentText()
                min_b = self.param_table.item(r, 2).text().strip()
                max_b = self.param_table.item(r, 3).text().strip()
                cats = self.param_table.item(r, 4).text().strip()
                units = self.param_table.item(r, 5).text().strip()

                p_dict: Dict[str, Any] = {"name": name, "type": ptype}
                if ptype in ("continuous", "integer"):
                    p_dict["bounds"] = [float(min_b), float(max_b)]
                else:
                    p_dict["categories"] = [c.strip() for c in cats.split(",") if c.strip()]
                if units:
                    p_dict["units"] = units
                params.append(p_dict)

            if not params:
                raise ValueError("At least one parameter is required.")

            objectives: List[Dict[str, Any]] = []
            for r in range(self.obj_table.rowCount()):
                o_name = self.obj_table.item(r, 0).text().strip()
                o_dir = self.obj_table.cellWidget(r, 1).currentText()
                expr = self.obj_table.item(r, 2).text().strip()
                inputs = [i.strip() for i in self.obj_table.item(r, 3).text().split(",") if i.strip()]
                obj_dict: Dict[str, Any] = {"name": o_name, "direction": o_dir}
                if expr and inputs:
                    obj_dict["derived_from"] = {"expression": expr, "inputs": inputs}
                objectives.append(obj_dict)

            constraints = [c.strip() for c in self.constraints_edit.text().split(",") if c.strip()]
            budget_limit = self.budget_spin.value() if self.budget_spin.value() > 0 else None

            res = service.create_protocol(
                name=self.name_edit.text().strip(),
                parameters=params,
                objectives=objectives,
                constraints=constraints,
                noise_model=self.noise_combo.currentText(),
                cost_per_trial=self.cost_spin.value(),
                hours_per_trial=self.hours_spin.value(),
                budget_limit=budget_limit,
                simulator_id=self.sim_combo.currentData(),
            )
            self.created_filename = res["filename"]
            self.accept()
        except Exception as exc:
            QMessageBox.critical(self, "Study Setup Error", str(exc))
