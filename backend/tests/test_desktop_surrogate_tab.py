import os
import threading

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from src.desktop import service
from src.desktop.tabs.surrogate_tab import SurrogateModelTab


def test_surrogate_fit_is_deferred_and_runs_off_the_ui_thread(monkeypatch):
    app = QApplication.instance() or QApplication([])
    ui_thread_id = threading.get_ident()
    fit_thread_ids = []
    diagnostic_calls = []

    def fake_fit(*_args, **_kwargs):
        fit_thread_ids.append(threading.get_ident())
        return {"status": "insufficient_data", "message": "Need more completed observations."}

    monkeypatch.setattr(service, "get_surrogate_model", fake_fit)
    monkeypatch.setattr(service, "get_diagnostics", lambda *_args: diagnostic_calls.append(True))

    tab = SurrogateModelTab()
    tab._render_pareto = lambda: None
    tab.load_protocol(
        "example.yaml",
        {
            "parameters": [
                {"name": "factor_a", "displayName": "Factor A", "type": "continuous", "bounds": [0.0, 1.0]},
                {"name": "factor_b", "displayName": "Factor B", "type": "continuous", "bounds": [0.0, 1.0]},
            ]
        },
    )

    assert fit_thread_ids == []
    assert tab._needs_refresh

    tab.refresh()
    worker = tab._model_worker
    assert worker is not None
    assert worker.wait(5000)
    app.processEvents()

    assert fit_thread_ids
    assert fit_thread_ids[0] != ui_thread_id
    assert diagnostic_calls == []
    assert tab.status_label.text() == "Need more completed observations."
    assert tab.update_slice_btn.isEnabled()

    tab.close()
    app.processEvents()
