import pytest
import numpy as np
from fastapi.testclient import TestClient
from src.evaluation.diagnostics import compute_gp_diagnostics
from src.api.main import app

client = TestClient(app)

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

def test_diagnostics_api_endpoint():
    response = client.get("/api/diagnostics/moringa_coagulation.yaml")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] in ["success", "insufficient_data"]
    if data["status"] == "success":
        assert "metrics" in data
        assert "observations" in data
