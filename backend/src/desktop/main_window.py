"""Main desktop application window for O.R.B.I.T."""

import csv
import html
import json
import logging
import os
from pathlib import Path
import sys
from typing import Any, Callable, Dict, List, Optional

from matplotlib import font_manager, rcParams
from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QFont, QFontDatabase
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHeaderView,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QToolBar,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from src.desktop import service
from src.desktop.tabs.surrogate_tab import SurrogateModelTab
from src.desktop.tabs.virtual_lab_tab import VirtualLabTab
from src.desktop.tabs.workbench_tab import WorkbenchTab
from src.desktop.widgets.protocol_dialog import ProtocolBuilderDialog


logger = logging.getLogger(__name__)


# Monaco is Apple's proprietary font, so it is never bundled: it is used when
# installed on the machine, with standard Windows monospace fonts as fallback.
APP_FONT_FAMILIES = ["Monaco", "Consolas", "Courier New"]


def _system_monaco_path() -> Optional[Path]:
    """Return an installed Monaco font file (per-user or system-wide), if any."""
    font_dirs = []
    local_appdata = os.environ.get("LOCALAPPDATA")
    if local_appdata:
        font_dirs.append(Path(local_appdata) / "Microsoft" / "Windows" / "Fonts")
    font_dirs.append(Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts")
    for font_dir in font_dirs:
        for name in ("Monaco.ttf", "monaco.ttf"):
            candidate = font_dir / name
            if candidate.is_file():
                return candidate
    return None


def _register_monaco_font() -> bool:
    """Make an installed Monaco available to Qt and Matplotlib."""
    qt_ok = "Monaco" in QFontDatabase.families()
    font_path = _system_monaco_path()
    if font_path is None:
        if not qt_ok:
            logger.info("Monaco is not installed; using %s.", APP_FONT_FAMILIES[1:])
        return qt_ok
    if not qt_ok and QFontDatabase.addApplicationFont(str(font_path)) < 0:
        logger.warning("Qt could not load Monaco from %s.", font_path)
        return False
    font_manager.fontManager.addfont(str(font_path))
    return True


def _configure_matplotlib_font() -> None:
    rcParams["font.family"] = ["monospace"]
    rcParams["font.monospace"] = APP_FONT_FAMILIES + ["DejaVu Sans Mono"]
    rcParams["axes.unicode_minus"] = False


APP_STYLESHEET = """
QMainWindow, QWidget {
    background-color: #f7f6f2;
    color: #0f172a;
    font-family: "Monaco", "Consolas", "Courier New", monospace;
    font-size: 10pt;
}
QToolTip {
    font-family: "Monaco", "Consolas", "Courier New", monospace;
    font-size: 9pt;
}
QMenuBar, QMenu, QToolBar, QStatusBar {
    font-family: "Monaco", "Consolas", "Courier New", monospace;
    font-size: 9pt;
}
QMenuBar {
    background-color: #f7f6f2;
    border-bottom: 1px solid #cbd5e1;
}
QMenuBar::item {
    padding: 6px 10px;
}
QMenuBar::item:selected, QMenu::item:selected {
    background-color: #e7f2ef;
}
QToolBar {
    background-color: #fffefc;
    border: none;
    border-bottom: 1px solid #cbd5e1;
    spacing: 8px;
    padding: 8px 18px;
}
QToolBar QToolButton {
    padding: 7px 12px;
    border-radius: 6px;
}
QToolBar QToolButton:disabled {
    color: #94a3b8;
    background-color: #f1f0ec;
}
QStatusBar {
    border-top: 1px solid #e2e8f0;
    background-color: #fffefc;
}
QGroupBox {
    font-weight: bold;
    border: 1px solid #cbd5e1;
    border-radius: 8px;
    margin-top: 14px;
    padding: 16px 14px 12px;
    background-color: #ffffff;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
    color: #0f172a;
}
QPushButton {
    background-color: #ffffff;
    border: 1px solid #cbd5e1;
    border-radius: 6px;
    padding: 8px 14px;
    font-weight: 600;
    color: #0f172a;
}
QPushButton:hover {
    background-color: #f1f5f9;
    border-color: #94a3b8;
}
QPushButton:checked {
    background-color: #0f172a;
    color: #ffffff;
    border-color: #0f172a;
}
QPushButton#PrimaryButton {
    background-color: #0f766e;
    color: #ffffff;
    border: 1px solid #0f766e;
}
QPushButton#PrimaryButton:hover {
    background-color: #115e59;
}
QPushButton#DangerButton {
    color: #b91c1c;
    border-color: #fca5a5;
}
QPushButton#DangerButton:hover {
    background-color: #fef2f2;
}
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox {
    border: 1px solid #cbd5e1;
    border-radius: 6px;
    padding: 7px 10px;
    background-color: #fffefc;
    color: #0f172a;
    selection-background-color: #2563eb;
    selection-color: #ffffff;
}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus {
    border-color: #2563eb;
    background-color: #f8fafc;
}
QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled {
    color: #64748b;
    background-color: #f1f5f9;
}
QTableWidget {
    border: 1px solid #cbd5e1;
    border-radius: 6px;
    gridline-color: #e2e8f0;
    selection-background-color: #d7efea;
    selection-color: #0f172a;
}
QTableWidget::item {
    padding: 7px 9px;
}
QHeaderView::section {
    background-color: #f1f5f9;
    color: #0f172a;
    font-weight: bold;
    padding: 8px;
    border: none;
    border-bottom: 1px solid #cbd5e1;
    border-right: 1px solid #e2e8f0;
}
QTabWidget::pane {
    border: 1px solid #cbd5e1;
    border-radius: 8px;
    background-color: #fffefc;
}
QTabBar::tab {
    background-color: #f1f0ec;
    border: 1px solid #cbd5e1;
    border-bottom: none;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    padding: 10px 18px;
    margin-right: 6px;
    font-weight: 600;
    color: #475569;
}
QTabBar::tab:selected {
    background-color: #fffefc;
    color: #0f766e;
    border-bottom: 2px solid #0f766e;
}
"""


class OrbitMainWindow(QMainWindow):
    """Primary desktop window hosting the O.R.B.I.T. scientific workflow."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("O.R.B.I.T. — Bayesian Experimental Design")
        self.resize(1440, 900)
        self.setMinimumSize(760, 560)
        app_font = QFont()
        _register_monaco_font()
        app_font = QFont()
        app_font.setFamilies(APP_FONT_FAMILIES)
        app_font.setStyleHint(QFont.StyleHint.Monospace)
        app_font.setPointSize(10)
        QApplication.setFont(app_font)
        self.setFont(app_font)
        self.setStyleSheet(APP_STYLESHEET)
        _configure_matplotlib_font()

        self.protocols: List[Dict[str, str]] = []
        self.active_config: Optional[str] = None
        self.protocol_detail: Optional[Dict[str, Any]] = None
        self.study_cards: List[QFrame] = []

        self._build_menus()
        self._build_toolbar()
        self.setCentralWidget(self._build_workspace())
        self._load_protocols()
        self.tabs.setCurrentIndex(0)
        self._set_workspace_enabled(False)
        self.statusBar().showMessage("Ready")

    def _create_action(self, text: str, callback, shortcut: Optional[str] = None) -> QAction:
        action = QAction(text, self)
        action.triggered.connect(callback)
        if shortcut:
            action.setShortcut(shortcut)
        return action

    @staticmethod
    def _bind_callback(callback: Callable[..., Any], *args: Any) -> Callable[[], Any]:
        return lambda: callback(*args)

    def _navigate_to_stage(self, index: int) -> None:
        self.tabs.setCurrentIndex(index)

    def _build_menus(self) -> None:
        menu_bar = self.menuBar()
        file_menu = menu_bar.addMenu("&File")
        self.new_study_action = self._create_action("New Study", self._on_new_protocol, "Ctrl+N")
        self.open_study_action = self._create_action("Open Study...", self._on_open_study, "Ctrl+O")
        self.save_study_action = self._create_action("Save", self._on_save_study, "Ctrl+S")
        self.export_csv_action = self._create_action("Export Experiment Log...", self._on_export_csv, "Ctrl+Shift+E")
        self.snapshot_action = self._create_action(
            "Export Research Snapshot...", self._on_export_research_snapshot, "Ctrl+Shift+S"
        )
        self.refresh_action = self._create_action("Refresh Studies", self._on_refresh, "F5")
        file_menu.addAction(self.new_study_action)
        file_menu.addAction(self.open_study_action)
        file_menu.addAction(self.save_study_action)
        file_menu.addSeparator()
        file_menu.addAction(self.export_csv_action)
        file_menu.addAction(self.snapshot_action)
        file_menu.addSeparator()
        file_menu.addAction(self.refresh_action)
        file_menu.addSeparator()
        file_menu.addAction(self._create_action("Exit", self.close, "Alt+F4"))

        edit_menu = menu_bar.addMenu("&Edit")
        self.find_studies_action = self._create_action(
            "Find Studies...", self._focus_study_search, "Ctrl+F"
        )
        self.select_records_action = self._create_action(
            "Select All Results", self._select_all_results, "Ctrl+A"
        )
        edit_menu.addAction(self.find_studies_action)
        edit_menu.addAction(self.select_records_action)

        view_menu = menu_bar.addMenu("&View")
        self.view_actions = []
        stage_names = ("Overview", "Design", "Run", "Results", "Analysis", "Report")
        for index, title in enumerate(stage_names):
            action = self._create_action(
                title,
                self._bind_callback(self._navigate_to_stage, index),
                f"Ctrl+{index + 1}" if index < 6 else None,
            )
            view_menu.addAction(action)
            self.view_actions.append(action)

        study_menu = menu_bar.addMenu("&Study")
        study_menu.addAction(self.new_study_action)
        study_menu.addAction(self.open_study_action)
        self.close_study_action = self._create_action("Close Study", self._on_close_study)
        study_menu.addAction(self.close_study_action)
        self.delete_study_action = self._create_action("Delete Active Study...", self._on_delete_protocol)
        study_menu.addAction(self.delete_study_action)
        study_menu.addSeparator()
        self.study_list_menu = study_menu.addMenu("Available Studies")
        self.study_menu = study_menu

        experiment_menu = menu_bar.addMenu("&Experiment")
        self.design_trials_action = self._create_action(
            "Design Starter Trials", lambda: self.tabs.setCurrentIndex(1)
        )
        self.record_results_action = self._create_action(
            "Record Results", lambda: self.tabs.setCurrentIndex(3)
        )
        self.run_recommend_action = self._create_action(
            "Run / Recommend", self._on_run_recommend
        )
        experiment_menu.addAction(self.design_trials_action)
        experiment_menu.addAction(self.record_results_action)
        experiment_menu.addAction(self.run_recommend_action)

        analysis_menu = menu_bar.addMenu("&Analysis")
        self.diagnostics_action = self._create_action(
            "Check Model Diagnostics", self._on_check_diagnostics
        )
        analysis_menu.addAction(self.diagnostics_action)
        self.refresh_analysis_action = self._create_action(
            "Refresh Analysis", self._refresh_analysis
        )
        analysis_menu.addAction(self.refresh_analysis_action)

        window_menu = menu_bar.addMenu("&Window")
        window_menu.addAction(self._create_action("Home", lambda: self.tabs.setCurrentIndex(0)))
        window_menu.addAction(self._create_action("Refresh Workspace", self._on_refresh, "Ctrl+R"))

        help_menu = menu_bar.addMenu("&Help")
        help_menu.addAction(self._create_action("Quick Start Guide", self._show_quick_start))
        help_menu.addAction(
            self._create_action(
                "About O.R.B.I.T.",
                lambda: QMessageBox.about(
                    self,
                    "About O.R.B.I.T.",
                    "O.R.B.I.T. is an adaptive experimental-design workspace for planning, recording, "
                    "and reviewing research campaigns.",
                ),
            )
        )

    def _build_toolbar(self) -> None:
        toolbar = QToolBar("Main Toolbar", self)
        toolbar.setObjectName("MainToolbar")
        self.main_toolbar = toolbar
        toolbar.setMovable(False)
        toolbar.setFloatable(False)
        self.addToolBar(Qt.ToolBarArea.TopToolBarArea, toolbar)
        self.toolbar_new_button = self._add_toolbar_button(toolbar, "New Study", self.new_study_action)
        self.toolbar_open_button = self._add_toolbar_button(toolbar, "Open", self.open_study_action)
        self.toolbar_save_button = self._add_toolbar_button(toolbar, "Save", self.save_study_action)
        toolbar.addSeparator()
        self.toolbar_run_button = self._add_toolbar_button(
            toolbar, "Run / Recommend", self.run_recommend_action
        )
        self.toolbar_export_button = QToolButton(toolbar)
        self.toolbar_export_button.setText("Export")
        self.toolbar_export_button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        self.toolbar_export_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        export_menu = QMenu(self.toolbar_export_button)
        self.toolbar_export_button.setMenu(export_menu)
        export_menu.addAction(self.export_csv_action)
        export_menu.addAction(self.snapshot_action)
        toolbar.addWidget(self.toolbar_export_button)

    @staticmethod
    def _add_toolbar_button(toolbar: QToolBar, text: str, action: QAction) -> QToolButton:
        button = QToolButton(toolbar)
        button.setDefaultAction(action)
        button.setText(text)
        button.setToolTip(action.text())
        button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        button.setMinimumWidth(button.fontMetrics().horizontalAdvance(text) + 28)
        toolbar.addWidget(button)
        return button

    def _build_workspace(self) -> QWidget:
        workspace = QWidget()
        layout = QVBoxLayout(workspace)
        layout.setContentsMargins(24, 14, 24, 20)
        layout.setSpacing(12)

        context_bar = QFrame()
        context_bar.setObjectName("StudyContextBar")
        context_bar.setStyleSheet(
            "QFrame#StudyContextBar { background: #fffefc; border: 1px solid #e5e2da; "
            "border-radius: 8px; }"
        )
        context_layout = QHBoxLayout(context_bar)
        context_layout.setContentsMargins(16, 10, 16, 10)
        context_layout.setSpacing(10)
        self.active_title = QLabel("No study open.")
        self.active_title.setObjectName("ActiveStudyTitle")
        self.active_title.setTextFormat(Qt.TextFormat.PlainText)
        self.active_title.setStyleSheet("font-size: 12pt; font-weight: 700; color: #172554;")
        self.active_subtitle = QLabel("Open a study or create one to begin.")
        self.active_subtitle.setStyleSheet("color: #64748b;")
        self.study_status_label = QLabel("No study open")
        self.study_status_label.setStyleSheet(
            "background: #f1f0ec; color: #475569; border-radius: 10px; padding: 5px 10px; "
            "font-size: 9pt; font-weight: 600;"
        )
        context_layout.addWidget(self.active_title)
        context_layout.addWidget(self.active_subtitle, 1)
        context_layout.addWidget(self.study_status_label)
        layout.addWidget(context_bar)

        self.tabs = QTabWidget()
        self.tabs.setObjectName("WorkflowTabs")
        self.overview_tab = self._build_overview_tab()
        self.workbench_tab = WorkbenchTab()
        self.surrogate_tab = SurrogateModelTab()
        self.virtual_lab_tab = VirtualLabTab()
        self.design_page = self.workbench_tab.workflow_tabs.widget(0)
        self.results_page = self.workbench_tab.workflow_tabs.widget(1)
        self.recommendation_page = self.workbench_tab.workflow_tabs.widget(2)
        for index in reversed(range(self.workbench_tab.workflow_tabs.count())):
            self.workbench_tab.workflow_tabs.removeTab(index)
        self.workbench_tab.workflow_tabs.hide()
        self.workbench_tab.hide()

        self.run_tab = self._build_run_tab()
        self.analysis_tab = self._build_analysis_tab()
        self.report_tab = self._build_report_tab()
        self.tabs.addTab(self.overview_tab, "Overview")
        self.tabs.addTab(self.design_page, "Design")
        self.tabs.addTab(self.run_tab, "Run")
        self.tabs.addTab(self.results_page, "Results")
        self.tabs.addTab(self.analysis_tab, "Analysis")
        self.tabs.addTab(self.report_tab, "Report")
        self.tabs.currentChanged.connect(self._on_workspace_tab_changed)

        self.workbench_tab.stage_requested.connect(self._open_workbench_stage)
        self.workbench_tab.data_changed.connect(self._on_data_changed)
        self.virtual_lab_tab.protocol_created.connect(self._on_vlab_protocol_created)
        self.virtual_lab_tab.data_changed.connect(self._on_data_changed)

        layout.addWidget(self.tabs, 1)
        return workspace

    def _build_overview_tab(self) -> QWidget:
        page = QWidget()
        page.setObjectName("HomePage")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(22, 20, 22, 22)
        layout.setSpacing(16)

        title = QLabel("Your research workspace")
        title.setStyleSheet("font-size: 21pt; font-weight: 700; color: #172554;")
        layout.addWidget(title)
        intro = QLabel("Plan experiments, keep observations organized, and make the next decision with context.")
        intro.setWordWrap(True)
        intro.setStyleSheet("font-size: 10pt; color: #64748b;")
        layout.addWidget(intro)

        self.active_summary_label = QLabel("")
        self.active_summary_label.setWordWrap(True)
        self.active_summary_label.setStyleSheet(
            "background: #fffefc; border: 1px solid #e5e2da; border-radius: 8px; "
            "padding: 12px; color: #334155;"
        )
        self.active_summary_label.setVisible(False)
        layout.addWidget(self.active_summary_label)

        action_row = QHBoxLayout()
        self.home_new_button = QPushButton("New Study")
        self.home_new_button.setObjectName("PrimaryButton")
        self.home_new_button.clicked.connect(self._on_new_protocol)
        self.home_open_button = QPushButton("Open study")
        self.home_open_button.clicked.connect(self._on_open_study)
        action_row.addWidget(self.home_new_button)
        action_row.addWidget(self.home_open_button)
        action_row.addStretch()
        layout.addLayout(action_row)

        self.home_search = QLineEdit()
        self.home_search.setObjectName("StudySearch")
        self.home_search.setPlaceholderText("Search studies by name or objective...")
        self.home_search.textChanged.connect(self._filter_study_cards)
        layout.addWidget(self.home_search)

        studies_heading = QLabel("Studies")
        studies_heading.setStyleSheet("font-size: 13pt; font-weight: 700; color: #172554;")
        layout.addWidget(studies_heading)
        self.study_grid = QGridLayout()
        self.study_grid.setSpacing(14)
        self.study_grid.setColumnStretch(0, 1)
        self.study_grid.setColumnStretch(1, 1)
        layout.addLayout(self.study_grid)

        support_row = QHBoxLayout()
        templates_button = QPushButton("Study templates")
        templates_button.clicked.connect(lambda: self._on_study_templates())
        guide_button = QPushButton("Quick-start guide")
        guide_button.clicked.connect(self._show_quick_start)
        practice_button = QPushButton("Virtual Lab practice")
        practice_button.clicked.connect(lambda: self._show_analysis_tool(2))
        support_row.addWidget(templates_button)
        support_row.addWidget(guide_button)
        support_row.addStretch()
        support_row.addWidget(practice_button)
        layout.addLayout(support_row)
        layout.addStretch()

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setWidget(page)
        return scroll

    def _build_run_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(22, 20, 22, 22)
        layout.setSpacing(14)

        title = QLabel("Run your planned experiment")
        title.setStyleSheet("font-size: 18pt; font-weight: 700; color: #172554;")
        layout.addWidget(title)
        instruction = QLabel(
            "O.R.B.I.T. prepares and tracks settings; it does not operate physical lab equipment. "
            "Carry out the selected trial using your approved lab procedure, then enter the measured "
            "outcome under Results."
        )
        instruction.setWordWrap(True)
        instruction.setStyleSheet(
            "background: #e7f2ef; border: 1px solid #b7d9d2; border-radius: 8px; "
            "padding: 12px; color: #164e48;"
        )
        layout.addWidget(instruction)
        layout.addWidget(QLabel("Planned trials"))
        self.run_table = QTableWidget(0, 0)
        self.run_table.setObjectName("PlannedTrialsTable")
        self.run_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.run_table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.run_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.run_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        layout.addWidget(self.run_table, 1)
        self.open_trial_results_button = QPushButton("Record results for selected trial")
        self.open_trial_results_button.setObjectName("PrimaryButton")
        self.open_trial_results_button.setEnabled(False)
        self.open_trial_results_button.clicked.connect(self._open_selected_trial_results)
        self.run_table.itemSelectionChanged.connect(
            lambda: self.open_trial_results_button.setEnabled(
                bool(self.run_table.selectionModel().selectedRows())
            )
        )
        layout.addWidget(self.open_trial_results_button, 0, Qt.AlignmentFlag.AlignRight)
        return page

    def _build_analysis_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(8, 8, 8, 8)
        self.analysis_tools = QTabWidget()
        self.analysis_tools.addTab(self.recommendation_page, "Recommend")
        self.analysis_tools.addTab(self.surrogate_tab, "Model")
        self.analysis_tools.addTab(self.virtual_lab_tab, "Virtual Lab")
        self.analysis_tools.currentChanged.connect(self._on_analysis_tool_changed)
        layout.addWidget(self.analysis_tools)
        return page

    def _build_report_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(22, 20, 22, 22)
        layout.setSpacing(14)
        title = QLabel("Study report")
        title.setStyleSheet("font-size: 18pt; font-weight: 700; color: #172554;")
        layout.addWidget(title)
        self.report_summary = QLabel(
            "Open a study to review its setup and export a reproducibility snapshot."
        )
        self.report_summary.setWordWrap(True)
        self.report_summary.setStyleSheet(
            "background: #fffefc; border: 1px solid #e5e2da; border-radius: 8px; padding: 14px;"
        )
        layout.addWidget(self.report_summary)
        export_csv_button = QPushButton("Export results CSV")
        export_csv_button.clicked.connect(self._on_export_csv)
        export_snapshot_button = QPushButton("Export reproducibility snapshot")
        export_snapshot_button.setObjectName("PrimaryButton")
        export_snapshot_button.clicked.connect(self._on_export_research_snapshot)
        actions = QHBoxLayout()
        actions.addWidget(export_csv_button)
        actions.addWidget(export_snapshot_button)
        actions.addStretch()
        layout.addLayout(actions)
        layout.addStretch()
        return page

    def _open_workbench_stage(self, stage_index: int) -> None:
        outer_index = {0: 1, 1: 3, 2: 4}.get(stage_index, 1)
        self.tabs.setCurrentIndex(outer_index)
        if stage_index == 2:
            self.analysis_tools.setCurrentIndex(0)

    def _show_analysis_tool(self, index: int) -> None:
        self.tabs.setCurrentIndex(4)
        self.analysis_tools.setCurrentIndex(index)

    def _make_study_card(
        self,
        title: str,
        subtitle: str,
        status: str,
        progress: int,
        progress_text: str,
        callback,
        search_text: str,
        button_text: str = "Open study",
    ) -> QFrame:
        card = QFrame()
        card.setObjectName("StudyCard")
        card.setStyleSheet(
            "QFrame#StudyCard { background: #fffefc; border: 1px solid #e5e2da; "
            "border-radius: 8px; }"
        )
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(16, 14, 16, 14)
        card_layout.setSpacing(8)
        heading_row = QHBoxLayout()
        heading = QLabel(title)
        heading.setTextFormat(Qt.TextFormat.PlainText)
        heading.setStyleSheet("font-size: 11pt; font-weight: 700; color: #172554;")
        heading.setWordWrap(True)
        status_label = QLabel(status)
        status_label.setStyleSheet(
            "background: #e7f2ef; color: #115e59; border-radius: 9px; "
            "padding: 3px 8px; font-size: 8pt; font-weight: 600;"
        )
        heading_row.addWidget(heading, 1)
        heading_row.addWidget(status_label, 0, Qt.AlignmentFlag.AlignTop)
        card_layout.addLayout(heading_row)

        description = QLabel(subtitle)
        description.setTextFormat(Qt.TextFormat.PlainText)
        description.setWordWrap(True)
        description.setStyleSheet("color: #64748b; font-size: 9pt;")
        card_layout.addWidget(description)
        progress_bar = QProgressBar()
        progress_bar.setRange(0, 100)
        progress_bar.setValue(progress)
        progress_bar.setTextVisible(False)
        progress_bar.setFixedHeight(7)
        progress_bar.setStyleSheet(
            "QProgressBar { background: #e8e6e0; border: none; border-radius: 3px; }"
            "QProgressBar::chunk { background: #0f766e; border-radius: 3px; }"
        )
        card_layout.addWidget(progress_bar)
        card_layout.addWidget(QLabel(progress_text))
        open_button = QPushButton(button_text)
        open_button.clicked.connect(callback)
        card_layout.addWidget(open_button, 0, Qt.AlignmentFlag.AlignRight)
        card.setProperty("searchText", search_text.casefold())
        self.study_cards.append(card)
        return card

    def _refresh_home_cards(self) -> None:
        while self.study_grid.count():
            item = self.study_grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self.study_cards = []
        index = 0
        for protocol in self.protocols:
            filename = protocol["filename"]
            try:
                detail = service.get_protocol_detail(filename)
            except Exception as exc:
                logger.exception("Could not load study preview for %s.", filename)
                card = self._make_study_card(
                    protocol["name"],
                    f"Study preview unavailable: {exc}",
                    "Unavailable",
                    0,
                    "Open to retry loading this study",
                    self._bind_callback(self._select_study, filename),
                    protocol["name"],
                )
            else:
                rows = detail.get("log") or []
                completed = sum(row.get("Status") == "Completed" for row in rows)
                planned = sum(row.get("Status") == "Planned" for row in rows)
                status = "In progress" if planned else ("Data recorded" if completed else "Not started")
                total = len(rows)
                progress = int(100 * completed / total) if total else 0
                objective = detail["objective"]["displayName"]
                subtitle = f"Objective: {objective} · {len(detail.get('parameters') or [])} parameters"
                progress_text = f"{completed} completed · {planned} planned"
                card = self._make_study_card(
                    detail["displayName"],
                    subtitle,
                    status,
                    progress,
                    progress_text,
                    self._bind_callback(self._select_study, filename),
                    f"{detail['displayName']} {objective}",
                )
            self.study_grid.addWidget(card, index // 2, index % 2)
            index += 1

        templates = [
            ("Sugar dissolution template", "Explore temperature and stirring effects on dissolution time.", "sugar_dissolution"),
            ("Process optimization template", "Start with controllable factors and a measurable response.", "process_optimization"),
        ]
        for title, subtitle, template_id in templates:
            card = self._make_study_card(
                title,
                subtitle,
                "Template",
                0,
                "No observations yet · ready to customize",
                self._bind_callback(self._on_study_templates, template_id),
                f"{title} {subtitle}",
                "Use template",
            )
            self.study_grid.addWidget(card, index // 2, index % 2)
            index += 1
        self._filter_study_cards(self.home_search.text())

    def _filter_study_cards(self, query: str) -> None:
        normalized = query.strip().casefold()
        for card in self.study_cards:
            card.setVisible(not normalized or normalized in str(card.property("searchText")))

    def _load_protocols(self) -> None:
        self.protocols = service.list_protocols()
        available = {protocol["filename"] for protocol in self.protocols}
        if self.active_config not in available:
            self.active_config = None
            self.protocol_detail = None
        self._rebuild_study_menu()
        self._refresh_home_cards()
        if self.active_config:
            self._load_active_detail()
        else:
            self._clear_active_study()

    def _refresh_active_summary(self) -> None:
        if not self.active_config or not self.protocol_detail:
            self.active_summary_label.clear()
            self.active_summary_label.setVisible(False)
            return
        try:
            summary = service.get_campaign_summary(
                self.active_config,
                calculate_stopping_advice=False,
            )
        except Exception as exc:
            logger.exception("Could not calculate the overview for %s.", self.active_config)
            self.active_summary_label.setText(f"Study overview unavailable: {exc}")
            self.active_summary_label.setVisible(True)
            return

        best = summary["bestObserved"]
        best_text = "No completed results" if best is None else f"{best:.4g}"
        budget = f"${summary['budgetSpent']:,.0f}"
        if summary.get("budgetLimit") is not None:
            budget += f" / ${summary['budgetLimit']:,.0f}"
        self.active_summary_label.setText(
            f"<b>Study overview</b> · {summary['completedTrials']} completed of "
            f"{summary['totalTrials']} recorded · Best observed "
            f"{html.escape(str(summary['objectiveName']))}: {best_text} · "
            f"Budget spent: {budget}<br>{html.escape(str(summary['stoppingAdvice']))}"
        )
        self.active_summary_label.setVisible(True)

    def _rebuild_study_menu(self) -> None:
        self.study_list_menu.clear()
        for protocol in self.protocols:
            filename = protocol["filename"]
            suffix = " (open)" if filename == self.active_config else ""
            action = self._create_action(
                f"{protocol['name']}{suffix}",
                self._bind_callback(self._select_study, filename),
            )
            self.study_list_menu.addAction(action)
        self.open_study_action.setEnabled(bool(self.protocols))

    def _select_study(self, filename: str) -> None:
        if filename not in {protocol["filename"] for protocol in self.protocols}:
            QMessageBox.warning(self, "Study Not Found", "That study is no longer available.")
            self._load_protocols()
            return
        self.active_config = filename
        self._load_active_detail()

    def _load_active_detail(self) -> None:
        if not self.active_config:
            self._clear_active_study()
            return
        try:
            detail = service.get_protocol_detail(self.active_config)
        except Exception as exc:
            self.active_config = None
            self._clear_active_study()
            QMessageBox.critical(self, "Study Load Error", str(exc))
            return

        self.protocol_detail = detail
        rows = detail.get("log") or []
        completed = sum(row.get("Status") == "Completed" for row in rows)
        planned = sum(row.get("Status") == "Planned" for row in rows)
        self.active_title.setText(detail["displayName"])
        self.active_subtitle.setText(
            f"{detail['objective']['displayName']} · {len(detail['parameters'])} parameters · "
            f"{completed} completed · {planned} planned"
        )
        self.study_status_label.setText("Study open")
        self.study_status_label.setStyleSheet(
            "background: #e7f2ef; color: #115e59; border-radius: 10px; padding: 5px 10px; "
            "font-size: 9pt; font-weight: 600;"
        )
        self.workbench_tab.load_protocol(self.active_config, detail)
        self.surrogate_tab.load_protocol(self.active_config, detail)
        self.virtual_lab_tab.load_protocol(self.active_config, detail)
        self._refresh_active_summary()
        self._refresh_run_page()
        self._refresh_report_page()
        self._refresh_home_cards()
        self._set_workspace_enabled(True)
        self._rebuild_study_menu()

    def _clear_active_study(self) -> None:
        self.protocol_detail = None
        self.active_title.setText("No study open.")
        self.active_subtitle.setText("Open a study or create one to begin.")
        self.study_status_label.setText("No study open")
        self.study_status_label.setStyleSheet(
            "background: #f1f0ec; color: #475569; border-radius: 10px; padding: 5px 10px; "
            "font-size: 9pt; font-weight: 600;"
        )
        self.report_summary.setText(
            "Open a study to review its setup and export a reproducibility snapshot."
        )
        self.active_summary_label.clear()
        self.active_summary_label.setVisible(False)
        self.run_table.setRowCount(0)
        self.run_table.setColumnCount(0)
        self._set_workspace_enabled(False)
        self.tabs.setCurrentIndex(0)
        self._rebuild_study_menu()

    def _set_workspace_enabled(self, enabled: bool) -> None:
        for index in range(1, self.tabs.count()):
            self.tabs.setTabEnabled(index, enabled)
        for index, action in enumerate(self.view_actions):
            action.setEnabled(enabled or index == 0)
        self.delete_study_action.setEnabled(enabled)
        self.close_study_action.setEnabled(enabled)
        self.save_study_action.setEnabled(enabled)
        self.export_csv_action.setEnabled(enabled)
        self.snapshot_action.setEnabled(enabled)
        self.diagnostics_action.setEnabled(enabled)
        self.design_trials_action.setEnabled(enabled)
        self.record_results_action.setEnabled(enabled)
        self.run_recommend_action.setEnabled(enabled)
        self.refresh_analysis_action.setEnabled(enabled)
        self.toolbar_export_button.setEnabled(enabled)
        self.toolbar_run_button.setEnabled(enabled)
        self.select_records_action.setEnabled(enabled)

    def _refresh_run_page(self) -> None:
        detail = self.protocol_detail
        if not detail:
            self.run_table.setRowCount(0)
            self.run_table.setColumnCount(0)
            return
        parameters = detail.get("parameters") or []
        columns = ["Experiment ID"] + [parameter["displayName"] for parameter in parameters]
        self.run_table.setColumnCount(len(columns))
        self.run_table.setHorizontalHeaderLabels(columns)
        planned_rows = [row for row in detail.get("log") or [] if row.get("Status") == "Planned"]
        self.run_table.setRowCount(len(planned_rows))
        for row_index, row in enumerate(planned_rows):
            experiment_id = str(row.get("Experiment_ID") or "")
            self.run_table.setItem(row_index, 0, QTableWidgetItem(experiment_id))
            self.run_table.item(row_index, 0).setData(Qt.ItemDataRole.UserRole, experiment_id)
            for column_index, parameter in enumerate(parameters, start=1):
                value = row.get(parameter["name"])
                text = "" if value is None else str(value)
                if parameter.get("units"):
                    text = f"{text} {parameter['units']}".strip()
                self.run_table.setItem(row_index, column_index, QTableWidgetItem(text))
        self.run_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.ResizeToContents
        )
        self.open_trial_results_button.setEnabled(False)

    def _open_selected_trial_results(self) -> None:
        row_index = self.run_table.currentRow()
        if row_index < 0 or not self.protocol_detail:
            return
        item = self.run_table.item(row_index, 0)
        experiment_id = item.data(Qt.ItemDataRole.UserRole) if item else None
        log_rows = self.protocol_detail.get("log") or []
        log_index = next(
            (
                index
                for index, row in enumerate(log_rows)
                if str(row.get("Experiment_ID") or "") == str(experiment_id)
            ),
            -1,
        )
        if log_index < 0:
            QMessageBox.warning(self, "Trial Not Found", "Refresh the study and select the trial again.")
            return
        self.tabs.setCurrentIndex(3)
        self.workbench_tab.log_table.selectRow(log_index)
        self.workbench_tab._on_load_selected_planned_trial()

    def _refresh_report_page(self) -> None:
        detail = self.protocol_detail
        if not detail:
            return
        rows = detail.get("log") or []
        completed = sum(row.get("Status") == "Completed" for row in rows)
        planned = sum(row.get("Status") == "Planned" for row in rows)
        objective = detail["objective"]
        self.report_summary.setText(
            f"<b>{html.escape(str(detail['displayName']))}</b><br>"
            f"Objective: {html.escape(str(objective['displayName']))} "
            f"({html.escape(str(objective['direction']))})<br>"
            f"Parameters: {len(detail.get('parameters') or [])} · "
            f"Completed trials: {completed} · Planned trials: {planned}<br><br>"
            "The reproducibility snapshot includes the study configuration, data hashes, and software metadata."
        )

    def _on_data_changed(self) -> None:
        if self.active_config:
            self._load_active_detail()

    def _on_workspace_tab_changed(self, index: int) -> None:
        if index == 4 and self.analysis_tools.currentIndex() == 1:
            self.surrogate_tab.refresh()

    def _on_analysis_tool_changed(self, index: int) -> None:
        if index == 1 and self.tabs.currentIndex() == 4:
            self.surrogate_tab.refresh()

    def _on_vlab_protocol_created(self, filename: str) -> None:
        self.active_config = filename
        self._load_protocols()

    def _on_new_protocol(self) -> None:
        dlg = ProtocolBuilderDialog(self)
        if dlg.exec() and dlg.created_filename:
            self.active_config = dlg.created_filename
            self._load_protocols()

    def _on_study_templates(self, template: Optional[str] = None) -> None:
        template_names = {
            "sugar_dissolution": "Sugar dissolution",
            "process_optimization": "General process optimization",
            "blank": "Blank study",
        }
        if template is None:
            selected, accepted = QInputDialog.getItem(
                self,
                "Study Templates",
                "Choose a starting template:",
                list(template_names.values()),
                0,
                False,
            )
            if not accepted:
                return
            template = next(key for key, value in template_names.items() if value == selected)
        dlg = ProtocolBuilderDialog(self, template=template)
        if dlg.exec() and dlg.created_filename:
            self.active_config = dlg.created_filename
            self._load_protocols()

    def _on_open_study(self) -> None:
        if not self.protocols:
            QMessageBox.information(self, "Open Study", "There are no studies to open yet.")
            return
        choices = [protocol["name"] for protocol in self.protocols]
        selected, accepted = QInputDialog.getItem(
            self, "Open Study", "Choose a study:", choices, 0, False
        )
        if accepted:
            protocol = next(item for item in self.protocols if item["name"] == selected)
            self._select_study(protocol["filename"])

    def _on_close_study(self) -> None:
        self.active_config = None
        self._clear_active_study()

    def _on_save_study(self) -> None:
        if not self.active_config or not self.protocol_detail:
            return
        if self.workbench_tab.unlock_btn.isChecked():
            self.workbench_tab._on_save_table()
            return
        try:
            service.update_experiment_log(
                self.active_config,
                self.protocol_detail.get("log") or [],
            )
        except Exception as exc:
            QMessageBox.critical(self, "Save Study Error", str(exc))
            return
        self.statusBar().showMessage("Study data saved.", 4000)

    def _on_run_recommend(self) -> None:
        if not self.active_config:
            return
        self._show_analysis_tool(0)
        self.workbench_tab._on_run_recommendation()

    def _on_check_diagnostics(self) -> None:
        if not self.active_config:
            return
        self._show_analysis_tool(0)
        self.workbench_tab._on_check_diagnostics()

    def _refresh_analysis(self) -> None:
        if not self.active_config:
            return
        self._show_analysis_tool(1)
        self.surrogate_tab.refresh()

    def _focus_study_search(self) -> None:
        self.tabs.setCurrentIndex(0)
        self.home_search.setFocus()

    def _select_all_results(self) -> None:
        if self.active_config:
            self.tabs.setCurrentIndex(3)
            self.workbench_tab.log_table.selectAll()

    def _show_quick_start(self) -> None:
        QMessageBox.information(
            self,
            "O.R.B.I.T. Quick Start",
            "<b>1. Create or open a study.</b> Define the factors you control and the outcome you measure.<br>"
            "<b>2. Design.</b> Generate planned settings or import an existing results file.<br>"
            "<b>3. Run.</b> Perform each trial using your approved laboratory procedure; O.R.B.I.T. "
            "does not control physical lab equipment.<br>"
            "<b>4. Results.</b> Record the actual settings and measured outcomes for completed trials.<br>"
            "<b>5. Analysis.</b> Review the model, diagnostics, and candidate suggestions before deciding "
            "what to try next.<br>"
            "<b>6. Report.</b> Export the observation data and reproducibility snapshot.",
        )

    def _on_delete_protocol(self) -> None:
        if not self.active_config:
            return
        reply = QMessageBox.question(
            self,
            "Delete Study",
            f"Delete study '{self.active_config}' and its observation ledger?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            try:
                service.delete_protocol(self.active_config)
                self.active_config = None
                self._load_protocols()
            except Exception as exc:
                QMessageBox.critical(self, "Delete Study Error", str(exc))

    def _on_export_csv(self) -> None:
        if not self.protocol_detail or not self.protocol_detail.get("log"):
            QMessageBox.information(self, "Export CSV", "No observation data available to export.")
            return

        default_name = f"{self.protocol_detail['name']}_experiment_log.csv"
        path, _ = QFileDialog.getSaveFileName(self, "Export Experiment Log", default_name, "CSV Files (*.csv)")
        if not path:
            return

        cols = self.protocol_detail["columns"]
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=cols)
            writer.writeheader()
            for row in self.protocol_detail["log"]:
                writer.writerow({c: row.get(c, "") for c in cols})

        QMessageBox.information(self, "Export Complete", f"Saved observation log to:\n{path}")

    def _on_export_research_snapshot(self) -> None:
        if not self.active_config:
            QMessageBox.information(self, "Research Snapshot", "Select a study first.")
            return

        default_name = f"{Path(self.active_config).stem}_research_snapshot.json"
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Export Reproducibility Snapshot",
            default_name,
            "JSON Files (*.json)",
        )
        if not path:
            return

        try:
            report = service.build_reproducibility_report(self.active_config)
            with open(path, "w", encoding="utf-8") as report_file:
                json.dump(report, report_file, indent=2, ensure_ascii=False, allow_nan=False)
        except Exception as exc:
            QMessageBox.critical(self, "Snapshot Export Error", str(exc))
            return

        QMessageBox.information(self, "Export Complete", f"Saved reproducibility snapshot to:\n{path}")

    def _on_refresh(self) -> None:
        self._load_protocols()
