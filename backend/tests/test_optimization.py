import numpy as np
import pytest
import yaml
from pathlib import Path
from src.optimization.bo_loop import BayesianOptimizer

def quadratic_bowl(X):
    # Minimum at (5, 5). Inverse for maximization: peak at 100
    val = (X[0] - 5)**2 + (X[1] - 5)**2
    return 100.0 - val

def test_bo_loop_convergence_noiseless():
    # Load config and override iterations to keep test fast
    with open("configs/milestone4.yaml", "r") as f:
        config = yaml.safe_load(f)
        
    config["bo_loop"]["n_initial_samples"] = 3
    config["bo_loop"]["n_bo_iterations"] = 3
    
    # We want a separate history file for tests so we don't pollute real runs
    test_hist_file = Path("results/data/test_bo_history.csv")
    config["bo_loop"]["history_file"] = str(test_hist_file)
    
    bounds = ((2.0, 8.0), (2.0, 8.0))
    
    optimizer = BayesianOptimizer(objective_func=quadratic_bowl, bounds=bounds, config=config)
    
    X_hist, y_hist = optimizer.run()
    
    # Total samples should be exactly initial + iterations
    assert len(X_hist) == 6
    assert len(y_hist) == 6
    
    # The history file should have been created
    assert test_hist_file.exists()
    
    # Clean up test output
    test_hist_file.unlink()

def test_early_stopping():
    # Mock objective that always returns the same plateau value
    def flat_objective(X):
        return 10.0

    with open("configs/milestone5.yaml", "r") as f:
        config = yaml.safe_load(f)
        
    # Budget of 20, but patience is 3
    config["bo_loop"]["n_initial_samples"] = 3
    config["bo_loop"]["n_bo_iterations"] = 10
    config["bo_loop"]["early_stopping"]["enabled"] = True
    config["bo_loop"]["early_stopping"]["patience"] = 3
    config["bo_loop"]["early_stopping"]["tolerance"] = 0.1
    
    test_hist_file = Path("results/data/test_bo_early_stop.csv")
    config["bo_loop"]["history_file"] = str(test_hist_file)
    
    bounds = ((2.0, 8.0), (2.0, 8.0))
    
    optimizer = BayesianOptimizer(objective_func=flat_objective, bounds=bounds, config=config)
    X_hist, y_hist = optimizer.run()
    
    # It should generate 3 initials, then run exactly 3 iterations and stop (because 10.0 never improves)
    # Total samples = 6
    assert len(X_hist) == 6
    assert len(y_hist) == 6
    
    if test_hist_file.exists():
        test_hist_file.unlink()
