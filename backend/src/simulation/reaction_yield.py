import numpy as np

def simulate_reaction_yield(temperature: float, pressure: float, catalyst: str) -> dict:
    """
    Synthetic reaction yield function.
    True Yield = base + temp_effect + pressure_effect + catalyst_interaction
    Noise = higher at higher temperatures (heteroscedastic).
    """
    # Normalize inputs for easier tuning
    t_norm = (temperature - 20) / 80.0
    p_norm = (pressure - 1.0) / 4.0
    
    # Base yield
    yield_base = 40.0
    
    # Non-linear temperature effect (optimal around 70C)
    t_effect = -100 * (t_norm - 0.6)**2 + 20
    
    # Pressure effect
    p_effect = 10 * p_norm
    
    # Catalyst interaction
    if catalyst == 'A':
        c_effect = 5.0
    elif catalyst == 'B':
        c_effect = 15.0 - 20 * (t_norm - 0.8)**2 # B is better at high temp
    elif catalyst == 'C':
        c_effect = -5.0 + 30 * p_norm # C is better at high pressure
    else:
        raise ValueError(f"Unknown catalyst: {catalyst}")
        
    true_yield = yield_base + t_effect + p_effect + c_effect
    
    # Heteroscedastic noise: higher temp = higher noise
    noise_std = 1.0 + 5.0 * t_norm
    observed_yield = true_yield + np.random.normal(0, noise_std)
    
    return {
        "Temperature": temperature,
        "Pressure": pressure,
        "Catalyst": catalyst,
        "Yield": max(0.0, min(100.0, observed_yield)),
        "True_Yield": true_yield,
        "True_Noise": noise_std
    }
