import numpy as np
import pytest
from src.evaluation.metrics import simple_regret, cumulative_regret

def test_simple_regret():
    y_history = np.array([10.0, 15.0, 12.0, 20.0, 18.0])
    y_true_opt = 25.0
    
    # Best so far array should be: [10.0, 15.0, 15.0, 20.0, 20.0]
    # Simple regret should be: [15.0, 10.0, 10.0, 5.0, 5.0]
    expected = np.array([15.0, 10.0, 10.0, 5.0, 5.0])
    sr = simple_regret(y_history, y_true_opt)
    
    np.testing.assert_allclose(sr, expected)
    
def test_cumulative_regret():
    y_history = np.array([10.0, 15.0, 12.0, 20.0, 18.0])
    y_true_opt = 25.0
    
    # Instant regret: [15.0, 10.0, 13.0, 5.0, 7.0]
    # Cumulative: [15.0, 25.0, 38.0, 43.0, 50.0]
    expected = np.array([15.0, 25.0, 38.0, 43.0, 50.0])
    cr = cumulative_regret(y_history, y_true_opt)
    
    np.testing.assert_allclose(cr, expected)
