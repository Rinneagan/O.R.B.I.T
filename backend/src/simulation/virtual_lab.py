"""Virtual Lab simulators and in-silico Bayesian Optimization campaign runner."""

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional
import math

import numpy as np
from asteval import Interpreter


@dataclass
class LabSimulator:
    """Definition of a physical or chemical Virtual Lab simulator."""

    id: str
    name: str
    domain: str
    description: str
    cost_per_trial: float
    hours_per_trial: float
    protocol_name: str
    parameters: List[Dict[str, Any]]
    objective: Dict[str, Any]
    evaluator: Callable[[Dict[str, Any], float, np.random.Generator], Dict[str, float]]
    constraints: List[str] = field(default_factory=list)


def _eval_battery_electrolyte(params: Dict[str, Any], noise_scale: float, rng: np.random.Generator) -> Dict[str, float]:
    molarity = float(params["Salt_Molarity"])
    ec_ratio = float(params["EC_Ratio"])
    temp = float(params["Temperature"])

    # Peak ionic conductivity (mS/cm) around 1.15 M, EC ratio 0.45, increasing with temperature
    cond_base = 12.5 * math.exp(-((molarity - 1.15) ** 2) / 0.35) * math.exp(-((ec_ratio - 0.45) ** 2) / 0.12)
    arrhenius = math.exp(0.022 * (temp - 25.0))
    true_val = float(cond_base * arrhenius)
    noise_std = 0.35 * noise_scale
    obs = float(max(0.1, true_val + rng.normal(0.0, noise_std)))
    return {"value": obs, "true_value": true_val, "noise_std": noise_std}


def _eval_polymer_curing(params: Dict[str, Any], noise_scale: float, rng: np.random.Generator) -> Dict[str, float]:
    temp = float(params["Cure_Temperature"])
    time_min = float(params["Cure_Time"])
    pressure = float(params["Pressure"])

    # Crosslinking increases tensile strength (MPa) until thermal degradation sets in above ~165 C & long times
    t_norm = (temp - 155.0) / 25.0
    time_norm = (time_min - 65.0) / 35.0
    p_norm = (pressure - 6.0) / 4.0
    true_val = float(
        max(10.0, 88.0 - 18.0 * t_norm**2 - 12.0 * time_norm**2 + 6.0 * p_norm - 5.0 * t_norm * time_norm)
    )
    noise_std = 2.0 * noise_scale
    obs = float(max(5.0, true_val + rng.normal(0.0, noise_std)))
    return {"value": obs, "true_value": true_val, "noise_std": noise_std}


def _eval_crystallization(params: Dict[str, Any], noise_scale: float, rng: np.random.Generator) -> Dict[str, float]:
    supersat = float(params["Supersaturation"])
    cool_rate = float(params["Cooling_Rate"])
    agitation = float(params["Agitation"])

    # High supersaturation & rapid cooling trap impurities; controlled cooling + moderate agitation maximize purity (%)
    s_pen = -14.0 * (supersat - 1.45) ** 2
    c_pen = -8.5 * (cool_rate - 0.55) ** 2
    a_pen = -0.00012 * (agitation - 280.0) ** 2
    true_val = float(np.clip(98.2 + s_pen + c_pen + a_pen, 40.0, 99.9))
    noise_std = 0.8 * noise_scale
    obs = float(np.clip(true_val + rng.normal(0.0, noise_std), 0.0, 100.0))
    return {"value": obs, "true_value": true_val, "noise_std": noise_std}


def _eval_heat_exchanger(params: Dict[str, Any], noise_scale: float, rng: np.random.Generator) -> Dict[str, float]:
    spacing = float(params["Fin_Spacing"])
    velocity = float(params["Air_Velocity"])
    height = float(params["Fin_Height"])

    # Minimize thermal resistance (C/W): too narrow spacing chokes airflow; higher velocity & fin height help
    choke = 0.45 * math.exp(-(spacing - 2.0) / 1.8)
    conv = 1.6 / (velocity**0.55 * (height / 25.0) ** 0.35)
    spacing_area_penalty = 0.03 * (spacing - 4.5) ** 2
    true_val = float(0.25 + choke + conv + spacing_area_penalty)
    noise_std = 0.04 * noise_scale
    obs = float(max(0.05, true_val + rng.normal(0.0, noise_std)))
    return {"value": obs, "true_value": true_val, "noise_std": noise_std}


LAB_SIMULATORS: Dict[str, LabSimulator] = {
    "battery_electrolyte": LabSimulator(
        id="battery_electrolyte",
        name="Battery Electrolyte Conductivity (Electrochemistry)",
        domain="Electrochemistry",
        description="Simulates Li-ion electrolyte ionic conductivity (mS/cm) across salt molarity, EC solvent ratio, and temperature.",
        cost_per_trial=650.0,
        hours_per_trial=12.0,
        protocol_name="vlab_battery_electrolyte",
        parameters=[
            {"name": "Salt_Molarity", "type": "continuous", "bounds": [0.5, 2.0], "units": "M"},
            {"name": "EC_Ratio", "type": "continuous", "bounds": [0.2, 0.8], "units": ""},
            {"name": "Temperature", "type": "continuous", "bounds": [10.0, 60.0], "units": "C"},
        ],
        objective={"name": "Conductivity", "direction": "maximize"},
        evaluator=_eval_battery_electrolyte,
    ),
    "polymer_curing": LabSimulator(
        id="polymer_curing",
        name="Composite Polymer Thermal Curing (Materials)",
        domain="Materials",
        description="Simulates cured composite tensile strength (MPa) balancing crosslinking kinetics against thermal degradation.",
        cost_per_trial=450.0,
        hours_per_trial=8.0,
        protocol_name="vlab_polymer_curing",
        parameters=[
            {"name": "Cure_Temperature", "type": "continuous", "bounds": [110.0, 190.0], "units": "C"},
            {"name": "Cure_Time", "type": "continuous", "bounds": [15.0, 120.0], "units": "min"},
            {"name": "Pressure", "type": "continuous", "bounds": [2.0, 10.0], "units": "bar"},
        ],
        objective={"name": "Tensile_Strength", "direction": "maximize"},
        evaluator=_eval_polymer_curing,
    ),
    "crystallization_purity": LabSimulator(
        id="crystallization_purity",
        name="Batch Crystallization Purity (Pharma/Chem)",
        domain="Chemistry",
        description="Simulates crystal purity (%) as a function of supersaturation ratio, cooling rate, and agitation speed.",
        cost_per_trial=800.0,
        hours_per_trial=10.0,
        protocol_name="vlab_crystallization",
        parameters=[
            {"name": "Supersaturation", "type": "continuous", "bounds": [1.1, 2.5], "units": ""},
            {"name": "Cooling_Rate", "type": "continuous", "bounds": [0.2, 2.0], "units": "C/min"},
            {"name": "Agitation", "type": "continuous", "bounds": [100.0, 500.0], "units": "rpm"},
        ],
        objective={"name": "Purity", "direction": "maximize"},
        evaluator=_eval_crystallization,
    ),
    "thermal_heat_exchanger": LabSimulator(
        id="thermal_heat_exchanger",
        name="Heat Sink Thermal Resistance (Physics)",
        domain="Physics",
        description="Simulates finned heat sink thermal resistance (C/W) to minimize temperature rise under forced convection.",
        cost_per_trial=180.0,
        hours_per_trial=2.5,
        protocol_name="vlab_heat_sink",
        parameters=[
            {"name": "Fin_Spacing", "type": "continuous", "bounds": [2.0, 12.0], "units": "mm"},
            {"name": "Air_Velocity", "type": "continuous", "bounds": [1.0, 10.0], "units": "m/s"},
            {"name": "Fin_Height", "type": "continuous", "bounds": [10.0, 50.0], "units": "mm"},
        ],
        objective={"name": "Thermal_Resistance", "direction": "minimize"},
        evaluator=_eval_heat_exchanger,
    ),
}


def evaluate_custom_expression(
    expression: str,
    params: Dict[str, Any],
    noise_std: float = 0.5,
    rng: Optional[np.random.Generator] = None,
) -> Dict[str, float]:
    """Safely evaluate a user-defined mathematical simulator expression via asteval."""
    rng = rng or np.random.default_rng()
    aeval = Interpreter()
    for k, v in params.items():
        aeval.symtable[k] = v
    true_val = float(aeval(expression))
    if aeval.error:
        err_msg = "; ".join(str(e.get_error()) for e in aeval.error)
        raise ValueError(f"Simulator expression error: {err_msg}")
    obs = float(true_val + rng.normal(0.0, max(0.0, noise_std)))
    return {"value": obs, "true_value": true_val, "noise_std": float(noise_std)}


def sample_random_params(parameters: List[Dict[str, Any]], rng: np.random.Generator) -> Dict[str, Any]:
    """Sample a random valid parameter vector within protocol bounds/categories."""
    out: Dict[str, Any] = {}
    for p in parameters:
        if p["type"] == "categorical":
            cats = p["categories"]
            out[p["name"]] = cats[int(rng.integers(0, len(cats)))]
        elif p["type"] == "integer":
            lo, hi = int(p["bounds"][0]), int(p["bounds"][1])
            out[p["name"]] = int(rng.integers(lo, hi + 1))
        else:
            lo, hi = float(p["bounds"][0]), float(p["bounds"][1])
            out[p["name"]] = float(rng.uniform(lo, hi))
    return out


def generate_ofat_sequence(parameters: List[Dict[str, Any]], total_trials: int) -> List[Dict[str, Any]]:
    """
    Generate a One-Factor-at-a-Time (OFAT) sequence starting from the midpoint
    of each parameter, sweeping one factor at a time across its range.
    """
    baseline: Dict[str, Any] = {}
    for p in parameters:
        if p["type"] == "categorical":
            baseline[p["name"]] = p["categories"][0]
        elif p["type"] == "integer":
            baseline[p["name"]] = int(round((p["bounds"][0] + p["bounds"][1]) / 2.0))
        else:
            baseline[p["name"]] = float((p["bounds"][0] + p["bounds"][1]) / 2.0)

    sequence: List[Dict[str, Any]] = []
    n_params = max(1, len(parameters))
    per_param = max(2, int(np.ceil(total_trials / n_params)))

    for p in parameters:
        if p["type"] == "categorical":
            levels = p["categories"]
        elif p["type"] == "integer":
            levels = np.linspace(p["bounds"][0], p["bounds"][1], per_param).round().astype(int).tolist()
        else:
            levels = np.linspace(p["bounds"][0], p["bounds"][1], per_param).tolist()

        for val in levels:
            if len(sequence) >= total_trials:
                return sequence
            trial = dict(baseline)
            trial[p["name"]] = val
            sequence.append(trial)

    while len(sequence) < total_trials:
        sequence.append(dict(baseline))
    return sequence[:total_trials]
