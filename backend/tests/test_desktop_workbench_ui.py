"""Focused tests for the guided desktop workflow controls."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QItemSelectionModel
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox

from src.desktop.tabs.workbench_tab import WorkbenchTab


def test_workbench_record_form_guides_status_and_keeps_typed_text_visible():
    app = QApplication.instance() or QApplication([])
    workbench = WorkbenchTab()

    assert workbench.workflow_tabs.count() == 3
    assert workbench.workflow_tabs.tabText(0) == "1. Plan trials"
    assert workbench.workflow_tabs.tabText(1) == "2. Record results"
    assert workbench.workflow_tabs.tabText(2) == "3. Choose next trial"
    workbench.protocol = {
        "parameters": [
            {
                "name": "temperature",
                "displayName": "Temperature",
                "type": "continuous",
                "bounds": [10, 100],
            }
        ],
        "objectives": [{"name": "response", "displayName": "Response"}],
        "objective": {"name": "response", "displayName": "Response"},
    }
    workbench._rebuild_form()
    assert workbench.status_combo.currentText() == "Planned"
    assert not workbench.outcome_widgets["response"].isEnabled()
    assert not workbench.measurement_hint.isHidden()
    assert workbench.submit_btn.text() == "Save planned trial"

    workbench.status_combo.setCurrentText("Completed")
    response = workbench.outcome_widgets["response"]
    assert response.isEnabled()
    assert workbench.measurement_hint.isHidden()
    assert workbench.submit_btn.text() == "Save completed result"
    response.lineEdit().selectAll()
    QTest.keyClicks(response.lineEdit(), "156.5")
    app.processEvents()
    assert response.lineEdit().text() == "156.5"
    assert response.value() == 156.5

    QTest.keyClicks(workbench.operator_edit, "Lab 1")
    app.processEvents()
    assert workbench.operator_edit.text() == "Lab 1"

    workbench.workflow_tabs.setCurrentIndex(2)
    assert workbench.workflow_tabs.currentIndex() == 2
    workbench.workflow_tabs.setCurrentIndex(0)
    assert workbench.workflow_tabs.currentIndex() == 0

    workbench.close()
    app.processEvents()


def test_selected_rows_can_be_removed_with_confirmation_and_previous_backup(monkeypatch):
    app = QApplication.instance() or QApplication([])
    workbench = WorkbenchTab()
    workbench.config_name = "sugar_dissolution"
    workbench.protocol = {
        "columns": ["Experiment_ID", "Status"],
        "columnDisplayNames": ["Experiment ID", "Status"],
        "log": [
            {"Experiment_ID": "ORBIT-001", "Status": "Completed"},
            {"Experiment_ID": "ORBIT-002", "Status": "Completed"},
            {"Experiment_ID": "ORBIT-003", "Status": "Planned"},
        ],
    }
    workbench._populate_table()
    workbench.log_table.selectRow(0)
    workbench.log_table.selectionModel().select(
        workbench.log_table.model().index(1, 0),
        QItemSelectionModel.SelectionFlag.Select
        | QItemSelectionModel.SelectionFlag.Rows,
    )
    assert len(workbench.log_table.selectionModel().selectedRows()) == 2
    assert workbench.remove_selected_btn.isEnabled()

    workbench.unlock_btn.setChecked(True)
    assert not workbench.remove_selected_btn.isEnabled()
    workbench.unlock_btn.setChecked(False)
    assert workbench.remove_selected_btn.isEnabled()

    answers = iter(
        [
            QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes,
        ]
    )
    updates = []
    monkeypatch.setattr(
        QMessageBox, "question", lambda *_args: next(answers)
    )
    monkeypatch.setattr(QMessageBox, "information", lambda *_args: None)
    monkeypatch.setattr(
        "src.desktop.tabs.workbench_tab.service.update_experiment_log",
        lambda config_name, rows: updates.append((config_name, rows)),
    )

    workbench._on_remove_selected_rows()
    assert updates == []
    assert len(workbench.protocol["log"]) == 3

    workbench._on_remove_selected_rows()
    assert updates == [
        ("sugar_dissolution", [{"Experiment_ID": "ORBIT-003", "Status": "Planned"}])
    ]
    assert workbench.protocol["log"] == updates[0][1]
    assert workbench.log_table.rowCount() == 1

    workbench.close()
    app.processEvents()
