import pytest
from fastapi.testclient import TestClient
from src.orchestration.experiment_manager import ExperimentManager
from src.api.main import app

client = TestClient(app)

def test_batch_recommendations_kriging_believer():
    manager = ExperimentManager("moringa_coagulation.yaml")
    res = manager.get_recommendation(batch_size=4)
    
    assert res["status"] == "success"
    assert res["batchSize"] == 4
    assert len(res["batch"]) == 4
    
    # Check that candidate index starts from 1 to 4
    indices = [b["candidateIndex"] for b in res["batch"]]
    assert indices == [1, 2, 3, 4]
    
    # Check predictions exist for all candidates
    for cand in res["batch"]:
        assert "recommendation" in cand
        assert "prediction" in cand
        assert "acquisition" in cand
        assert "rationale" in cand

def test_batch_api_endpoint():
    response = client.post("/api/recommendations", json={
        "config_name": "moringa_coagulation.yaml",
        "batch_size": 3
    })
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert data["batchSize"] == 3
    assert len(data["batch"]) == 3
