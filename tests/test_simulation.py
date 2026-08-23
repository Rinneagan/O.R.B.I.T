import numpy as np
import pytest
from src.simulation.objectives import (
    scale_to_native,
    BraninObjective,
    SixHumpCamelObjective,
    CustomSmoothObjective,
    CustomSharpObjective
)

def test_scale_to_native():
    current_bounds = ((4.0, 9.0), (20.0, 150.0))
    native_bounds = ((-5.0, 10.0), (0.0, 15.0))
    
    # Test lower bound
    x_lower = np.array([4.0, 20.0])
    x_lower_nat = scale_to_native(x_lower, current_bounds, native_bounds)
    np.testing.assert_allclose(x_lower_nat, [-5.0, 0.0])
    
    # Test upper bound
    x_upper = np.array([9.0, 150.0])
    x_upper_nat = scale_to_native(x_upper, current_bounds, native_bounds)
    np.testing.assert_allclose(x_upper_nat, [10.0, 15.0])
    
    # Test midpoint
    x_mid = np.array([6.5, 85.0])
    x_mid_nat = scale_to_native(x_mid, current_bounds, native_bounds)
    np.testing.assert_allclose(x_mid_nat, [2.5, 7.5])

def test_scale_to_native_reverse_mapping():
    """Verify that known global optima in native space map correctly."""
    # Reverse of scale_to_native logic
    def native_to_scale(x_nat, current_bounds, native_bounds):
        out = np.zeros_like(x_nat, dtype=float)
        for i in range(len(x_nat)):
            cb, nb = current_bounds[i], native_bounds[i]
            x_norm = (x_nat[i] - nb[0]) / (nb[1] - nb[0])
            out[i] = cb[0] + x_norm * (cb[1] - cb[0])
        return out
        
    current_bounds = ((4.0, 9.0), (20.0, 150.0))
    
    # Branin optima: (-pi, 12.275), (pi, 2.275), (9.42478, 2.475)
    branin_native_bounds = ((-5.0, 10.0), (0.0, 15.0))
    opt1_nat = np.array([-np.pi, 12.275])
    opt1_scaled = native_to_scale(opt1_nat, current_bounds, branin_native_bounds)
    # Check that scale_to_native brings it back
    np.testing.assert_allclose(scale_to_native(opt1_scaled, current_bounds, branin_native_bounds), opt1_nat)
    
    # Camel optima: (0.0898, -0.7126), (-0.0898, 0.7126)
    camel_native_bounds = ((-3.0, 3.0), (-2.0, 2.0))
    camel_opt1_nat = np.array([0.0898, -0.7126])
    camel_opt1_scaled = native_to_scale(camel_opt1_nat, current_bounds, camel_native_bounds)
    np.testing.assert_allclose(scale_to_native(camel_opt1_scaled, current_bounds, camel_native_bounds), camel_opt1_nat)

def test_objective_determinism_and_noise():
    bounds = {'ph': (4.0, 9.0), 'dosage': (20.0, 150.0)}
    x = np.array([7.0, 70.0])
    
    # Deterministic without noise
    obj_no_noise = CustomSmoothObjective(bounds, noise_std=0.0)
    val1 = obj_no_noise(x)
    val2 = obj_no_noise(x)
    assert val1 == val2
    assert val1 == 95.0 # Max of CustomSmooth at (7, 70)
    
    # Deterministic with seed
    obj_seed1 = CustomSmoothObjective(bounds, noise_std=2.0, seed=42)
    obj_seed2 = CustomSmoothObjective(bounds, noise_std=2.0, seed=42)
    assert obj_seed1(x) == obj_seed2(x)
    
    # Non-deterministic with noise and no seed (or different seeds)
    obj_seed3 = CustomSmoothObjective(bounds, noise_std=2.0, seed=43)
    assert obj_seed1(x) != obj_seed3(x)

@pytest.mark.parametrize("obj_class", [
    BraninObjective,
    SixHumpCamelObjective,
    CustomSmoothObjective,
    CustomSharpObjective
])
def test_objective_evaluation(obj_class):
    bounds = {'ph': (4.0, 9.0), 'dosage': (20.0, 150.0)}
    obj = obj_class(bounds, noise_std=0.0)
    
    # Test bounds
    x_lower = np.array([4.0, 20.0])
    x_upper = np.array([9.0, 150.0])
    x_mid = np.array([6.5, 85.0])
    
    assert isinstance(obj(x_lower), float)
    assert isinstance(obj(x_upper), float)
    assert isinstance(obj(x_mid), float)
