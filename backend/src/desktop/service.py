"""In-process service layer connecting the PySide6 desktop UI to the O.R.B.I.T. engine."""

import os
import hashlib
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from src.models.gp import GaussianProcessModel
from src.orchestration.experiment_manager import ExperimentManager
from src.schema.experiment_spec import (
    DerivedFromSpec,
    ExperimentSpec,
    ObjectiveSpec,
    ParameterSpec,
    dump_spec,
)


def get_backend_root() -> Path:
    """Resolve the writable base directory containing `configs/` and `results/`."""
    if getattr(sys, "frozen", False):
        # When packaged with PyInstaller, store user-editable configs/results beside the executable
        exe_dir = Path(sys.executable).resolve().parent
        return exe_dir

    cwd = Path.cwd()
    if (cwd / "configs").exists():
        return cwd
    if (cwd / "backend" / "configs").exists():
        return cwd / "backend"
    return Path(__file__).resolve().parents[2]


def ensure_working_dir() -> Path:
    """Ensure CWD is set to the backend root so ExperimentManager resolves relative paths."""
    root = get_backend_root()
    if Path.cwd() != root:
        os.chdir(root)
    return root


def get_manager(config_name: str) -> ExperimentManager:
    """Instantiate an ExperimentManager for the given protocol YAML filename."""
    root = ensure_working_dir()
    config_file = root / "configs" / config_name
    if not config_file.exists():
        raise FileNotFoundError(f"Protocol config '{config_name}' not found in {root / 'configs'}.")
    return ExperimentManager(config_name)


def list_protocols() -> List[Dict[str, str]]:
    """Return available non-milestone protocol YAML specifications."""
    root = ensure_working_dir()
    configs_dir = root / "configs"
    if not configs_dir.exists():
        return []

    protocols: List[Dict[str, str]] = []
    for f in sorted(configs_dir.glob("*.yaml")):
        if "milestone" in f.name:
            continue
        protocols.append(
            {
                "filename": f.name,
                "id": f.stem,
                "name": f.stem.replace("_", " ").title(),
            }
        )
    return protocols


def get_protocol_detail(config_name: str) -> Dict[str, Any]:
    """Return full protocol metadata, parameters, objective, and observation log."""
    manager = get_manager(config_name)
    spec = manager.spec

    params_data = [
        {
            "name": p.name,
            "displayName": p.name.replace("_", " ").title(),
            "type": p.type,
            "bounds": p.bounds,
            "categories": p.categories,
            "units": p.units,
        }
        for p in spec.parameters
    ]

    objectives_data = [
        {
            "name": obj.name,
            "displayName": obj.name.replace("_", " ").title(),
            "direction": obj.direction,
            "derivedFrom": {
                "expression": obj.derived_from.expression,
                "inputs": obj.derived_from.inputs,
            }
            if obj.derived_from
            else None,
        }
        for obj in spec.objectives
    ]

    df_clean = manager.df.astype(object).where(pd.notnull(manager.df), None)
    log_rows = df_clean.to_dict(orient="records")

    return {
        "name": spec.name,
        "displayName": spec.name.replace("_", " ").title(),
        "noiseModel": spec.noise_model,
        "costPerTrial": getattr(spec, "cost_per_trial", 100.0),
        "hoursPerTrial": getattr(spec, "hours_per_trial", 2.0),
        "budgetLimit": getattr(spec, "budget_limit", None),
        "simulatorId": getattr(spec, "simulator_id", None),
        "parameters": params_data,
        "objective": objectives_data[0],
        "objectives": objectives_data,
        "constraints": getattr(spec, "constraints", []),
        "columns": manager.columns,
        "columnDisplayNames": [c.replace("_", " ") for c in manager.columns],
        "log": log_rows,
    }


def create_protocol(
    name: str,
    parameters: List[Dict[str, Any]],
    objective: Optional[Dict[str, Any]] = None,
    objectives: Optional[List[Dict[str, Any]]] = None,
    constraints: Optional[List[str]] = None,
    noise_model: str = "gaussian",
    cost_per_trial: float = 100.0,
    hours_per_trial: float = 2.0,
    budget_limit: Optional[float] = None,
    simulator_id: Optional[str] = None,
) -> Dict[str, str]:
    """Validate and persist a new protocol YAML specification."""
    root = ensure_working_dir()
    parsed_params: List[ParameterSpec] = []
    for p in parameters:
        p_kwargs: Dict[str, Any] = {"name": p["name"].strip(), "type": p["type"].strip()}
        if p["type"] in ["continuous", "integer"]:
            p_kwargs["bounds"] = p["bounds"]
        elif p["type"] == "categorical":
            p_kwargs["categories"] = p["categories"]
        if p.get("units"):
            p_kwargs["units"] = str(p["units"]).strip()
        parsed_params.append(ParameterSpec(**p_kwargs))

    raw_objs = objectives if objectives else ([objective] if objective else [])
    if not raw_objs:
        raise ValueError("At least one objective is required.")

    parsed_objs: List[ObjectiveSpec] = []
    for obj_item in raw_objs:
        derived = None
        if obj_item.get("derived_from"):
            df_spec = obj_item["derived_from"]
            derived = DerivedFromSpec(
                expression=df_spec["expression"].strip(),
                inputs=df_spec["inputs"],
            )
        parsed_objs.append(
            ObjectiveSpec(
                name=obj_item["name"].strip(),
                direction=obj_item["direction"].strip(),
                derived_from=derived,
            )
        )

    new_spec = ExperimentSpec(
        name=name.strip().replace(" ", "_").lower(),
        parameters=parsed_params,
        objectives=parsed_objs,
        constraints=constraints or [],
        noise_model=noise_model.strip(),
        cost_per_trial=float(cost_per_trial),
        hours_per_trial=float(hours_per_trial),
        budget_limit=float(budget_limit) if budget_limit is not None else None,
        simulator_id=simulator_id,
    )
    new_spec.validate()

    configs_dir = root / "configs"
    configs_dir.mkdir(parents=True, exist_ok=True)
    save_path = configs_dir / f"{new_spec.name}.yaml"
    if save_path.exists():
        raise FileExistsError(
            f"A study named '{new_spec.name}' already exists. Choose a different study name."
        )
    dump_spec(new_spec, str(save_path))

    return {
        "status": "success",
        "filename": f"{new_spec.name}.yaml",
        "name": new_spec.name,
    }


def delete_protocol(config_name: str) -> None:
    """Delete a protocol YAML file and its associated CSV log if present."""
    root = ensure_working_dir()
    yaml_path = root / "configs" / config_name
    csv_path = root / "results" / "data" / config_name.replace(".yaml", ".csv")
    backup_path = csv_path.with_suffix(csv_path.suffix + ".bak")

    deleted = False
    if yaml_path.exists():
        yaml_path.unlink()
        deleted = True
    if csv_path.exists():
        csv_path.unlink()
    if backup_path.exists():
        backup_path.unlink()
    if not deleted:
        raise FileNotFoundError(f"Protocol '{config_name}' not found.")


def log_experiment(config_name: str, raw_data: Dict[str, Any]) -> Dict[str, str]:
    """Validate and append a new experimental observation."""
    manager = get_manager(config_name)
    exp_id = manager.add_experiment(raw_data)
    return {
        "status": "success",
        "experimentId": exp_id,
        "message": f"Observation logged: {exp_id}",
    }


def update_experiment_log(config_name: str, rows: List[Dict[str, Any]]) -> None:
    """Validate and atomically replace the protocol CSV log with edited table rows."""
    manager = get_manager(config_name)
    manager.replace_experiments(rows)


def restore_previous_ledger(config_name: str) -> int:
    """Restore the validated previous observation ledger from its adjacent .bak file."""
    return get_manager(config_name).restore_backup()


def get_recommendation(config_name: str, batch_size: int = 1) -> Dict[str, Any]:
    """Run Bayesian optimization (and Kriging Believer for batch_size > 1)."""
    manager = get_manager(config_name)
    return manager.get_recommendation(batch_size=batch_size)


def get_surrogate_model(
    config_name: str,
    x_param: Optional[str] = None,
    y_param: Optional[str] = None,
    fixed_values: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Fit Gaussian Process surrogate and return 2D surface + 1D slice arrays."""
    manager = get_manager(config_name)
    spec = manager.spec
    obj_spec = spec.objectives[0]

    X, y, alpha = manager.get_valid_dataset()
    if len(X) < 2:
        return {
            "status": "insufficient_data",
            "message": "At least 2 completed experiments are required.",
        }

    gp = GaussianProcessModel(alpha=alpha)
    gp.fit(X, y)

    cont_params = [p for p in spec.parameters if p.type in ["continuous", "integer"]]
    if len(cont_params) < 2:
        return {
            "status": "unsupported",
            "message": "Surrogate model visualization requires at least 2 continuous parameters.",
        }

    param_map = {p.name: p for p in cont_params}
    p1 = param_map.get(x_param, cont_params[0]) if x_param else cont_params[0]
    p2 = param_map.get(y_param, cont_params[1]) if y_param else cont_params[1]
    if p1.name == p2.name:
        p2 = next((p for p in cont_params if p.name != p1.name), cont_params[1])

    fixed = fixed_values or {}

    def _default_val(param):
        if param.name in fixed:
            return fixed[param.name]
        if param.type in ["continuous", "integer"]:
            return (param.bounds[0] + param.bounds[1]) / 2.0
        return param.categories[0]

    grid_size = 40
    p1_vals = np.linspace(p1.bounds[0], p1.bounds[1], grid_size).tolist()
    p2_vals = np.linspace(p2.bounds[0], p2.bounds[1], grid_size).tolist()
    P1, P2 = np.meshgrid(p1_vals, p2_vals)

    full_grid_df = pd.DataFrame()
    full_grid_df[p1.name] = P1.ravel()
    full_grid_df[p2.name] = P2.ravel()
    for p in spec.parameters:
        if p.name not in [p1.name, p2.name]:
            full_grid_df[p.name] = _default_val(p)

    X_grid_encoded = manager._encode_X(full_grid_df)
    mean, std = gp.predict(X_grid_encoded, return_std=True)
    if obj_spec.direction == "minimize":
        mean = -mean

    Z_mean = mean.reshape(P1.shape).tolist()
    Z_std = std.reshape(P1.shape).tolist()

    req_cols = [p1.name, p2.name, obj_spec.name]
    df_valid = manager.df[manager.df["Status"] == "Completed"].dropna(subset=req_cols)
    observations = [
        {
            p1.name: float(row[p1.name]),
            p2.name: float(row[p2.name]),
            obj_spec.name: float(row[obj_spec.name]),
        }
        for _, row in df_valid.iterrows()
    ]

    slices_1d = []
    for p in cont_params:
        p_vals_1d = np.linspace(p.bounds[0], p.bounds[1], 50)
        full_grid_1d = pd.DataFrame()
        full_grid_1d[p.name] = p_vals_1d
        for other_p in spec.parameters:
            if other_p.name != p.name:
                full_grid_1d[other_p.name] = _default_val(other_p)

        X_1d_encoded = manager._encode_X(full_grid_1d)
        mean_1d, std_1d = gp.predict(X_1d_encoded, return_std=True)
        if obj_spec.direction == "minimize":
            mean_1d = -mean_1d

        df_p_valid = manager.df[manager.df["Status"] == "Completed"].dropna(subset=[p.name, obj_spec.name])
        obs_1d = [{"x": float(r[p.name]), "y": float(r[obj_spec.name])} for _, r in df_p_valid.iterrows()]

        slices_1d.append(
            {
                "paramName": p.name,
                "paramDisplayName": p.name.replace("_", " ").title(),
                "x": p_vals_1d.tolist(),
                "mean": mean_1d.tolist(),
                "piUpper": (mean_1d + 1.96 * std_1d).tolist(),
                "piLower": (mean_1d - 1.96 * std_1d).tolist(),
                "observations": obs_1d,
            }
        )

    return {
        "status": "success",
        "p1": {"name": p1.name, "displayName": p1.name.replace("_", " ").title(), "vals": p1_vals},
        "p2": {"name": p2.name, "displayName": p2.name.replace("_", " ").title(), "vals": p2_vals},
        "objective": {"name": obj_spec.name, "displayName": obj_spec.name.replace("_", " ").title()},
        "zMean": Z_mean,
        "zStd": Z_std,
        "observations": observations,
        "slices1D": slices_1d,
    }


def get_evaluation_data(config_name: str) -> Dict[str, Any]:
    """Compute campaign summary metrics and convergence trajectory."""
    manager = get_manager(config_name)
    obj_spec = manager.spec.objectives[0]
    valid_df = manager.df[manager.df["Status"] == "Completed"].dropna(subset=[obj_spec.name])
    n_completed = len(valid_df)

    if n_completed > 0:
        best_obs = (
            float(valid_df[obj_spec.name].max())
            if obj_spec.direction == "maximize"
            else float(valid_df[obj_spec.name].min())
        )
    else:
        best_obs = 0.0

    convergence_history = []
    for i in range(1, n_completed + 1):
        sub_df = valid_df.iloc[:i]
        val = (
            float(sub_df[obj_spec.name].max())
            if obj_spec.direction == "maximize"
            else float(sub_df[obj_spec.name].min())
        )
        convergence_history.append({"step": i, "bestObserved": val})

    return {
        "totalCompleted": n_completed,
        "bestObserved": best_obs,
        "objectiveName": obj_spec.name.replace("_", " ").title(),
        "direction": obj_spec.direction,
        "convergenceHistory": convergence_history,
    }


def get_diagnostics(config_name: str) -> Dict[str, Any]:
    """Compute Leave-One-Out cross-validation diagnostics."""
    return get_manager(config_name).get_diagnostics()


def build_reproducibility_report(config_name: str) -> Dict[str, Any]:
    """Build a paper-oriented campaign snapshot with exact config and data hashes."""
    root = ensure_working_dir()
    manager = get_manager(config_name)
    config_path = root / "configs" / config_name
    pyproject_path = root / "pyproject.toml"
    project_metadata = pyproject_path.read_text(encoding="utf-8")
    version_match = re.search(
        r'(?ms)^\[project\].*?^version\s*=\s*"([^"]+)"',
        project_metadata,
    )
    if not version_match:
        raise ValueError(f"Could not determine application version from {pyproject_path}.")

    config_bytes = config_path.read_bytes()
    data_bytes = manager.data_file.read_bytes() if manager.data_file.exists() else None
    try:
        revision = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=str(root),
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        source_dirty = bool(
            subprocess.run(
                ["git", "status", "--porcelain"],
                cwd=str(root),
                capture_output=True,
                text=True,
                check=True,
            ).stdout.strip()
        )
    except (OSError, subprocess.SubprocessError):
        revision = None
        source_dirty = None

    statuses = manager.df["Status"].fillna("").astype(str) if "Status" in manager.df else pd.Series(dtype=str)
    counts = {
        status: int((statuses == status).sum())
        for status in ("Completed", "Planned", "Failed", "Excluded")
    }
    parameter_names = [parameter.name for parameter in manager.spec.parameters]
    completed_rows = manager.df[manager.df["Status"] == "Completed"] if "Status" in manager.df else manager.df.iloc[0:0]
    complete_settings = completed_rows.dropna(subset=parameter_names) if parameter_names else completed_rows
    repeated_settings = (
        int(complete_settings.duplicated(subset=parameter_names, keep="first").sum())
        if parameter_names
        else 0
    )
    clean_df = manager.df.astype(object).where(pd.notnull(manager.df), None)
    observation_rows = [
        {
            key: value.item() if hasattr(value, "item") else value
            for key, value in row.items()
        }
        for row in clean_df.to_dict(orient="records")
    ]

    return {
        "schemaVersion": 1,
        "generatedAtUtc": datetime.now(timezone.utc).isoformat(),
        "software": {
            "name": "O.R.B.I.T.",
            "version": version_match.group(1),
            "sourceRevision": revision,
            "sourceTreeDirty": source_dirty,
        },
        "protocol": {
            "filename": config_path.name,
            "sha256": hashlib.sha256(config_bytes).hexdigest(),
            "yaml": config_bytes.decode("utf-8"),
        },
        "observationLedger": {
            "filename": manager.data_file.name,
            "sha256": hashlib.sha256(data_bytes).hexdigest() if data_bytes is not None else None,
            "rowCountsByStatus": counts,
            "completedRepeatedSettings": repeated_settings,
            "rows": observation_rows,
        },
        "model": {
            "noiseModel": manager.spec.noise_model,
            "acquisition": getattr(manager.spec, "acquisition", None)
            or manager.gp_config.get("acquisition", {}),
            "diagnostics": {
                "status": "not_computed",
                "message": (
                    "Leave-one-out diagnostics are not computed during snapshot export because they refit "
                    "one Gaussian process per observation. Request them separately from Plan & Record → "
                    "3. Choose next trial → Check LOO Model Diagnostics."
                ),
            },
        },
        "interpretationNotes": [
            "Leave-one-out diagnostics are internal cross-validation, not independent experimental validation.",
            "Virtual Lab results are simulations and must not be presented as physical experimental measurements.",
            "Protocol constraints do not certify that a real-world experiment is safe; follow approved laboratory procedures.",
        ],
    }


def get_pareto_frontier(config_name: str) -> Dict[str, Any]:
    """Compute non-dominated Pareto frontier rows."""
    return get_manager(config_name).get_pareto_frontier()


def list_lab_simulators() -> List[Dict[str, Any]]:
    """Return metadata for all built-in physical and chemical Virtual Lab simulators."""
    from src.simulation.virtual_lab import LAB_SIMULATORS

    return [
        {
            "id": sim.id,
            "name": sim.name,
            "domain": sim.domain,
            "description": sim.description,
            "cost_per_trial": sim.cost_per_trial,
            "hours_per_trial": sim.hours_per_trial,
            "protocol_name": sim.protocol_name,
            "parameters": sim.parameters,
            "objective": sim.objective,
            "constraints": sim.constraints,
        }
        for sim in LAB_SIMULATORS.values()
    ]


def create_protocol_from_simulator(simulator_id: str) -> Dict[str, str]:
    """Create (or overwrite) a YAML protocol matching the chosen Virtual Lab simulator."""
    from src.simulation.virtual_lab import LAB_SIMULATORS

    if simulator_id not in LAB_SIMULATORS:
        raise ValueError(f"Unknown simulator '{simulator_id}'.")
    sim = LAB_SIMULATORS[simulator_id]
    return create_protocol(
        name=sim.protocol_name,
        parameters=sim.parameters,
        objective=sim.objective,
        constraints=sim.constraints,
        noise_model="gaussian",
        cost_per_trial=sim.cost_per_trial,
        hours_per_trial=sim.hours_per_trial,
        simulator_id=sim.id,
    )


def simulate_single_trial(
    simulator_id: str,
    params: Dict[str, Any],
    noise_scale: float = 1.0,
    custom_expr: Optional[str] = None,
    custom_noise: float = 0.5,
    seed: Optional[int] = None,
) -> Dict[str, float]:
    """Run one in-silico lab trial using either a built-in simulator or a custom expression."""
    from src.simulation.virtual_lab import LAB_SIMULATORS, evaluate_custom_expression

    rng = np.random.default_rng(seed)
    if simulator_id == "custom":
        if not custom_expr or not custom_expr.strip():
            raise ValueError("Custom simulator expression cannot be empty.")
        return evaluate_custom_expression(custom_expr.strip(), params, noise_std=custom_noise, rng=rng)

    if simulator_id not in LAB_SIMULATORS:
        raise ValueError(f"Unknown simulator '{simulator_id}'.")
    return LAB_SIMULATORS[simulator_id].evaluator(params, noise_scale, rng)


def simulate_and_log_batch(
    config_name: str,
    simulator_id: str,
    candidates: List[Dict[str, Any]],
    noise_scale: float = 1.0,
    custom_expr: Optional[str] = None,
    custom_noise: float = 0.5,
    seed: Optional[int] = None,
    source_note: Optional[str] = None,
) -> List[str]:
    """Simulate a batch of recommended candidates in the Virtual Lab and log them to the protocol ledger."""
    manager = get_manager(config_name)
    obj_name = manager.spec.objectives[0].name
    seed_sequence = np.random.SeedSequence(seed)
    trial_seeds = [
        int(child.generate_state(1, dtype=np.uint32)[0])
        for child in seed_sequence.spawn(len(candidates))
    ]
    observations: List[Dict[str, Any]] = []

    for cand, trial_seed in zip(candidates, trial_seeds):
        sim_res = simulate_single_trial(
            simulator_id=simulator_id,
            params=cand,
            noise_scale=noise_scale,
            custom_expr=custom_expr,
            custom_noise=custom_noise,
            seed=trial_seed,
        )
        raw_data = dict(cand)
        raw_data[obj_name] = sim_res["value"]
        raw_data["Status"] = "Completed"
        raw_data["Operator"] = f"VirtualLab ({simulator_id})"
        raw_data["Notes"] = (
            f"seed={trial_seed}; noise_scale={noise_scale}; "
            f"true={sim_res['true_value']:.3f}; noise_std={sim_res['noise_std']:.3f}"
        )
        if source_note:
            raw_data["Notes"] += f"; {source_note}"
        if simulator_id == "custom":
            raw_data["Notes"] += f"; expression={custom_expr}; custom_noise={custom_noise}"
        observations.append(raw_data)

    return manager.add_experiments(observations)


def run_virtual_campaign(
    simulator_id: str,
    initial_trials: int = 3,
    bo_steps: int = 8,
    batch_size: int = 1,
    noise_scale: float = 1.0,
    failure_rate: float = 0.0,
    seed: int = 42,
) -> Dict[str, Any]:
    """
    Run an end-to-end in-silico Bayesian Optimization campaign and compare against
    Random Search, OFAT (One-Factor-at-a-Time), and a 5-level Grid Search baseline.
    """
    from src.simulation.virtual_lab import LAB_SIMULATORS, generate_ofat_sequence, sample_random_params

    if simulator_id not in LAB_SIMULATORS:
        raise ValueError(f"Unknown simulator '{simulator_id}'.")

    sim = LAB_SIMULATORS[simulator_id]
    rng_bo = np.random.default_rng(seed)
    rng_rand = np.random.default_rng(seed + 999)
    rng_ofat = np.random.default_rng(seed + 1999)

    temp_name = f"temp_vlab_{sim.id}_{seed}"
    temp_filename = f"{temp_name}.yaml"
    obj_name = sim.objective["name"]
    direction = sim.objective["direction"]

    try:
        create_protocol(
            name=temp_name,
            parameters=sim.parameters,
            objective=sim.objective,
            constraints=sim.constraints,
            noise_model="gaussian",
        )
        manager = get_manager(temp_filename)

        bo_values: List[float] = []
        # 1. Seed initial trials
        for _ in range(max(2, initial_trials)):
            p = sample_random_params(sim.parameters, rng_bo)
            res = sim.evaluator(p, noise_scale, rng_bo)
            row = dict(p)
            row[obj_name] = res["value"]
            row["Status"] = "Completed"
            row["Operator"] = "VirtualLab-Seed"
            manager.add_experiment(row)
            bo_values.append(res["value"])

        # 2. Iterative Bayesian Optimization steps (with optional failure-rate injection)
        for _ in range(max(1, bo_steps)):
            rec = manager.get_recommendation(batch_size=max(1, batch_size))
            batch = rec.get("batch") or []
            for cand in batch:
                p = cand["recommendation"]
                if failure_rate > 0.0 and rng_bo.random() < failure_rate:
                    row = dict(p)
                    row["Status"] = "Failed"
                    row["Operator"] = "VirtualLab-BO"
                    row["Notes"] = "Simulated lab trial failure"
                    manager.add_experiment(row)
                    bo_values.append(bo_values[-1])
                else:
                    res = sim.evaluator(p, noise_scale, rng_bo)
                    row = dict(p)
                    row[obj_name] = res["value"]
                    row["Status"] = "Completed"
                    row["Operator"] = "VirtualLab-BO"
                    manager.add_experiment(row)
                    bo_values.append(res["value"])

        # 3. Random Search baseline with identical total trial budget
        total_trials = len(bo_values)
        rand_values: List[float] = []
        for _ in range(total_trials):
            p = sample_random_params(sim.parameters, rng_rand)
            res = sim.evaluator(p, noise_scale, rng_rand)
            rand_values.append(res["value"])

        # 4. OFAT (One-Factor-at-a-Time) baseline
        ofat_seq = generate_ofat_sequence(sim.parameters, total_trials)
        ofat_values: List[float] = []
        for p in ofat_seq:
            res = sim.evaluator(p, noise_scale, rng_ofat)
            ofat_values.append(res["value"])

        def _best_traj(vals: List[float]) -> List[float]:
            traj = []
            cur = vals[0]
            for v in vals:
                cur = max(cur, v) if direction == "maximize" else min(cur, v)
                traj.append(float(cur))
            return traj

        bo_traj = _best_traj(bo_values)
        rand_traj = _best_traj(rand_values)
        ofat_traj = _best_traj(ofat_values)

        # Estimate 5-level full factorial grid search cost
        grid_trials = 1
        for p in sim.parameters:
            grid_trials *= len(p["categories"]) if p["type"] == "categorical" else 5

        trials_saved = max(0, grid_trials - total_trials)
        money_saved = trials_saved * sim.cost_per_trial
        hours_saved = trials_saved * sim.hours_per_trial

        return {
            "status": "success",
            "simulatorName": sim.name,
            "objectiveName": obj_name.replace("_", " ").title(),
            "direction": direction,
            "totalTrials": total_trials,
            "gridTrials": grid_trials,
            "boBest": bo_traj[-1],
            "randomBest": rand_traj[-1],
            "ofatBest": ofat_traj[-1],
            "boTrajectory": bo_traj,
            "randomTrajectory": rand_traj,
            "ofatTrajectory": ofat_traj,
            "trialsSaved": trials_saved,
            "moneySaved": money_saved,
            "hoursSaved": hours_saved,
            "boCost": total_trials * sim.cost_per_trial,
            "gridCost": grid_trials * sim.cost_per_trial,
        }
    finally:
        try:
            delete_protocol(temp_filename)
        except Exception:
            pass


def generate_starter_design(
    config_name: str,
    n_trials: int = 4,
    simulate: bool = False,
    simulator_id: Optional[str] = None,
    noise_scale: float = 1.0,
    seed: int = 42,
) -> List[Dict[str, Any]]:
    """
    Generate space-filling initial starter trials via Latin Hypercube Sampling (LHS),
    respecting protocol bounds and constraints. Optionally runs them in the Virtual Lab.
    """
    from scipy.stats import qmc

    manager = get_manager(config_name)
    spec = manager.spec
    cont_params = [p for p in spec.parameters if p.type in ["continuous", "integer"]]
    cat_params = [p for p in spec.parameters if p.type == "categorical"]

    # Oversample slightly to allow constraint filtering
    n_sample = max(n_trials * 4, n_trials)
    if cont_params:
        sampler = qmc.LatinHypercube(d=len(cont_params), seed=seed)
        unit_samples = sampler.random(n=n_sample)
    else:
        unit_samples = np.zeros((n_sample, 0))

    rng = np.random.default_rng(seed)
    candidates: List[Dict[str, Any]] = []
    for row_idx in range(n_sample):
        if len(candidates) >= n_trials:
            break
        cand: Dict[str, Any] = {}
        for c_idx, p in enumerate(cont_params):
            lo, hi = float(p.bounds[0]), float(p.bounds[1])
            val = lo + unit_samples[row_idx, c_idx] * (hi - lo)
            cand[p.name] = int(round(val)) if p.type == "integer" else round(float(val), 4)
        for p in cat_params:
            cand[p.name] = p.categories[row_idx % len(p.categories)] if len(candidates) < len(p.categories) else p.categories[int(rng.integers(0, len(p.categories)))]

        if manager._is_feasible(cand):
            candidates.append(cand)

    if not candidates:
        raise ValueError("Could not generate feasible starter trials satisfying all protocol constraints.")

    if simulate and simulator_id:
        simulate_and_log_batch(
            config_name=config_name,
            simulator_id=simulator_id,
            candidates=candidates,
            noise_scale=noise_scale,
            seed=seed,
            source_note=f"LHS seed={seed}",
        )
    else:
        observations = []
        for cand in candidates:
            raw = dict(cand)
            raw["Status"] = "Planned"
            raw["Operator"] = "DoE-LHS"
            raw["Notes"] = f"Initial space-filling starter trial; lhs_seed={seed}"
            observations.append(raw)
        manager.add_experiments(observations)

    return candidates


def import_csv(config_name: str, csv_path: str) -> int:
    """Import external CSV observations into the active protocol's provenance ledger."""
    manager = get_manager(config_name)
    df_in = pd.read_csv(csv_path)
    if df_in.empty:
        return 0

    unknown_columns = sorted(set(df_in.columns) - set(manager.columns))
    if unknown_columns:
        raise ValueError(
            "CSV contains columns not defined by this protocol: " + ", ".join(unknown_columns)
        )

    observations: List[Dict[str, Any]] = []
    for _, row in df_in.iterrows():
        raw: Dict[str, Any] = {}
        for col in manager.columns:
            if col in df_in.columns and pd.notnull(row[col]):
                val = row[col]
                raw[col] = val.item() if hasattr(val, "item") else val
        if "Status" not in raw:
            raw["Status"] = "Completed"
        observations.append(raw)
    return len(manager.add_experiments(observations))


def get_campaign_summary(
    config_name: str,
    *,
    calculate_stopping_advice: bool = True,
) -> Dict[str, Any]:
    """Compute campaign metrics, optionally fitting a model for stopping advice."""
    manager = get_manager(config_name)
    spec = manager.spec
    obj_spec = spec.objectives[0]

    total_rows = len(manager.df)
    valid_df = manager.df[manager.df["Status"] == "Completed"].dropna(subset=[obj_spec.name])
    completed = len(valid_df)
    if "Status" in manager.df:
        executed_trials = int(manager.df["Status"].isin(["Completed", "Failed", "Excluded"]).sum())
    else:
        executed_trials = 0

    cost_per = float(getattr(spec, "cost_per_trial", 100.0))
    hours_per = float(getattr(spec, "hours_per_trial", 2.0))
    budget_limit = getattr(spec, "budget_limit", None)

    spent = executed_trials * cost_per
    hours_spent = executed_trials * hours_per

    grid_trials = 1
    for p in spec.parameters:
        grid_trials *= len(p.categories) if p.type == "categorical" else 5

    trials_saved = max(0, grid_trials - executed_trials)
    money_saved = trials_saved * cost_per
    hours_saved = trials_saved * hours_per

    best_obs = None
    if completed > 0:
        best_obs = (
            float(valid_df[obj_spec.name].max())
            if obj_spec.direction == "maximize"
            else float(valid_df[obj_spec.name].min())
        )

    # Stopping / diminishing returns heuristic
    stopping_advice = "Collect at least 2 completed trials to fit the surrogate model."
    should_stop = False
    if completed >= 5 and calculate_stopping_advice:
        try:
            rec = manager.get_recommendation(batch_size=1)
            ei_val = rec.get("acquisition", {}).get("value", 1.0)
            y_vals = valid_df[obj_spec.name].astype(float).values
            y_span = max(float(np.std(y_vals)), 1e-6)
            if ei_val < 0.01 * y_span:
                should_stop = True
                stopping_advice = "Diminishing returns detected (EI < 1% of spread) — consider stopping to save budget."
            else:
                stopping_advice = "Active improvement potential — continue optimizing."
        except Exception:
            stopping_advice = "Model active."
    elif completed >= 2:
        stopping_advice = "Model ready — run recommendations to explore & exploit."

    return {
        "totalTrials": total_rows,
        "executedTrials": executed_trials,
        "completedTrials": completed,
        "bestObserved": best_obs,
        "objectiveName": obj_spec.name.replace("_", " ").title(),
        "direction": obj_spec.direction,
        "costPerTrial": cost_per,
        "hoursPerTrial": hours_per,
        "budgetSpent": spent,
        "hoursSpent": hours_spent,
        "budgetLimit": budget_limit,
        "budgetRemaining": (budget_limit - spent) if budget_limit is not None else None,
        "gridTrials": grid_trials,
        "moneySaved": money_saved,
        "hoursSaved": hours_saved,
        "shouldStop": should_stop,
        "stoppingAdvice": stopping_advice,
    }
