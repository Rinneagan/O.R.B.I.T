import pandas as pd
import numpy as np
from typing import Any, Callable, Dict, List, Optional, Tuple
from datetime import datetime
import copy
import os
import shutil
import tempfile
from src.models.gp import GaussianProcessModel

DEFAULT_ACQUISITION_CONFIG = {
    "acquisition": {"type": "expected_improvement", "xi": 0.01},
}
from src.acquisition.ei import ExpectedImprovement
from src.acquisition.ucb import UpperConfidenceBound
from src.schema.experiment_spec import load_spec, ExperimentSpec, ParameterSpec
from asteval import Interpreter
from pathlib import Path
import itertools

class ExperimentManager:
    """
    Orchestration layer for O.R.B.I.T.
    Handles data provenance, validation, derived calculations, categorical encoding,
    and interfaces with the core scientific modules (GP, EI).
    """
    
    def __init__(self, config_name: str):
        base_dir = Path(".")
        if (Path("backend/configs") / config_name).exists():
            base_dir = Path("backend")
            
        config_path = base_dir / "configs" / config_name
        self.spec = load_spec(str(config_path))
        
        # Determine the data file dynamically based on the experiment name
        self.data_file = base_dir / "results" / "data" / f"{self.spec.name}.csv"
        self.data_file.parent.mkdir(parents=True, exist_ok=True)
        
        # Acquisition used when a protocol does not choose one. Built in so a
        # study opens without any research config files next to it.
        self.gp_config = copy.deepcopy(DEFAULT_ACQUISITION_CONFIG)
            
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
        status = data.get('Status', 'Completed')
        if status not in valid_statuses:
            raise ValueError(f"Status must be one of {valid_statuses}")
            
        for p in self.spec.parameters:
            val = data.get(p.name)
            if val is None or pd.isna(val) or val == "":
                raise ValueError(f"Parameter '{p.name}' is required for every trial.")
                
            if p.type in ['continuous', 'integer']:
                try:
                    val = float(val)
                except (TypeError, ValueError):
                    raise ValueError(f"Parameter {p.name} must be numeric.")
                if not np.isfinite(val):
                    raise ValueError(f"Parameter {p.name} must be finite.")
                if not (p.bounds[0] <= val <= p.bounds[1]):
                    raise ValueError(f"{p.name} ({val}) is out of bounds {p.bounds}.")
                if p.type == 'integer' and not val.is_integer():
                    raise ValueError(f"Parameter {p.name} must be an integer.")
                data[p.name] = int(val) if p.type == 'integer' else val
            elif p.type == 'categorical':
                if val not in p.categories:
                    raise ValueError(f"{p.name} ({val}) is not a valid category {p.categories}.")

        params = {p.name: data[p.name] for p in self.spec.parameters}
        if not self._is_feasible(params):
            raise ValueError("Trial violates one or more protocol constraints.")

    def _prepare_experiment(self, raw_data: Dict[str, Any]) -> Dict[str, Any]:
        """Validate and normalize one observation without changing the ledger."""
        raw_data = dict(raw_data)
        raw_data.setdefault('Status', 'Completed')
        self._validate_raw_data(raw_data)
        
        if 'Timestamp' not in raw_data:
            raw_data['Timestamp'] = datetime.now().isoformat()
            
        if not raw_data.get('Experiment_ID'):
            count = len(self.df) + 1
            raw_data['Experiment_ID'] = f"ORBIT-{count:03d}"
            
        # Calculate derived quantities
        for obj in self.spec.objectives:
            if obj.derived_from:
                if raw_data.get('Status') == 'Completed':
                    missing = [
                        inp for inp in obj.derived_from.inputs
                        if raw_data.get(inp) is None or pd.isna(raw_data.get(inp)) or raw_data.get(inp) == ""
                    ]
                    if missing:
                        raise ValueError(
                            f"Completed trial requires inputs for derived objective '{obj.name}': "
                            + ", ".join(missing)
                        )
                    # Set variables in asteval environment
                    for inp in obj.derived_from.inputs:
                        self.aeval.symtable[inp] = float(raw_data[inp])
                    try:
                        self.aeval.error = []
                        result = self.aeval(obj.derived_from.expression)
                        if len(self.aeval.error) > 0:
                            raise ValueError(f"Evaluation error for {obj.name}: {self.aeval.error[0].get_error()}")
                        if not np.isfinite(float(result)):
                            raise ValueError(f"Derived objective '{obj.name}' must be finite.")
                        raw_data[obj.name] = result
                    except Exception as e:
                        raise ValueError(f"Failed to calculate derived quantity {obj.name}: {str(e)}")
                else:
                    raw_data[obj.name] = np.nan
            elif raw_data.get('Status') == 'Completed':
                value = raw_data.get(obj.name)
                try:
                    value = float(value)
                except (TypeError, ValueError):
                    raise ValueError(f"Completed trial requires a numeric value for objective '{obj.name}'.")
                if not np.isfinite(value):
                    raise ValueError(f"Objective '{obj.name}' must be finite.")
                raw_data[obj.name] = value
        
        return {col: raw_data.get(col, np.nan) for col in self.columns}
        
    def _write_ledger(self, dataframe: pd.DataFrame) -> None:
        """Persist a complete ledger atomically and retain the prior version as .bak."""
        self.data_file.parent.mkdir(parents=True, exist_ok=True)
        temp_path = None
        try:
            with tempfile.NamedTemporaryFile(
                dir=str(self.data_file.parent), suffix=".tmp", delete=False
            ) as temp_file:
                temp_path = temp_file.name
            dataframe.to_csv(temp_path, index=False)
            if self.data_file.exists():
                shutil.copy2(self.data_file, self.data_file.with_suffix(self.data_file.suffix + ".bak"))
            os.replace(temp_path, self.data_file)
        finally:
            if temp_path and os.path.exists(temp_path):
                os.unlink(temp_path)

    def add_experiments(self, observations: List[Dict[str, Any]]) -> List[str]:
        """Validate a batch before appending it so failed imports cannot partially write."""
        existing_ids = set()
        if 'Experiment_ID' in self.df.columns:
            existing_ids = set(self.df['Experiment_ID'].dropna().astype(str))

        rows = []
        ids = []
        for observation in observations:
            data = dict(observation)
            if not data.get('Experiment_ID'):
                data['Experiment_ID'] = f"ORBIT-{len(self.df) + len(rows) + 1:03d}"
            row = self._prepare_experiment(data)
            exp_id = str(row['Experiment_ID'])
            if exp_id in existing_ids:
                raise ValueError(f"Duplicate Experiment_ID '{exp_id}'.")
            existing_ids.add(exp_id)
            rows.append(row)
            ids.append(exp_id)

        if rows:
            updated = pd.concat([self.df, pd.DataFrame(rows, columns=self.columns)], ignore_index=True)
            self._write_ledger(updated)
            self.df = updated
        return ids

    def replace_experiments(self, observations: List[Dict[str, Any]]) -> None:
        """Validate and atomically replace all rows in the observation ledger."""
        rows = []
        seen_ids = set()
        for index, observation in enumerate(observations):
            data = dict(observation)
            if not data.get('Experiment_ID'):
                data['Experiment_ID'] = f"ORBIT-{index + 1:03d}"
            row = self._prepare_experiment(data)
            exp_id = str(row['Experiment_ID'])
            if exp_id in seen_ids:
                raise ValueError(f"Duplicate Experiment_ID '{exp_id}'.")
            seen_ids.add(exp_id)
            rows.append(row)
        updated = pd.DataFrame(rows, columns=self.columns)
        self._write_ledger(updated)
        self.df = updated

    def restore_backup(self) -> int:
        """Restore the validated previous ledger while preserving the current ledger as the new backup."""
        backup_path = self.data_file.with_suffix(self.data_file.suffix + ".bak")
        if not backup_path.exists():
            raise FileNotFoundError(f"No ledger backup exists at {backup_path}.")
        backup_df = pd.read_csv(backup_path)
        unknown_columns = sorted(set(backup_df.columns) - set(self.columns))
        if unknown_columns:
            raise ValueError(
                "Ledger backup contains columns not defined by this protocol: "
                + ", ".join(unknown_columns)
            )
        rows = backup_df.astype(object).where(pd.notnull(backup_df), None).to_dict(orient="records")
        self.replace_experiments(rows)
        return len(rows)

    def add_experiment(self, raw_data: Dict[str, Any]) -> str:
        """Validate, normalize, and persist one experimental observation."""
        return self.add_experiments([raw_data])[0]
        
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
                result[p.name] = int(round(float(x_encoded[idx]))) if p.type == 'integer' else x_encoded[idx]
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

        if cont_params:
            from scipy.stats import qmc
            from scipy.optimize import minimize

            n_qmc = min(2048, max(512, 256 * len(cont_params)))
            sampler = qmc.LatinHypercube(d=len(cont_params), seed=42)
            unit_pts = sampler.random(n=n_qmc)
            cont_grid = np.zeros_like(unit_pts)
            for idx, p in enumerate(cont_params):
                lo, hi = float(p.bounds[0]), float(p.bounds[1])
                cont_grid[:, idx] = lo + unit_pts[:, idx] * (hi - lo)
                if p.type == 'integer':
                    cont_grid[:, idx] = np.clip(np.rint(cont_grid[:, idx]), lo, hi)
        else:
            cont_grid = np.array([[]])
            
        if cat_params:
            cat_options = [p.categories for p in cat_params]
            cat_combinations = list(itertools.product(*cat_options))
        else:
            cat_combinations = [()]
            
        alpha_curr = None if alpha is None else np.asarray(alpha, dtype=float).copy()
        fitted_kernel = None
        for batch_step in range(max(1, batch_size)):
            gp = GaussianProcessModel(alpha=alpha_curr)
            # Optimise hyperparameters on real data only; later batch steps add
            # believed (not measured) points, so they reuse the fitted kernel
            # and only recompute the posterior.
            gp.fit(X_curr, y_curr, kernel=fitted_kernel)
            if fitted_kernel is None:
                fitted_kernel = gp.gp.kernel_
            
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
                    checker = self._feasibility_checker()
                    for r_idx in range(len(full_grid)):
                        row_dict = self._decode_X(full_grid[r_idx])
                        if not checker(row_dict):
                            ei_values[r_idx] = -float('inf')
                            
                local_best_idx = int(np.argmax(ei_values))
                local_max_ei = float(ei_values[local_best_idx])
                local_best_x = full_grid[local_best_idx]

                # Local L-BFGS-B continuous refinement from top feasible QMC seeds
                if cont_params and np.isfinite(local_max_ei):
                    top_k = np.argsort(ei_values)[-5:][::-1]
                    cont_bounds = [(float(p.bounds[0]), float(p.bounds[1])) for p in cont_params]

                    def _assemble_encoded(c_vec: np.ndarray) -> np.ndarray:
                        if len(encoded_cat_part) == 0:
                            return c_vec
                        out_vec = np.zeros(X.shape[1], dtype=float)
                        c_i, ct_i = 0, 0
                        for p in self.spec.parameters:
                            if p.type in ['continuous', 'integer']:
                                out_vec[c_i] = c_vec[ct_i]
                                c_i += 1
                                ct_i += 1
                            else:
                                width = len(p.categories)
                                p_idx = cat_params.index(p)
                                start_cat = sum(len(cp.categories) for cp in cat_params[:p_idx])
                                out_vec[c_i:c_i + width] = encoded_cat_part[start_cat:start_cat + width]
                                c_i += width
                        return out_vec

                    def _extract_cont(full_vec: np.ndarray) -> np.ndarray:
                        c_vals = []
                        c_i = 0
                        for p in self.spec.parameters:
                            if p.type in ['continuous', 'integer']:
                                c_vals.append(full_vec[c_i])
                                c_i += 1
                            else:
                                c_i += len(p.categories)
                        return np.array(c_vals, dtype=float)

                    def _neg_acq(c_vec: np.ndarray) -> float:
                        enc = _assemble_encoded(c_vec).reshape(1, -1)
                        return -float(acq(enc, gp, y_best)[0])

                    for seed_idx in top_k:
                        if not np.isfinite(ei_values[seed_idx]):
                            continue
                        x0 = _extract_cont(full_grid[seed_idx])
                        opt = minimize(_neg_acq, x0=x0, method="L-BFGS-B", bounds=cont_bounds, options={"maxiter": 25})
                        cand_enc = _assemble_encoded(opt.x)
                        cand_decoded = self._decode_X(cand_enc)
                        cand_enc = self._encode_X(pd.DataFrame([cand_decoded]))[0]
                        if getattr(self.spec, 'constraints', None) and not self._is_feasible(cand_decoded):
                            continue
                        cand_val = float(acq(cand_enc.reshape(1, -1), gp, y_best)[0])
                        if cand_val > local_max_ei:
                            local_max_ei = cand_val
                            local_best_x = cand_enc

                if local_max_ei > max_ei:
                    max_ei = local_max_ei
                    best_x_encoded = local_best_x

            if best_x_encoded is None or not np.isfinite(max_ei):
                return {
                    "status": "no_feasible_candidate",
                    "message": "No feasible candidate was found. Review the protocol constraints and parameter bounds.",
                    "recommendation": None,
                    "batch": batch_results,
                }
                    
            next_x_decoded = self._decode_X(best_x_encoded)
            mean_pred, std_pred = gp.predict(best_x_encoded.reshape(1, -1), return_std=True)
            mean_pred_val = mean_pred[0]
            std_pred_val = std_pred[0]
            
            # Kriging Believer: hallucinate y_pred as observation for next batch iteration
            X_curr = np.vstack([X_curr, best_x_encoded])
            y_curr = np.append(y_curr, mean_pred_val)
            if alpha_curr is not None:
                alpha_curr = np.append(alpha_curr, float(np.median(alpha_curr)))
            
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
            "nObservations": int(len(y)),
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
        if len(X) < 3:
            return {
                "status": "insufficient_data",
                "message": "At least 3 completed experiments are required for leave-one-out diagnostics."
            }
        return compute_gp_diagnostics(X, y, alpha=alpha, direction=self.spec.objectives[0].direction)

    def _feasibility_checker(self) -> Callable[[Dict[str, Any]], bool]:
        """Return a constraint checker that reuses one interpreter.

        Creating an asteval Interpreter is far more expensive than evaluating
        an expression, so candidate screening builds one and reuses it.
        """
        constraints = [str(c) for c in (getattr(self.spec, 'constraints', None) or [])]
        if not constraints:
            return lambda _params: True
        aeval = Interpreter()

        def check(param_dict: Dict[str, Any]) -> bool:
            for k, v in param_dict.items():
                aeval.symtable[k] = v
            for constraint in constraints:
                try:
                    aeval.error = []
                    res = aeval(constraint)
                    if aeval.error or not bool(res):
                        return False
                except Exception:
                    return False
            return True

        return check

    def _is_feasible(self, param_dict: Dict[str, Any]) -> bool:
        return self._feasibility_checker()(param_dict)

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

