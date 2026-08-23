import os
import yaml
from pathlib import Path
from typing import Dict, List, Any, Optional
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import pandas as pd
import numpy as np

from src.orchestration.experiment_manager import ExperimentManager
from src.schema.experiment_spec import ParameterSpec, ObjectiveSpec, DerivedFromSpec, ExperimentSpec, dump_spec, load_spec
from src.models.gp import GaussianProcessModel

app = FastAPI(
    title="O.R.B.I.T. Research Engine API",
    description="REST API serving Optimization-driven Research through Bayesian Iterative Trial design",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class ParameterModel(BaseModel):
    name: str
    type: str
    bounds: Optional[List[float]] = None
    categories: Optional[List[str]] = None
    units: Optional[str] = None

class DerivedFromModel(BaseModel):
    expression: str
    inputs: List[str]

class ObjectiveModel(BaseModel):
    name: str
    direction: str
    derived_from: Optional[DerivedFromModel] = None

class CreateProtocolRequest(BaseModel):
    name: str
    parameters: List[ParameterModel]
    objective: ObjectiveModel
    constraints: Optional[List[str]] = None
    noise_model: str = "gaussian"

class LogExperimentRequest(BaseModel):
    config_name: str
    raw_data: Dict[str, Any]

class UpdateLogRequest(BaseModel):
    config_name: str
    rows: List[Dict[str, Any]]

class RecommendationRequest(BaseModel):
    config_name: str
    batch_size: Optional[int] = 1

def get_manager(config_name: str) -> ExperimentManager:
    config_file = Path("configs") / config_name
    if not config_file.exists():
        config_file = Path("backend/configs") / config_name
    if not config_file.exists():
        raise HTTPException(status_code=404, detail=f"Protocol config '{config_name}' not found.")
    try:
        return ExperimentManager(config_name)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Error initializing protocol '{config_name}': {str(e)}")

@app.get("/api/health")
def health_check():
    return {"status": "ok", "app": "O.R.B.I.T. API v1.0.0"}

@app.get("/api/protocols")
def list_protocols():
    configs_dir = Path("configs")
    if not configs_dir.exists():
        return []
    
    protocols = []
    for f in sorted(configs_dir.glob("*.yaml")):
        if "milestone" in f.name:
            continue
        display_name = f.stem.replace("_", " ").title()
        protocols.append({
            "filename": f.name,
            "id": f.stem,
            "name": display_name
        })
    return protocols

@app.get("/api/protocols/{config_name}")
def get_protocol_detail(config_name: str):
    manager = get_manager(config_name)
    spec = manager.spec
    
    params_data = []
    for p in spec.parameters:
        params_data.append({
            "name": p.name,
            "displayName": p.name.replace("_", " ").title(),
            "type": p.type,
            "bounds": p.bounds,
            "categories": p.categories,
            "units": p.units
        })
        
    obj = spec.objectives[0]
    obj_data = {
        "name": obj.name,
        "displayName": obj.name.replace("_", " ").title(),
        "direction": obj.direction,
        "derivedFrom": {
            "expression": obj.derived_from.expression,
            "inputs": obj.derived_from.inputs
        } if obj.derived_from else None
    }
    
    df_clean = manager.df.astype(object).where(pd.notnull(manager.df), None)
    log_rows = df_clean.to_dict(orient="records")
    
    return {
        "name": spec.name,
        "displayName": spec.name.replace("_", " ").title(),
        "noiseModel": spec.noise_model,
        "parameters": params_data,
        "objective": obj_data,
        "constraints": getattr(spec, "constraints", []),
        "columns": manager.columns,
        "columnDisplayNames": [c.replace("_", " ") for c in manager.columns],
        "log": log_rows
    }

@app.post("/api/protocols")
def create_protocol(req: CreateProtocolRequest):
    try:
        parsed_params = []
        for p in req.parameters:
            p_kwargs = {"name": p.name.strip(), "type": p.type.strip()}
            if p.type in ['continuous', 'integer']:
                p_kwargs["bounds"] = p.bounds
            elif p.type == 'categorical':
                p_kwargs["categories"] = p.categories
            if p.units:
                p_kwargs["units"] = p.units.strip()
            parsed_params.append(ParameterSpec(**p_kwargs))
            
        derived = None
        if req.objective.derived_from:
            derived = DerivedFromSpec(
                expression=req.objective.derived_from.expression.strip(),
                inputs=req.objective.derived_from.inputs
            )
            
        obj_spec = ObjectiveSpec(
            name=req.objective.name.strip(),
            direction=req.objective.direction.strip(),
            derived_from=derived
        )
        
        new_spec = ExperimentSpec(
            name=req.name.strip().replace(" ", "_").lower(),
            parameters=parsed_params,
            objectives=[obj_spec],
            constraints=req.constraints or [],
            noise_model=req.noise_model.strip()
        )
        
        new_spec.validate()
        save_path = f"configs/{new_spec.name}.yaml"
        dump_spec(new_spec, save_path)
        
        return {
            "status": "success",
            "filename": f"{new_spec.name}.yaml",
            "name": new_spec.name
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to create protocol: {str(e)}")

@app.delete("/api/protocols/{config_name}")
def delete_protocol(config_name: str):
    yaml_path = Path("configs") / config_name
    csv_path = Path("results/data") / config_name.replace(".yaml", ".csv")
    
    deleted = False
    if yaml_path.exists():
        yaml_path.unlink()
        deleted = True
    if csv_path.exists():
        csv_path.unlink()
        
    if not deleted:
        raise HTTPException(status_code=404, detail="Protocol not found.")
        
    return {"status": "success", "message": f"Protocol '{config_name}' deleted."}

@app.post("/api/experiments")
def log_experiment(req: LogExperimentRequest):
    manager = get_manager(req.config_name)
    try:
        exp_id = manager.add_experiment(req.raw_data)
        return {
            "status": "success",
            "experimentId": exp_id,
            "message": f"Observation logged: {exp_id}"
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.put("/api/experiments/{config_name}")
def update_experiment_log(config_name: str, req: UpdateLogRequest):
    manager = get_manager(config_name)
    try:
        new_df = pd.DataFrame(req.rows)
        for col in manager.columns:
            if col not in new_df.columns:
                new_df[col] = np.nan
        manager.df = new_df[manager.columns]
        manager.df.to_csv(manager.data_file, index=False)
        return {"status": "success", "message": "Observation log updated."}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.post("/api/recommendations")
def get_recommendation(req: RecommendationRequest):
    manager = get_manager(req.config_name)
    try:
        res = manager.get_recommendation(batch_size=req.batch_size or 1)
        return res
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/api/surrogate/{config_name}")
def get_surrogate_model(config_name: str):
    manager = get_manager(config_name)
    spec = manager.spec
    obj_spec = spec.objectives[0]
    
    X, y, alpha = manager.get_valid_dataset()
    if len(X) < 2:
        return {"status": "insufficient_data", "message": "At least 2 completed experiments are required."}
        
    gp = GaussianProcessModel(alpha=alpha)
    gp.fit(X, y)
    
    cont_params = [p for p in spec.parameters if p.type in ['continuous', 'integer']]
    
    if len(cont_params) < 2:
        return {"status": "unsupported", "message": "Surrogate model visualization requires at least 2 continuous parameters."}
        
    p1, p2 = cont_params[0], cont_params[1]
    
    grid_size = 40
    p1_vals = np.linspace(p1.bounds[0], p1.bounds[1], grid_size).tolist()
    p2_vals = np.linspace(p2.bounds[0], p2.bounds[1], grid_size).tolist()
    
    P1, P2 = np.meshgrid(p1_vals, p2_vals)
    
    full_grid_df = pd.DataFrame()
    full_grid_df[p1.name] = P1.ravel()
    full_grid_df[p2.name] = P2.ravel()
    
    for p in spec.parameters:
        if p.name not in [p1.name, p2.name]:
            if p.type in ['continuous', 'integer']:
                full_grid_df[p.name] = p.bounds[0]
            else:
                full_grid_df[p.name] = p.categories[0]
                
    X_grid_encoded = manager._encode_X(full_grid_df)
    mean, std = gp.predict(X_grid_encoded, return_std=True)
    
    if obj_spec.direction == 'minimize':
        mean = -mean
        
    Z_mean = mean.reshape(P1.shape).tolist()
    Z_std = std.reshape(P1.shape).tolist()
    
    req_cols = [p1.name, p2.name, obj_spec.name]
    df_valid = manager.df[manager.df['Status'] == 'Completed'].dropna(subset=req_cols)
    
    observations = []
    for _, row in df_valid.iterrows():
        observations.append({
            p1.name: float(row[p1.name]),
            p2.name: float(row[p2.name]),
            obj_spec.name: float(row[obj_spec.name])
        })
        
    slices_1d = []
    for p in cont_params:
        grid_size_1d = 50
        p_vals_1d = np.linspace(p.bounds[0], p.bounds[1], grid_size_1d)
        
        full_grid_1d = pd.DataFrame()
        full_grid_1d[p.name] = p_vals_1d
        for other_p in spec.parameters:
            if other_p.name != p.name:
                if other_p.type in ['continuous', 'integer']:
                    full_grid_1d[other_p.name] = other_p.bounds[0]
                else:
                    full_grid_1d[other_p.name] = other_p.categories[0]
                    
        X_1d_encoded = manager._encode_X(full_grid_1d)
        mean_1d, std_1d = gp.predict(X_1d_encoded, return_std=True)
        
        if obj_spec.direction == 'minimize':
            mean_1d = -mean_1d
            
        pi_upper = (mean_1d + 1.96 * std_1d).tolist()
        pi_lower = (mean_1d - 1.96 * std_1d).tolist()
        
        df_p_valid = manager.df[manager.df['Status'] == 'Completed'].dropna(subset=[p.name, obj_spec.name])
        obs_1d = [{"x": float(r[p.name]), "y": float(r[obj_spec.name])} for _, r in df_p_valid.iterrows()]
        
        slices_1d.append({
            "paramName": p.name,
            "paramDisplayName": p.name.replace("_", " ").title(),
            "x": p_vals_1d.tolist(),
            "mean": mean_1d.tolist(),
            "piUpper": pi_upper,
            "piLower": pi_lower,
            "observations": obs_1d
        })
        
    return {
        "status": "success",
        "p1": {"name": p1.name, "displayName": p1.name.replace("_", " ").title(), "vals": p1_vals},
        "p2": {"name": p2.name, "displayName": p2.name.replace("_", " ").title(), "vals": p2_vals},
        "objective": {"name": obj_spec.name, "displayName": obj_spec.name.replace("_", " ").title()},
        "zMean": Z_mean,
        "zStd": Z_std,
        "observations": observations,
        "slices1D": slices_1d
    }

@app.get("/api/evaluation/{config_name}")
def get_evaluation_data(config_name: str):
    manager = get_manager(config_name)
    spec = manager.spec
    obj_spec = spec.objectives[0]
    
    valid_df = manager.df[manager.df['Status'] == 'Completed'].dropna(subset=[obj_spec.name])
    n_completed = len(valid_df)
    
    if n_completed > 0:
        if obj_spec.direction == 'maximize':
            best_obs = float(valid_df[obj_spec.name].max())
        else:
            best_obs = float(valid_df[obj_spec.name].min())
    else:
        best_obs = 0.0
        
    convergence_history = []
    if n_completed > 0:
        for i in range(1, n_completed + 1):
            sub_df = valid_df.iloc[:i]
            val = float(sub_df[obj_spec.name].max()) if obj_spec.direction == 'maximize' else float(sub_df[obj_spec.name].min())
            convergence_history.append({
                "step": i,
                "bestObserved": val
            })
            
    return {
        "totalCompleted": n_completed,
        "bestObserved": best_obs,
        "objectiveName": obj_spec.name.replace("_", " ").title(),
        "direction": obj_spec.direction,
        "convergenceHistory": convergence_history
    }

@app.get("/api/diagnostics/{config_name}")
def get_diagnostics(config_name: str):
    manager = get_manager(config_name)
    try:
        return manager.get_diagnostics()
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/api/pareto/{config_name}")
def get_pareto_frontier(config_name: str):
    manager = get_manager(config_name)
    try:
        return manager.get_pareto_frontier()
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
