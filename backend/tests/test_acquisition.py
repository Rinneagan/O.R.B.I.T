import numpy as np
import pytest
from src.acquisition.ei import ExpectedImprovement
from src.acquisition.ucb import UpperConfidenceBound
from src.optimization.acq_optimizer import optimize_acquisition

class DummyGP:
    def __init__(self, means, stds):
        self.means = means
        self.stds = stds
        
    def predict(self, X, return_std=True):
        return self.means, self.stds

def test_ei_math_zero_variance():
    # Test EI when variance is 0
    ei_func = ExpectedImprovement(xi=0.0)
    
    # Mean <= y_best, std = 0  -> EI should be exactly 0
    gp1 = DummyGP(np.array([10.0]), np.array([0.0]))
    ei1 = ei_func(np.array([[0, 0]]), gp1, y_best=10.0)
    assert ei1[0] == 0.0
    
    # Mean > y_best, std = 0 -> EI should be (mean - y_best)
    gp2 = DummyGP(np.array([12.0]), np.array([0.0]))
    ei2 = ei_func(np.array([[0, 0]]), gp2, y_best=10.0)
    assert ei2[0] == 2.0

def test_ei_math_positive_variance():
    # Mean = y_best, std > 0 -> EI should be positive (due to exploration)
    ei_func = ExpectedImprovement(xi=0.0)
    gp = DummyGP(np.array([10.0]), np.array([1.0]))
    ei = ei_func(np.array([[0, 0]]), gp, y_best=10.0)
    assert ei[0] > 0.0

def test_acq_optimizer_bounds():
    ei_func = ExpectedImprovement(xi=0.0)
    
    # A dummy GP that just returns higher means at the top right of the space
    class LinearGP:
        def predict(self, X, return_std=True):
            # Mean increases as x1 and x2 increase
            mean = X[:, 0] + X[:, 1]
            std = np.ones(X.shape[0])
            return mean, std
            
    gp = LinearGP()
    bounds = ((4.0, 9.0), (20.0, 150.0))
    y_best = 0.0
    
    # Maximize acquisition
    best_x = optimize_acquisition(ei_func, gp, y_best, bounds, resolution=50)
    
    # It should pick the absolute upper bound (9.0, 150.0)
    assert best_x.shape == (2,)
    np.testing.assert_allclose(best_x, [9.0, 150.0])
    
    # Check that the chosen point strictly respects bounds
    assert 4.0 <= best_x[0] <= 9.0
    assert 20.0 <= best_x[1] <= 150.0

def test_ucb_math():
    ucb = UpperConfidenceBound(kappa=2.0)
    gp = DummyGP(np.array([10.0, 5.0]), np.array([1.5, 0.5]))
    val = ucb(np.array([[0, 0], [1, 1]]), gp)
    assert np.isclose(val[0], 13.0)
    assert np.isclose(val[1], 6.0)

