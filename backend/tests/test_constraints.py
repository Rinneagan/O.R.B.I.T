import pytest
from src.schema.experiment_spec import ExperimentSpec, ParameterSpec, ObjectiveSpec
from src.orchestration.experiment_manager import ExperimentManager

def test_is_feasible_evaluator(tmp_path):
    param1 = ParameterSpec(name="Temperature", type="continuous", bounds=[300.0, 500.0])
    param2 = ParameterSpec(name="Pressure", type="continuous", bounds=[1.0, 20.0])
    obj = ObjectiveSpec(name="yield_val", direction="maximize")
    
    spec = ExperimentSpec(
        name="constrained_test",
        parameters=[param1, param2],
        objectives=[obj],
        constraints=[
            "Pressure <= 10 if Temperature > 450 else True",
            "Temperature + Pressure <= 510"
        ]
    )
    
    manager = ExperimentManager.__new__(ExperimentManager)
    manager.spec = spec
    
    # Valid condition 1 (Temp 400, Pres 15) -> True
    assert manager._is_feasible({"Temperature": 400.0, "Pressure": 15.0}) is True
    
    # Invalid condition 1 (Temp 480, Pres 15) -> Pres > 10 when Temp > 450 -> False
    assert manager._is_feasible({"Temperature": 480.0, "Pressure": 15.0}) is False
    
    # Valid condition 2 (Temp 480, Pres 8) -> True
    assert manager._is_feasible({"Temperature": 480.0, "Pressure": 8.0}) is True
    
    # Invalid condition 2 (Temp 500, Pres 15) -> Temp + Pres = 515 > 510 -> False
    assert manager._is_feasible({"Temperature": 500.0, "Pressure": 15.0}) is False

def test_constrained_recommendation_filtering():
    manager = ExperimentManager("moringa_coagulation.yaml")
    # Temporarily set constraint: Dosage must be <= 50.0
    manager.spec.constraints = ["Dosage <= 50.0"]
    
    res = manager.get_recommendation()
    assert res["status"] == "success"
    rec = res["recommendation"]
    
    # Dosage must be <= 50.0
    assert rec["Dosage"] <= 50.0
