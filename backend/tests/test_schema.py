import pytest
from src.schema.experiment_spec import load_spec, ParameterSpec, ObjectiveSpec, ExperimentSpec

def test_load_valid_spec(tmp_path):
    yaml_content = """
    experiment:
      name: test_exp
      parameters:
        - name: temp
          type: continuous
          bounds: [0, 100]
        - name: cat
          type: categorical
          categories: [A, B]
      objectives:
        - name: yield
          direction: maximize
      noise_model: heteroscedastic
    """
    p = tmp_path / "test.yaml"
    p.write_text(yaml_content)
    
    spec = load_spec(str(p))
    assert spec.name == "test_exp"
    assert len(spec.parameters) == 2
    assert spec.noise_model == "heteroscedastic"

def test_invalid_bounds(tmp_path):
    yaml_content = """
    experiment:
      name: test_exp
      parameters:
        - name: temp
          type: continuous
          bounds: [100, 0] # Invalid bounds
      objectives:
        - name: yield
          direction: maximize
    """
    p = tmp_path / "test.yaml"
    p.write_text(yaml_content)
    
    with pytest.raises(ValueError, match="bounds must be ordered"):
        load_spec(str(p))

def test_dump_spec_roundtrip(tmp_path):
    from src.schema.experiment_spec import dump_spec
    spec = ExperimentSpec(
        name="roundtrip_test",
        parameters=[
            ParameterSpec(name="temp", type="continuous", bounds=[0.0, 100.0], units="C"),
            ParameterSpec(name="cat", type="categorical", categories=["A", "B"])
        ],
        objectives=[
            ObjectiveSpec(name="yield", direction="maximize")
        ],
        noise_model="heteroscedastic"
    )
    
    p = tmp_path / "test_dump.yaml"
    dump_spec(spec, str(p))
    
    loaded_spec = load_spec(str(p))
    
    assert loaded_spec.name == "roundtrip_test"
    assert len(loaded_spec.parameters) == 2
    assert loaded_spec.parameters[0].name == "temp"
    assert loaded_spec.parameters[0].bounds == [0.0, 100.0]
    assert loaded_spec.parameters[0].units == "C"
    assert loaded_spec.parameters[1].categories == ["A", "B"]
    assert loaded_spec.objectives[0].name == "yield"
    assert loaded_spec.objectives[0].direction == "maximize"
    assert loaded_spec.noise_model == "heteroscedastic"
