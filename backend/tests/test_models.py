import numpy as np
import pytest
from src.models.gp import GaussianProcessModel

def quadratic_bowl(X):
    """Simple 2D quadratic bowl centered at (5, 5). Minimized at 0."""
    return (X[:, 0] - 5)**2 + (X[:, 1] - 5)**2

def test_gp_basic_shapes():
    gp = GaussianProcessModel()
    X_train = np.array([[4.0, 5.0], [5.0, 6.0], [6.0, 4.0]])
    y_train = quadratic_bowl(X_train)
    
    gp.fit(X_train, y_train)
    
    X_test = np.array([[5.0, 5.0], [4.5, 4.5]])
    mean, std = gp.predict(X_test, return_std=True)  # type: ignore
    
    assert mean.shape == (2,)
    assert std.shape == (2,)
    assert np.all(std >= 0)

def test_gp_rigorous_accuracy_noiseless_bowl():
    # Use a modified config without noise bounds for strict noiseless check, 
    # or just rely on WhiteKernel collapsing to a very small value.
    # The default milestone2.yaml allows noise down to 1e-5.
    gp = GaussianProcessModel()
    
    # Generate training points on a grid to get a good fit
    x = np.linspace(2, 8, 4)
    X1, X2 = np.meshgrid(x, x)
    X_train = np.c_[X1.ravel(), X2.ravel()]
    y_train = quadratic_bowl(X_train)
    
    gp.fit(X_train, y_train)
    
    # 1. Test Predictive Mean Accuracy on held-out points
    X_held_out = np.array([[3.5, 4.5], [6.5, 7.5], [5.0, 5.0]])
    y_true = quadratic_bowl(X_held_out)
    mean, std = gp.predict(X_held_out, return_std=True)  # type: ignore
    
    # We allow some tolerance since GP with Matern isn't perfectly a polynomial,
    # but it should interpolate very well.
    np.testing.assert_allclose(mean, y_true, atol=2.0, rtol=0.1)  # type: ignore
    
    # 2. Test Predictive Variance (Uncertainty) Behavior
    # Variance should be near zero AT the training points
    _, std_train = gp.predict(X_train[:2], return_std=True)  # type: ignore
    assert np.all(std_train < 1e-1) # White kernel noise floor might prevent exactly 0
    
    # Variance should be higher far from training points
    X_far = np.array([[100.0, 100.0]])
    _, std_far = gp.predict(X_far, return_std=True)  # type: ignore
    assert std_far[0] > float(np.mean(std_train)) + 0.5  # type: ignore


def test_refit_on_identical_data_reuses_tuned_kernel():
    """Identical data must give the identical model, served from the cache."""
    from src.models import gp as gp_module

    rng = np.random.default_rng(3)
    X = rng.uniform(0, 10, size=(20, 2))
    y = quadratic_bowl(X) + rng.normal(0, 0.1, size=20)

    gp_module._KERNEL_CACHE.clear()
    first = GaussianProcessModel()
    first.fit(X, y)
    assert len(gp_module._KERNEL_CACHE) == 1

    second = GaussianProcessModel()
    second.fit(X, y)
    assert len(gp_module._KERNEL_CACHE) == 1
    assert np.allclose(first.gp.kernel_.theta, second.gp.kernel_.theta)

    changed = y.copy()
    changed[0] += 1.0
    GaussianProcessModel().fit(X, changed)
    assert len(gp_module._KERNEL_CACHE) == 2


def test_large_dataset_tuning_reaches_full_data_optimum(monkeypatch):
    """Sample-then-refine tuning must match tuning on all data."""
    from src.models import gp as gp_module

    rng = np.random.default_rng(4)
    X = rng.uniform(0, 10, size=(60, 2))
    y = np.sin(X[:, 0]) * np.cos(X[:, 1]) + rng.normal(0, 0.05, size=60)

    gp_module._KERNEL_CACHE.clear()
    direct = GaussianProcessModel(n_restarts=3)
    direct.fit(X, y)

    gp_module._KERNEL_CACHE.clear()
    monkeypatch.setattr(gp_module, "HYPERPARAM_FIT_MAX_SAMPLES", 30)
    sampled = GaussianProcessModel(n_restarts=3)
    sampled.fit(X, y)

    assert np.isclose(
        sampled.gp.log_marginal_likelihood_value_,
        direct.gp.log_marginal_likelihood_value_,
        atol=0.5,
    )
