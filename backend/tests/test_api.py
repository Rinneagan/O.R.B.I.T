import pytest
from fastapi.testclient import TestClient
from src.api.main import app

client = TestClient(app)

def test_health_check():
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"

def test_list_protocols():
    response = client.get("/api/protocols")
    assert response.status_code == 200
    protocols = response.json()
    assert isinstance(protocols, list)
    assert len(protocols) > 0
    assert "filename" in protocols[0]

def test_get_protocol_detail():
    response = client.get("/api/protocols/moringa_coagulation.yaml")
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "moringa_coagulation"
    assert "parameters" in data
    assert "objective" in data

def test_get_evaluation_data():
    response = client.get("/api/evaluation/moringa_coagulation.yaml")
    assert response.status_code == 200
    data = response.json()
    assert "totalCompleted" in data
    assert "bestObserved" in data
