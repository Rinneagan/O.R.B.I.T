import shutil
from pathlib import Path

import pytest

from src.desktop import service
from src.orchestration.experiment_manager import ExperimentManager


@pytest.fixture
def test_study(tmp_path, monkeypatch):
    configs_dir = tmp_path / "configs"
    configs_dir.mkdir()
    source_configs = Path(__file__).resolve().parents[1] / "configs"
    for milestone_config in source_configs.glob("milestone*.yaml"):
        shutil.copy2(milestone_config, configs_dir / milestone_config.name)
    monkeypatch.chdir(tmp_path)

    created = service.create_protocol(
        name="test_response",
        parameters=[
            {"name": "factor_a", "type": "continuous", "bounds": [4.0, 9.0]},
            {"name": "factor_b", "type": "continuous", "bounds": [20.0, 150.0]},
        ],
        objective={
            "name": "response",
            "direction": "maximize",
            "derived_from": {
                "expression": "measurement_before - measurement_after",
                "inputs": ["measurement_before", "measurement_after"],
            },
        },
    )
    return created["filename"]


@pytest.fixture
def seeded_test_manager(test_study):
    manager = ExperimentManager(test_study)
    manager.add_experiments([
        {
            "factor_a": 4.5,
            "factor_b": 35.0,
            "measurement_before": 100.0,
            "measurement_after": 80.0,
            "Status": "Completed",
        },
        {
            "factor_a": 5.5,
            "factor_b": 65.0,
            "measurement_before": 100.0,
            "measurement_after": 40.0,
            "Status": "Completed",
        },
        {
            "factor_a": 8.0,
            "factor_b": 120.0,
            "measurement_before": 100.0,
            "measurement_after": 20.0,
            "Status": "Completed",
        },
    ])
    return manager
