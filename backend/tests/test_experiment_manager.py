import pytest
import pandas as pd
import numpy as np
from pathlib import Path
from src.orchestration.experiment_manager import ExperimentManager

@pytest.fixture
def temp_manager(test_study, tmp_path):
    manager = ExperimentManager(test_study)
    manager.data_file = tmp_path / "test_lab_experiments.csv"
    manager.df = pd.DataFrame(columns=manager.columns)
    return manager

def test_raw_data_validation(temp_manager):
    """Test parameter bound validation."""
    
    # Invalid factor value
    with pytest.raises(ValueError, match="out of bounds"):
        temp_manager.add_experiment({"factor_a": 15, "Status": "Planned"})
        
    # Invalid Status
    with pytest.raises(ValueError, match="Status must be one of"):
        temp_manager.add_experiment({"Status": "Unknown"})

def test_derived_response_calculation(temp_manager):
    """Test that a derived response is calculated only for completed runs."""
    
    # Completed run with valid data
    exp_id = temp_manager.add_experiment({
        "factor_a": 7.0,
        "factor_b": 50.0,
        "measurement_before": 100.0,
        "measurement_after": 10.0,
        "Status": "Completed"
    })
    
    # Check that the response was calculated
    row = temp_manager.df[temp_manager.df['Experiment_ID'] == exp_id].iloc[0]
    assert np.isclose(row['response'], 90.0)
    
    # Planned run should not calculate efficiency yet
    exp_id_planned = temp_manager.add_experiment({
        "factor_a": 7.0,
        "factor_b": 50.0,
        "measurement_before": 100.0,
        "measurement_after": 10.0,
        "Status": "Planned"
    })
    
    row_planned = temp_manager.df[temp_manager.df['Experiment_ID'] == exp_id_planned].iloc[0]
    assert pd.isna(row_planned['response'])

def test_status_exclusions(temp_manager):
    """Test that only Completed runs are returned in the valid dataset."""
    
    temp_manager.add_experiment({"factor_a": 7, "factor_b": 50, "measurement_before": 100, "measurement_after": 20, "Status": "Completed"})
    temp_manager.add_experiment({"factor_a": 6, "factor_b": 60, "measurement_before": 100, "measurement_after": 10, "Status": "Completed"})
    temp_manager.add_experiment({"factor_a": 8, "factor_b": 40, "measurement_before": 100, "measurement_after": 80, "Status": "Failed"})
    temp_manager.add_experiment({"factor_a": 7.5, "factor_b": 55, "measurement_before": 100, "measurement_after": 50, "Status": "Excluded"})
    
    X, y, alpha = temp_manager.get_valid_dataset()
    
    assert X.shape == (2, 2)
    assert y.shape == (2,)
    # The first two derived responses are 80 and 90.
    assert 80.0 in y
    assert 90.0 in y

def test_integration_full_path(temp_manager):
    """
    Integration Test: 
    User Input -> Model Update -> Acquisition Calculation -> Recommendation
    """
    
    # 1. User inputs initial experiments
    temp_manager.add_experiment({"factor_a": 7.0, "factor_b": 50.0, "measurement_before": 100.0, "measurement_after": 80.0, "Status": "Completed"})
    temp_manager.add_experiment({"factor_a": 6.5, "factor_b": 70.0, "measurement_before": 100.0, "measurement_after": 10.0, "Status": "Completed"})
    temp_manager.add_experiment({"factor_a": 8.0, "factor_b": 30.0, "measurement_before": 100.0, "measurement_after": 95.0, "Status": "Completed"})
    
    # 2. Get Recommendation
    rec = temp_manager.get_recommendation()
    
    # 3. Validate Recommendation Payload
    assert rec["status"] == "success"
    
    # Recommendation must lie inside the configured factor bounds.
    assert 4.0 <= rec["recommendation"]["factor_a"] <= 9.0
    assert 20.0 <= rec["recommendation"]["factor_b"] <= 150.0
    
    # Prediction must exist
    assert "mean" in rec["prediction"]
    assert "pi_lower" in rec["prediction"]
    assert "pi_upper" in rec["prediction"]
    
    # Predictive interval must wrap the mean
    assert rec["prediction"]["pi_lower"] <= rec["prediction"]["mean"] <= rec["prediction"]["pi_upper"]
    
    # Rationale must exist
    assert isinstance(rec["rationale"], str)
    assert len(rec["rationale"]) > 0

def test_malicious_expression(temp_manager):
    """Test that asteval rejects a malicious payload injected into schema."""
    # Temporarily modify spec to have a malicious expression
    temp_manager.spec.objectives[0].derived_from.expression = "__import__('os').system('echo pwned')"
    
    with pytest.raises(ValueError, match="Failed to calculate derived quantity"):
        temp_manager.add_experiment({
            "factor_a": 7.0, "factor_b": 50.0,
            "measurement_before": 100.0, "measurement_after": 10.0,
            "Status": "Completed"
        })

def _valid_observation(factor_a=7.0):
    return {
        "factor_a": factor_a,
        "factor_b": 50.0,
        "measurement_before": 100.0,
        "measurement_after": 10.0,
        "Status": "Completed",
    }

def test_trial_entry_enforces_protocol_constraints(temp_manager):
    temp_manager.spec.constraints = ["factor_a <= 6.0"]

    with pytest.raises(ValueError, match="protocol constraints"):
        temp_manager.add_experiment(_valid_observation(factor_a=7.0))

    assert temp_manager.df.empty
    assert not temp_manager.data_file.exists()

def test_completed_trial_requires_all_derived_inputs(temp_manager):
    observation = _valid_observation()
    del observation["measurement_after"]

    with pytest.raises(ValueError, match="requires inputs"):
        temp_manager.add_experiment(observation)

    assert temp_manager.df.empty

def test_repeated_settings_are_kept_as_separate_observations(temp_manager):
    first = _valid_observation(factor_a=6.0)
    second = _valid_observation(factor_a=6.0)
    second["measurement_after"] = 20.0

    ids = temp_manager.add_experiments([first, second])

    assert ids[0] != ids[1]
    assert len(temp_manager.df) == 2
    assert temp_manager.df["factor_a"].tolist() == [6.0, 6.0]
    assert temp_manager.df["response"].tolist() == [90.0, 80.0]

def test_integer_recommendations_return_integer_settings(temp_manager):
    temp_manager.spec.parameters[0].type = "integer"
    for factor_a, measurement_after in ((4, 80.0), (6, 40.0), (9, 60.0)):
        temp_manager.add_experiment({
            "factor_a": factor_a,
            "factor_b": 50.0,
            "measurement_before": 100.0,
            "measurement_after": measurement_after,
            "Status": "Completed",
        })

    recommendation = temp_manager.get_recommendation()["recommendation"]

    assert isinstance(recommendation["factor_a"], int)
    assert 4 <= recommendation["factor_a"] <= 9

def test_batch_append_is_atomic_and_keeps_previous_ledger(temp_manager):
    first = _valid_observation(factor_a=6.0)
    temp_manager.add_experiment(first)
    original_csv = temp_manager.data_file.read_text(encoding="utf-8")

    with pytest.raises(ValueError, match="out of bounds"):
        temp_manager.add_experiments([
            _valid_observation(factor_a=5.0),
            _valid_observation(factor_a=15.0),
        ])

    assert len(temp_manager.df) == 1
    assert temp_manager.data_file.read_text(encoding="utf-8") == original_csv

    temp_manager.add_experiment(_valid_observation(factor_a=5.0))
    backup_path = temp_manager.data_file.with_suffix(".csv.bak")
    assert backup_path.exists()
    assert backup_path.read_text(encoding="utf-8") == original_csv

    restored_count = temp_manager.restore_backup()

    assert restored_count == 1
    assert len(temp_manager.df) == 1
    assert temp_manager.data_file.read_text(encoding="utf-8") == original_csv
    assert "ORBIT-002" in backup_path.read_text(encoding="utf-8")


def test_study_works_without_research_config_files(test_study, seeded_test_manager):
    """The packaged app ships only study protocols, not configs/milestone*.yaml."""
    from pathlib import Path

    from src.orchestration.experiment_manager import ExperimentManager

    for milestone in Path("configs").glob("milestone*.yaml"):
        milestone.unlink()

    manager = ExperimentManager(test_study)
    assert manager.get_recommendation(batch_size=2)["status"] == "success"
    assert manager.get_diagnostics()["status"] == "success"
