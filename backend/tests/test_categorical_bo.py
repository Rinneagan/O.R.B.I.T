import pytest
import numpy as np
import pandas as pd
from src.orchestration.experiment_manager import ExperimentManager
from src.simulation.reaction_yield import simulate_reaction_yield
import os

def test_categorical_bo_flow(tmp_path):
    # This assumes reaction_yield.yaml is present in configs/
    # Setup isolated environment
    manager = ExperimentManager("reaction_yield.yaml")
    manager.data_file = tmp_path / "test_data.csv"
    manager.df = pd.DataFrame(columns=manager.columns)
    
    # 1. Add some initial points
    for t in [30, 80]:
        for p in [2.0, 4.0]:
            for c in ['A', 'B']:
                res = simulate_reaction_yield(t, p, c)
                res['Status'] = 'Completed'
                manager.add_experiment(res)
                
    # 2. Get recommendation
    rec = manager.get_recommendation()
    
    # Assert successful recommendation
    assert rec['status'] == 'success'
    
    # Assert the returned point contains the right parameters
    assert 'Temperature' in rec['recommendation']
    assert 'Pressure' in rec['recommendation']
    assert 'Catalyst' in rec['recommendation']
    
    # Assert Catalyst is one of the valid categories
    assert rec['recommendation']['Catalyst'] in ['A', 'B', 'C']
    
    # Check predictions
    assert 'mean' in rec['prediction']
    assert 'pi_lower' in rec['prediction']
    assert 'pi_upper' in rec['prediction']
