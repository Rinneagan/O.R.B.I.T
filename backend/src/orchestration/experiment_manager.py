import pandas as pd
import numpy as np
from typing import Dict, List, Tuple, Any, Optional
from datetime import datetime
from src.models.gp import GaussianProcessModel
from src.acquisition.ei import ExpectedImprovement
from src.acquisition.ucb import UpperConfidenceBound
from src.schema.experiment_spec import load_spec, ExperimentSpec, ParameterSpec
from asteval import Interpreter
import yaml
from pathlib import Path
import itertools

class ExperimentManager:
    """
    Orchestration layer for O.R.B.I.T.
    Handles data provenance, validation, derived calculations, categorical encoding,
    and interfaces with the core scientific modules (GP, EI).
    """
    
    def __init__(self, config_name: str = "moringa_coagulation.yaml"):
        base_dir = Path(".")
        if (Path("backend/configs") / config_name).exists():
            base_dir = Path("backend")
            
        config_path = base_dir / "configs" / config_name
        self.spec = load_spec(str(config_path))
        
        # Determine the data file dynamically based on the experiment name
        self.data_file = base_dir / "results" / "data" / f"{self.spec.name}.csv"
        self.data_file.parent.mkdir(parents=True, exist_ok=True)
        
        # Load legacy GP config for non-experiment specific hyperparams
        gp_config_path = base_dir / "configs" / "milestone5.yaml"
        with open(gp_config_path, "r") as f:
            self.gp_config = yaml.safe_load(f)
            
        self.aeval = Interpreter()
        
        # Define dynamic columns
        self.columns = ['Experiment_ID', 'Timestamp']
        for p in self.spec.parameters:
            self.columns.append(p.name)
            
        # Add raw inputs from objectives
        for obj in self.spec.objectives:
            if obj.derived_from:
                for inp in obj.derived_from.inputs:
                    if inp not in self.columns:
                        self.columns.append(inp)
            self.columns.append(obj.name)
            
        self.columns.extend(['Status', 'Operator', 'Notes'])
        
        # Remove duplicates preserving order
        self.columns = list(dict.fromkeys(self.columns))
        
        if self.data_file.exists():
            self.df = pd.read_csv(self.data_file)
            # Add missing columns dynamically if schema changed
            for col in self.columns:
                if col not in self.df.columns:
                    self.df[col] = np.nan
        else:
            self.df = pd.DataFrame(columns=self.columns)
            
    def _validate_raw_data(self, data: Dict[str, Any]) -> None:
        """Strict validation of raw inputs against the schema."""
        valid_statuses = ['Planned', 'Completed', 'Failed', 'Excluded']
        if 'Status' in data and data['Status'] not in valid_statuses:
            raise ValueError(f"Status must be one of {valid_statuses}")
            
        for p in self.spec.parameters:
            val = data.get(p.name)
            if val is None or pd.isna(val) or val == "":
                continue
                
            if p.type in ['continuous', 'integer']:
                try:
                    val = float(val)
                except ValueError:
                    raise ValueError(f"Parameter {p.name} must be numeric.")
                if not (p.bounds[0] <= val <= p.bounds[1]):
                    raise ValueError(f"{p.name} ({val}) is out of bounds {p.bounds}.")
            elif p.type == 'categorical':
                if val not in p.categories:
                    raise ValueError(f"{p.name} ({val}) is not a valid category {p.categories}.")

    def add_experiment(self, raw_data: Dict[str, Any]) -> str:
        """
        Accepts raw measurements, validates them, calculates derived quantities,
        and saves to the provenance trail.
        """
        self._validate_raw_data(raw_data)
        
        if 'Timestamp' not in raw_data:
            raw_data['Timestamp'] = datetime.now().isoformat()
            
        if 'Experiment_ID' not in raw_data:
            count = len(self.df) + 1
            raw_data['Experiment_ID'] = f"ORBIT-{count:03d}"
            
        # Calculate derived quantities
        for obj in self.spec.objectives:
            if obj.derived_from:
                # Ensure all required inputs are present and not nan
                can_compute = True
                for inp in obj.derived_from.inputs:
                    val = raw_data.get(inp)
                    if val is None or pd.isna(val) or val == "":
                        can_compute = False
                        break
                
                if can_compute and raw_data.get('Status') == 'Completed':
                    # Set variables in asteval environment
                    for inp in obj.derived_from.inputs:
                        self.aeval.symtable[inp] = float(raw_data[inp])
                    try:
                        result = self.aeval(obj.derived_from.expression)
                        if len(self.aeval.error) > 0:
                            raise ValueError(f"Evaluation error for {obj.name}: {self.aeval.error[0].get_error()}")
                        raw_data[obj.name] = result
                    except Exception as e:
                        raise ValueError(f"Failed to calculate derived quantity {obj.name}: {str(e)}")
                else:
                    raw_data[obj.name] = np.nan
        
        # Ensure all columns exist
        row_data = {col: raw_data.get(col, np.nan) for col in self.columns}
        
        new_row = pd.DataFrame([row_data])
        self.df = pd.concat([self.df, new_row], ignore_index=True)
        self.df.to_csv(self.data_file, index=False)
        
        return row_data['Experiment_ID']
        
    def _encode_X(self, df_subset: pd.DataFrame) -> np.ndarray:
        """
        One-hot encodes categorical parameters and extracts numerical values for the GP.
        """
        encoded_cols = []
        for p in self.spec.parameters:
            if p.type in ['continuous', 'integer']:
                encoded_cols.append(df_subset[p.name].values.reshape(-1, 1).astype(float))
            elif p.type == 'categorical':
                # One-hot encoding
                cats = p.categories
                # Create an array of shape (N, len(cats))
                one_hot = np.zeros((len(df_subset), len(cats)))
                vals = df_subset[p.name].values
                for i, cat in enumerate(cats):
                    one_hot[:, i] = (vals == cat).astype(float)
                encoded_cols.append(one_hot)
        
        if not encoded_cols:
            return np.empty((len(df_subset), 0))
        return np.hstack(encoded_cols)
        
    def _decode_X(self, x_encoded: np.ndarray) -> Dict[str, Any]:
        """
        Decodes a single row of the encoded format back into parameter names.
        """
        result = {}
        idx = 0
        for p in self.spec.parameters:
            if p.type in ['continuous', 'integer']:
                result[p.name] = x_encoded[idx]
                idx += 1
            elif p.type == 'categorical':
                # Argmax of the one-hot segment
                cat_idx = np.argmax(x_encoded[idx : idx + len(p.categories)])
                result[p.name] = p.categories[cat_idx]
                idx += len(p.categories)
        return result

    def get_valid_dataset(self) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """
        Returns (X_encoded, y, alpha) for valid (Completed) experiments.
        """
        # We only optimize the first objective for now
        obj_name = self.spec.objectives[0].name
        # Require all parameters and the objective to be present
        req_cols = [p.name for p in self.spec.parameters] + [obj_name]
        valid_df = self.df[self.df['Status'] == 'Completed'].dropna(subset=req_cols)
        
        X = self._encode_X(valid_df)
        y = valid_df[obj_name].values
        
        # If the direction is minimize, we invert y for the GP since EI maximizes
        if self.spec.objectives[0].direction == 'minimize':
            y = -y
            
        # Get heteroscedastic noise if requested
        if self.spec.noise_model == 'heteroscedastic':
            # Look for a True_Noise column from synthetic generation, or default to a small scalar if missing.
            # In real lab use, we'd estimate this from replicates, but for now we look for synthetic injection.
            if 'True_Noise' in valid_df.columns:
                alpha = valid_df['True_Noise'].values ** 2
            else:
                alpha = np.full(len(y), 1e-3)
        else:
            alpha = None
            
        return X, y, alpha
        
    def get_recommendation(self, batch_size: int = 1) -> Dict[str, Any]:
        """
        Calculates optimal Next Experiment(s) using Kriging Believer for batch_size > 1.
        """
        X, y, alpha = self.get_valid_dataset()
        
        if len(X) < 2:
            return {
                "status": "insufficient_data",
                "message": "At least 2 valid completed experiments are required.",
                "recommendation": None,
                "batch": []
            }
            
        X_curr = X.copy()
        y_curr = y.copy()
        batch_results = []
        
        acq_config = getattr(self.spec, "acquisition", None) or self.gp_config.get("acquisition", {})
        acq_type = acq_config.get("type", "expected_improvement")
        
        cont_params = [p for p in self.spec.parameters if p.type in ['continuous', 'integer']]
        cat_params = [p for p in self.spec.parameters if p.type == 'categorical']
        
        grid_size = 40
        if cont_params:
            axes = [np.linspace(p.bounds[0], p.bounds[1], grid_size) for p in cont_params]
            mesh = np.meshgrid(*axes)
            cont_grid = np.c_[[m.ravel() for m in mesh]].T
        else:
            cont_grid = np.array([[]])
            
        if cat_params:
            cat_options = [p.categories for p in cat_params]
            cat_combinations = list(itertools.product(*cat_options))
        else:
            cat_combinations = [()]
            
        for batch_step in range(max(1, batch_size)):
            gp = GaussianProcessModel(alpha=alpha)
            gp.fit(X_curr, y_curr)
            
            if acq_type == "upper_confidence_bound":
                acq = UpperConfidenceBound(kappa=acq_config.get("kappa", 2.5))
            else:
                acq = ExpectedImprovement(xi=acq_config.get("xi", 0.01))
                
            y_best = np.max(y_curr)
            best_x_encoded = None
            max_ei = -float('inf')
            
            for cat_comb in cat_combinations:
                encoded_cat_part = []
                for i, p in enumerate(cat_params):
                    cat_val = cat_comb[i]
                    one_hot = np.zeros(len(p.categories))
                    one_hot[p.categories.index(cat_val)] = 1.0
                    encoded_cat_part.extend(one_hot)
                encoded_cat_part = np.array(encoded_cat_part)
                
                if cont_grid.shape[1] > 0:
                    if len(encoded_cat_part) > 0:
                        cat_grid = np.tile(encoded_cat_part, (len(cont_grid), 1))
                        full_grid = np.zeros((len(cont_grid), X.shape[1]))
                        c_idx, ct_idx = 0, 0
                        for p in self.spec.parameters:
                            if p.type in ['continuous', 'integer']:
                                full_grid[:, c_idx] = cont_grid[:, ct_idx]
                                c_idx += 1
                                ct_idx += 1
                            else:
                                width = len(p.categories)
                                p_idx = cat_params.index(p)
                                start_cat = sum([len(cp.categories) for cp in cat_params[:p_idx]])
                                end_cat = start_cat + width
                                full_grid[:, c_idx : c_idx+width] = cat_grid[:, start_cat:end_cat]
                                c_idx += width
                    else:
                        full_grid = cont_grid
                else:
                    full_grid = encoded_cat_part.reshape(1, -1)
                    
                ei_values = acq(full_grid, gp, y_best)
                if getattr(self.spec, 'constraints', None):
                    for r_idx in range(len(full_grid)):
                        row_dict = self._decode_X(full_grid[r_idx])
                        if not self._is_feasible(row_dict):
                            ei_values[r_idx] = -float('inf')
                            
                local_best_idx = np.argmax(ei_values)
                local_max_ei = ei_values[local_best_idx]
                
                if local_max_ei > max_ei:
                    max_ei = local_max_ei
                    best_x_encoded = full_grid[local_best_idx]
                    
            next_x_decoded = self._decode_X(best_x_encoded)
            mean_pred, std_pred = gp.predict(best_x_encoded.reshape(1, -1), return_std=True)
            mean_pred_val = mean_pred[0]
            std_pred_val = std_pred[0]
            
            # Kriging Believer: hallucinate y_pred as observation for next batch iteration
            X_curr = np.vstack([X_curr, best_x_encoded])
            y_curr = np.append(y_curr, mean_pred_val)
            
            display_mean = mean_pred_val
            if self.spec.objectives[0].direction == 'minimize':
                display_mean = -mean_pred_val
                
            pi_lower = display_mean - 1.96 * std_pred_val
            pi_upper = display_mean + 1.96 * std_pred_val
            
            if self.spec.objectives[0].direction == 'minimize':
                real_best = -y_best
                z_score = (real_best - display_mean) / (std_pred_val + 1e-9)
            else:
                z_score = (display_mean - y_best) / (std_pred_val + 1e-9)
            
            if z_score > 1.0:
                rationale = "Exploitation: High predicted performance in a relatively known region."
            elif std_pred_val > np.std(y):
                rationale = "Exploration: High model uncertainty in a poorly explored region of the design space."
            else:
                rationale = "Balanced: High expected improvement, balancing predicted performance and model uncertainty."
                
            batch_results.append({
                "candidateIndex": batch_step + 1,
                "recommendation": next_x_decoded,
                "prediction": {
                    "mean": float(display_mean),
                    "pi_lower": float(pi_lower),
                    "pi_upper": float(pi_upper)
                },
                "acquisition": {
                    "value": float(max_ei)
                },
                "rationale": rationale
            })
            
        first_rec = batch_results[0]
        return {
            "status": "success",
            "batchSize": batch_size,
            "recommendation": first_rec["recommendation"],
            "prediction": first_rec["prediction"],
            "acquisition": first_rec["acquisition"],
            "rationale": first_rec["rationale"],
            "y_best_so_far": float(-np.max(y)) if self.spec.objectives[0].direction == 'minimize' else float(np.max(y)),
            "batch": batch_results
        }

    def get_diagnostics(self) -> Dict[str, Any]:
        """
        Computes LOO cross-validation diagnostics metrics (MAE, RMSE, R^2, PICP).
        """
        from src.evaluation.diagnostics import compute_gp_diagnostics
        X, y, alpha = self.get_valid_dataset()
        if len(X) < 2:
            return {
                "status": "insufficient_data",
                "message": "At least 2 completed experiments are required for diagnostics."
            }
        return compute_gp_diagnostics(X, y, alpha=alpha, direction=self.spec.objectives[0].direction)

    def _is_feasible(self, param_dict: Dict[str, Any]) -> bool:
        constraints = getattr(self.spec, 'constraints', None)
        if not constraints:
            return True
        aeval = Interpreter()
        for k, v in param_dict.items():
            aeval.symtable[k] = v
        for constraint in constraints:
            try:
                res = aeval(str(constraint))
                if not bool(res):
                    return False
            except Exception:
                return False
        return True

    def get_pareto_frontier(self) -> Dict[str, Any]:
        """
        Computes non-dominated Pareto frontier observation rows for multi-objective optimization.
        """
        from src.optimization.pareto import find_pareto_frontier
        
        obj_names = [o.name for o in self.spec.objectives]
        obj_dirs = [o.direction for o in self.spec.objectives]
        
        df_valid = self.df[self.df['Status'] == 'Completed'].dropna(subset=obj_names)
        if len(df_valid) == 0:
            return {
                "status": "insufficient_data",
                "message": "No completed experiments with valid objective values.",
                "paretoPoints": []
            }
            
        Y = df_valid[obj_names].values
        is_pareto, pareto_indices = find_pareto_frontier(Y, obj_dirs)
        
        pareto_df = df_valid.iloc[pareto_indices].copy()
        df_clean = pareto_df.astype(object).where(pd.notnull(pareto_df), None)
        pareto_rows = df_clean.to_dict(orient="records")
        
        return {
            "status": "success",
            "totalCompleted": len(df_valid),
            "paretoCount": len(pareto_indices),
            "objectives": [
                {"name": o.name, "displayName": o.name.replace("_", " ").title(), "direction": o.direction}
                for o in self.spec.objectives
            ],
            "paretoPoints": pareto_rows
        }

