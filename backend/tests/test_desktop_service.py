"""Tests for the in-process desktop service layer."""

import hashlib
import json
from types import SimpleNamespace

import pandas as pd
import pytest

from src.desktop import service


def test_list_protocols(test_study):
    protocols = service.list_protocols()
    assert isinstance(protocols, list)
    assert [protocol["filename"] for protocol in protocols] == [test_study]
    assert "filename" in protocols[0]


def test_get_protocol_detail(test_study):
    data = service.get_protocol_detail(test_study)
    assert data["name"] == "test_response"
    assert "parameters" in data
    assert "objective" in data


def test_get_evaluation_data(test_study):
    data = service.get_evaluation_data(test_study)
    assert "totalCompleted" in data
    assert "bestObserved" in data


def test_reproducibility_snapshot_contains_verifiable_inputs(monkeypatch, tmp_path):
    configs_dir = tmp_path / "configs"
    data_dir = tmp_path / "results" / "data"
    configs_dir.mkdir()
    data_dir.mkdir(parents=True)
    config_path = configs_dir / "study.yaml"
    config_bytes = b"experiment:\n  name: study\n"
    config_path.write_bytes(config_bytes)
    pyproject_path = tmp_path / "pyproject.toml"
    pyproject_path.write_text('[project]\nname = "adaptive-lab"\nversion = "1.2.3"\n', encoding="utf-8")
    data_path = data_dir / "study.csv"
    data_bytes = (
        b"Experiment_ID,Status,Response,Temp\n"
        b"ORBIT-001,Completed,12.5,50.0\n"
        b"ORBIT-002,Completed,11.8,50.0\n"
    )
    data_path.write_bytes(data_bytes)

    manager = SimpleNamespace(
        data_file=data_path,
        df=pd.DataFrame([
            {"Experiment_ID": "ORBIT-001", "Status": "Completed", "Response": 12.5, "Temp": 50.0},
            {"Experiment_ID": "ORBIT-002", "Status": "Completed", "Response": 11.8, "Temp": 50.0},
        ]),
        spec=SimpleNamespace(
            noise_model="gaussian",
            acquisition={"type": "expected_improvement"},
            parameters=[SimpleNamespace(name="Temp")],
        ),
        gp_config={},
        get_diagnostics=lambda: pytest.fail("Snapshot export must not run LOO diagnostics."),
    )
    monkeypatch.setattr(service, "ensure_working_dir", lambda: tmp_path)
    monkeypatch.setattr(service, "get_manager", lambda _config_name: manager)

    report = service.build_reproducibility_report("study.yaml")
    json.dumps(report, allow_nan=False)

    assert report["software"]["version"] == "1.2.3"
    assert report["protocol"]["sha256"] == hashlib.sha256(config_bytes).hexdigest()
    assert report["observationLedger"]["sha256"] == hashlib.sha256(data_bytes).hexdigest()
    assert report["observationLedger"]["rowCountsByStatus"]["Completed"] == 2
    assert report["observationLedger"]["completedRepeatedSettings"] == 1
    assert report["observationLedger"]["rows"][0]["Response"] == 12.5
    assert report["model"]["diagnostics"]["status"] == "not_computed"
    assert any("not independent" in note for note in report["interpretationNotes"])


def test_import_csv_rejects_undefined_columns_before_appending(test_study, monkeypatch, tmp_path):
    from src.orchestration.experiment_manager import ExperimentManager

    manager = ExperimentManager(test_study)
    manager.data_file = tmp_path / "observations.csv"
    manager.df = manager.df.iloc[0:0].copy()
    csv_path = tmp_path / "input.csv"
    pd.DataFrame([{
        "factor_a": 7.0,
        "factor_b": 50.0,
        "measurement_before": 100.0,
        "measurement_after": 10.0,
        "Status": "Completed",
        "Instrument_ID": "X1",
    }]).to_csv(csv_path, index=False)
    monkeypatch.setattr(service, "get_manager", lambda _config_name: manager)

    with pytest.raises(ValueError, match="Instrument_ID"):
        service.import_csv(test_study, str(csv_path))

    assert manager.df.empty
    assert not manager.data_file.exists()


def test_campaign_spend_excludes_planned_trials(monkeypatch):
    manager = SimpleNamespace(
        df=pd.DataFrame([
            {"Status": "Planned", "Response": None},
            {"Status": "Completed", "Response": 12.5},
        ]),
        spec=SimpleNamespace(
            objectives=[SimpleNamespace(name="Response", direction="maximize")],
            parameters=[],
            cost_per_trial=10.0,
            hours_per_trial=2.0,
            budget_limit=None,
        ),
    )
    monkeypatch.setattr(service, "get_manager", lambda _config_name: manager)

    summary = service.get_campaign_summary("study.yaml")

    assert summary["totalTrials"] == 2
    assert summary["executedTrials"] == 1
    assert summary["budgetSpent"] == 10.0
    assert summary["hoursSpent"] == 2.0


def test_campaign_summary_can_skip_stopping_model_fit(monkeypatch):
    manager = SimpleNamespace(
        df=pd.DataFrame(
            [{"Status": "Completed", "Response": float(index)} for index in range(5)]
        ),
        spec=SimpleNamespace(
            objectives=[SimpleNamespace(name="Response", direction="maximize")],
            parameters=[SimpleNamespace(type="continuous")],
            cost_per_trial=10.0,
            hours_per_trial=2.0,
            budget_limit=None,
        ),
        get_recommendation=lambda **_kwargs: pytest.fail("stopping advice should not fit a model"),
    )
    monkeypatch.setattr(service, "get_manager", lambda _config_name: manager)

    summary = service.get_campaign_summary("study.yaml", calculate_stopping_advice=False)

    assert summary["completedTrials"] == 5
    assert summary["shouldStop"] is False
    assert summary["stoppingAdvice"] == "Model ready — run recommendations to explore & exploit."


def test_create_study_does_not_overwrite_an_existing_study(monkeypatch, tmp_path):
    configs_dir = tmp_path / "configs"
    configs_dir.mkdir()
    existing_config = configs_dir / "study.yaml"
    original_config = b"existing study definition\n"
    existing_config.write_bytes(original_config)
    monkeypatch.setattr(service, "ensure_working_dir", lambda: tmp_path)

    with pytest.raises(FileExistsError, match="already exists"):
        service.create_protocol(
            name="study",
            parameters=[{"name": "temperature", "type": "continuous", "bounds": [10.0, 20.0]}],
            objective={"name": "response", "direction": "maximize"},
        )

    assert existing_config.read_bytes() == original_config
