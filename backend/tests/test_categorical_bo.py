from src.orchestration.experiment_manager import ExperimentManager
from src.desktop import service

def test_categorical_bo_flow(test_study):
    created = service.create_protocol(
        name="categorical_response",
        parameters=[
            {"name": "Temperature", "type": "continuous", "bounds": [30.0, 80.0]},
            {"name": "Pressure", "type": "continuous", "bounds": [2.0, 4.0]},
            {"name": "Material", "type": "categorical", "categories": ["A", "B", "C"]},
        ],
        objective={"name": "response", "direction": "maximize"},
    )
    manager = ExperimentManager(created["filename"])

    # Seed observations across the continuous and categorical factors.
    for t in [30, 80]:
        for p in [2.0, 4.0]:
            for material, material_effect in (("A", 0.0), ("B", 2.0), ("C", 1.0)):
                response = -(t - 55.0) ** 2 - 10.0 * (p - 3.0) ** 2 + material_effect
                manager.add_experiment({
                    "Temperature": t,
                    "Pressure": p,
                    "Material": material,
                    "response": response,
                    "Status": "Completed",
                })
                
    # 2. Get recommendation
    rec = manager.get_recommendation()
    
    # Assert successful recommendation
    assert rec['status'] == 'success'
    
    # Assert the returned point contains the right parameters
    assert 'Temperature' in rec['recommendation']
    assert 'Pressure' in rec['recommendation']
    assert 'Material' in rec['recommendation']
    
    # Assert the categorical setting is valid.
    assert rec['recommendation']['Material'] in ['A', 'B', 'C']
    
    # Check predictions
    assert 'mean' in rec['prediction']
    assert 'pi_lower' in rec['prediction']
    assert 'pi_upper' in rec['prediction']
