"""Focused tests for the desktop shell and six-stage study workflow."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import QApplication, QPushButton
from matplotlib import rcParams

from src.desktop import main_window
from src.desktop.widgets.protocol_dialog import ProtocolBuilderDialog


def test_main_window_starts_at_home_and_opens_selected_study(monkeypatch):
    app = QApplication.instance() or QApplication([])
    detail = {
        "name": "example_campaign",
        "displayName": "Example Campaign",
        "noiseModel": "gaussian",
        "objective": {
            "name": "response",
            "displayName": "Response",
            "direction": "maximize",
        },
        "objectives": [{"name": "response", "displayName": "Response"}],
        "parameters": [
            {
                "name": "temperature",
                "displayName": "Temperature",
                "type": "continuous",
                "bounds": [20, 80],
                "units": "C",
            }
        ],
        "log": [
            {
                "Experiment_ID": "ORBIT-001",
                "temperature": 42.0,
                "response": None,
                "Status": "Planned",
                "Operator": "",
                "Notes": "",
            }
        ],
        "columns": ["Experiment_ID", "temperature", "response", "Status", "Operator", "Notes"],
        "columnDisplayNames": [
            "Experiment ID",
            "Temperature",
            "Response",
            "Status",
            "Operator",
            "Notes",
        ],
    }
    protocols = [
        {"filename": "example_campaign.yaml", "name": "Example Campaign"},
        {"filename": "second_campaign.yaml", "name": "Second Campaign"},
    ]
    monkeypatch.setattr(main_window.service, "list_protocols", lambda: protocols)
    monkeypatch.setattr(
        main_window.service,
        "get_protocol_detail",
        lambda filename: {
            **detail,
            "name": filename.removesuffix(".yaml"),
            "displayName": "Second Campaign"
            if filename == "second_campaign.yaml"
            else "Example Campaign",
        },
    )
    monkeypatch.setattr(
        main_window.service,
        "get_evaluation_data",
        lambda *_args, **_kwargs: {
            "convergenceHistory": [],
            "objectiveName": "Response",
        },
    )
    monkeypatch.setattr(
        main_window.service,
        "get_campaign_summary",
        lambda *_args, **_kwargs: {
            "bestObserved": None,
            "budgetSpent": 0.0,
            "budgetLimit": None,
            "completedTrials": 0,
            "totalTrials": 1,
            "objectiveName": "Response",
            "stoppingAdvice": "Record an observation.",
        },
    )

    window = main_window.OrbitMainWindow()

    assert [window.menuBar().actions()[i].text().replace("&", "") for i in range(8)] == [
        "File",
        "Edit",
        "View",
        "Study",
        "Experiment",
        "Analysis",
        "Window",
        "Help",
    ]
    assert [window.tabs.tabText(i) for i in range(window.tabs.count())] == [
        "Overview",
        "Design",
        "Run",
        "Results",
        "Analysis",
        "Report",
    ]
    assert window.tabs.currentWidget() is window.overview_tab
    assert window.active_config is None
    assert window.active_title.text() == "No study open."
    assert len(window.study_cards) == 4
    assert window.open_study_action.isEnabled()
    assert not window.save_study_action.isEnabled()
    assert not window.toolbar_run_button.isEnabled()
    assert not window.tabs.isTabEnabled(1)
    assert window.toolbar_new_button.text() == "New Study"
    assert window.toolbar_open_button.text() == "Open"
    assert window.toolbar_save_button.text() == "Save"
    assert not window.toolbar_save_button.isEnabled()
    assert window.toolbar_run_button.text() == "Run / Recommend"
    assert window.toolbar_export_button.text() == "Export"
    assert not hasattr(window, "study_selector")
    assert window.font().families()[:2] == ["Inter", "Segoe UI"]
    assert window.font().styleHint() == QFont.StyleHint.SansSerif
    assert "Inter" in QFontDatabase.families()
    assert app.font().pointSize() > 0
    assert rcParams["font.family"] == ["Inter"]

    window.home_search.setText("second")
    app.processEvents()
    assert sum(not card.isHidden() for card in window.study_cards) == 1

    window.home_search.clear()
    window.study_cards[0].findChild(QPushButton).click()
    assert window.active_config == "example_campaign.yaml"
    window.view_actions[1].trigger()
    assert window.tabs.currentIndex() == 1
    window.study_list_menu.actions()[1].trigger()
    assert window.active_config == "second_campaign.yaml"

    window._select_study("example_campaign.yaml")
    assert window.active_config == "example_campaign.yaml"
    assert window.active_title.text() == "Example Campaign"
    assert window.study_status_label.text() == "Study open"
    assert window.tabs.isTabEnabled(1)
    assert window.run_table.rowCount() == 1
    assert window.save_study_action.isEnabled()

    window.run_table.selectRow(0)
    app.processEvents()
    assert window.open_trial_results_button.isEnabled()
    window.open_trial_results_button.click()
    app.processEvents()
    assert window.tabs.currentIndex() == 3
    assert window.workbench_tab.editing_experiment_id == "ORBIT-001"
    assert window.workbench_tab.status_combo.currentText() == "Completed"

    window._on_close_study()
    assert window.active_config is None
    assert window.active_title.text() == "No study open."
    assert not window.tabs.isTabEnabled(1)

    window.close()
    app.processEvents()


def test_sugar_template_prefills_editable_study_design():
    app = QApplication.instance() or QApplication([])
    dialog = ProtocolBuilderDialog(template="sugar_dissolution")

    assert dialog.name_edit.text() == "sugar_dissolution_new"
    assert dialog.param_table.rowCount() == 2
    assert dialog.param_table.item(0, 0).text() == "Water Temp"
    assert dialog.param_table.item(1, 0).text() == "Stirring Speed"
    assert dialog.obj_table.item(0, 0).text() == "Dissolution Time"
    assert dialog.obj_table.cellWidget(0, 1).currentText() == "minimize"

    dialog.close()
    app.processEvents()
