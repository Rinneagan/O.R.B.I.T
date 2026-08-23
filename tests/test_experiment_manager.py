import pytest
import pandas as pd
import numpy as np
from pathlib import Path
from src.orchestration.experiment_manager import ExperimentManager

@pytest.fixture
def temp_manager(tmp_path):
    manager = ExperimentManager("moringa_coagulation.yaml")
    manager.data_file = tmp_path / "test_lab_experiments.csv"
    manager.df = pd.DataFrame(columns=manager.columns)
    return manager

def test_raw_data_validation(temp_manager):
    """Test parameter bound validation."""
    
    # Invalid pH
    with pytest.raises(ValueError, match="out of bounds"):
        temp_manager.add_experiment({"pH": 15, "Status": "Planned"})
        
    # Invalid Status
    with pytest.raises(ValueError, match="Status must be one of"):
        temp_manager.add_experiment({"Status": "Unknown"})

def test_derived_turbidity_calculations(temp_manager):
    """Test that Removal Efficiency is correctly derived only for Completed runs."""
    
    # Completed run with valid data
    exp_id = temp_manager.add_experiment({
        "pH": 7.0,
        "Dosage": 50.0,
        "Initial_Turbidity": 100.0,
        "Final_Turbidity": 10.0,
        "Status": "Completed"
    })
    
    # Check that Removal Efficiency was calculated
    row = temp_manager.df[temp_manager.df['Experiment_ID'] == exp_id].iloc[0]
    assert np.isclose(row['Removal_Efficiency'], 90.0)
    
    # Planned run should not calculate efficiency yet
    exp_id_planned = temp_manager.add_experiment({
        "pH": 7.0,
        "Dosage": 50.0,
        "Initial_Turbidity": 100.0,
        "Final_Turbidity": 10.0,
        "Status": "Planned"
    })
    
    row_planned = temp_manager.df[temp_manager.df['Experiment_ID'] == exp_id_planned].iloc[0]
    assert pd.isna(row_planned['Removal_Efficiency'])

def test_status_exclusions(temp_manager):
    """Test that only Completed runs are returned in the valid dataset."""
    
    temp_manager.add_experiment({"pH": 7, "Dosage": 50, "Initial_Turbidity": 100, "Final_Turbidity": 20, "Status": "Completed"})
    temp_manager.add_experiment({"pH": 6, "Dosage": 60, "Initial_Turbidity": 100, "Final_Turbidity": 10, "Status": "Completed"})
    temp_manager.add_experiment({"pH": 8, "Dosage": 40, "Initial_Turbidity": 100, "Final_Turbidity": 80, "Status": "Failed"}) # Should be excluded
    temp_manager.add_experiment({"pH": 7.5, "Dosage": 55, "Initial_Turbidity": 100, "Final_Turbidity": 50, "Status": "Excluded"}) # Should be excluded
    
    X, y, alpha = temp_manager.get_valid_dataset()
    
    assert X.shape == (2, 2)
    assert y.shape == (2,)
    # The first two should have Removal Efficiencies of 80% and 90%
    assert 80.0 in y
    assert 90.0 in y

def test_integration_full_path(temp_manager):
    """
    Integration Test: 
    User Input -> Model Update -> Acquisition Calculation -> Recommendation
    """
    
    # 1. User inputs initial experiments
    temp_manager.add_experiment({"pH": 7.0, "Dosage": 50.0, "Initial_Turbidity": 100.0, "Final_Turbidity": 80.0, "Status": "Completed"})
    temp_manager.add_experiment({"pH": 6.5, "Dosage": 70.0, "Initial_Turbidity": 100.0, "Final_Turbidity": 10.0, "Status": "Completed"})
    temp_manager.add_experiment({"pH": 8.0, "Dosage": 30.0, "Initial_Turbidity": 100.0, "Final_Turbidity": 95.0, "Status": "Completed"})
    
    # 2. Get Recommendation
    rec = temp_manager.get_recommendation()
    
    # 3. Validate Recommendation Payload
    assert rec["status"] == "success"
    
    # Recommendation must lie inside feasible bounds (pH 4-9, Dosage 20-150)
    assert 4.0 <= rec["recommendation"]["pH"] <= 9.0
    assert 20.0 <= rec["recommendation"]["Dosage"] <= 150.0
    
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
            "pH": 7.0, "Dosage": 50.0, 
            "Initial_Turbidity": 100.0, "Final_Turbidity": 10.0, 
            "Status": "Completed"
        })
