import pytest
import numpy as np
from src.optimization.pareto import find_pareto_frontier
from src.desktop import service

def test_find_pareto_frontier():
    # 2 objectives (obj1: maximize, obj2: minimize)
    # Point 0: [90, 10] -> Excellent
    # Point 1: [80, 20] -> Dominated by Point 0
    # Point 2: [95, 30] -> High yield, higher cost (Non-dominated Pareto point)
    Y = np.array([
        [90.0, 10.0],
        [80.0, 20.0],
        [95.0, 30.0]
    ])
    directions = ["maximize", "minimize"]
    
    is_pareto, pareto_indices = find_pareto_frontier(Y, directions)
    
    assert is_pareto[0] is True or is_pareto[0] == True
    assert is_pareto[1] is False or is_pareto[1] == False
    assert is_pareto[2] is True or is_pareto[2] == True
    assert set(pareto_indices) == {0, 2}

def test_pareto_service(test_study):
    data = service.get_pareto_frontier(test_study)
    assert data["status"] in ["success", "insufficient_data"]
    if data["status"] == "success":
        assert "paretoCount" in data
        assert "paretoPoints" in data
