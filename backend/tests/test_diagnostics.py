import pytest
import numpy as np
from src.evaluation.diagnostics import compute_gp_diagnostics
from src.desktop import service

def test_compute_gp_diagnostics():
    np.random.seed(42)
    X = np.linspace(0, 10, 10).reshape(-1, 1)
    y = 2.0 * X.ravel() + 1.0 + np.random.normal(0, 0.1, size=10)
    
    res = compute_gp_diagnostics(X, y)
    assert res["status"] == "success"
    assert res["nSamples"] == 10
    
    metrics = res["metrics"]
    assert "mae" in metrics
    assert "rmse" in metrics
    assert "r2Score" in metrics
    assert "picpCoverage" in metrics
    
    assert metrics["mae"] >= 0.0
    assert metrics["rmse"] >= 0.0
    assert metrics["r2Score"] > 0.8
    assert metrics["picpCoverage"] >= 50.0

def test_compute_gp_diagnostics_requires_true_loo_predictions():
    X = np.array([[0.0], [1.0]])
    y = np.array([0.0, 1.0])

    res = compute_gp_diagnostics(X, y)

    assert res["status"] == "insufficient_data"
    assert "At least 3" in res["message"]

def test_diagnostics_service(test_study):
    data = service.get_diagnostics(test_study)
    assert data["status"] in ["success", "insufficient_data"]
    if data["status"] == "success":
        assert "metrics" in data
        assert "observations" in data


def test_closed_form_loo_matches_refitting_with_fixed_kernel():
    """The fast LOO must equal refitting n times with the same hyperparameters."""
    from sklearn.gaussian_process import GaussianProcessRegressor

    from src.evaluation.diagnostics import _closed_form_loo
    from src.models.gp import GaussianProcessModel

    rng = np.random.default_rng(0)
    X = rng.uniform(0, 10, size=(15, 2))
    y = np.sin(X[:, 0]) + 0.3 * X[:, 1] + rng.normal(0, 0.1, size=15)

    fast_mean, fast_std = _closed_form_loo(X, y, alpha=None)

    full = GaussianProcessModel(alpha=None)
    full.fit(X, y)
    X_scaled = full.scaler_X.transform(X)
    y_mean, y_std = y.mean(), y.std()
    for i in range(len(y)):
        mask = np.arange(len(y)) != i
        reg = GaussianProcessRegressor(kernel=full.gp.kernel_, optimizer=None, alpha=1e-10)
        reg.fit(X_scaled[mask], (y[mask] - y_mean) / y_std)
        mean, std = reg.predict(X_scaled[i:i + 1], return_std=True)
        assert np.isclose(fast_mean[i], mean[0] * y_std + y_mean, atol=1e-6)
        assert np.isclose(fast_std[i], std[0] * y_std, atol=1e-6)
