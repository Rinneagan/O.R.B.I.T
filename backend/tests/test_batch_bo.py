from src.desktop import service

def test_batch_recommendations_kriging_believer(seeded_test_manager):
    manager = seeded_test_manager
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

def test_batch_service(test_study, seeded_test_manager):
    data = service.get_recommendation(test_study, batch_size=3)
    assert data["status"] == "success"
    assert data["batchSize"] == 3
    assert len(data["batch"]) == 3


def test_batch_with_per_trial_noise_grows_noise_vector(seeded_test_manager):
    """Batch steps add believed points, so per-trial noise must grow with them."""
    manager = seeded_test_manager
    manager.spec.noise_model = "heteroscedastic"

    res = manager.get_recommendation(batch_size=3)

    assert res["status"] == "success"
    assert len(res["batch"]) == 3
