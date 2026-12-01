import numpy as np
from typing import Any, Dict, List, Tuple

from scipy.linalg import cho_solve, cholesky
from src.models.gp import GaussianProcessModel

def compute_gp_diagnostics(X: np.ndarray, y: np.ndarray, alpha: float = 1e-6, direction: str = 'maximize') -> Dict[str, Any]:
    n_samples = len(X)
    if n_samples < 3:
        return {
            "status": "insufficient_data",
            "message": "At least 3 completed experiments are required for leave-one-out diagnostics."
        }

    loo_preds, loo_stds = _closed_form_loo(X, y, alpha)

    y_true = np.array(y)
    
    if direction == 'minimize':
        loo_preds_display = -loo_preds
        y_true_display = -y_true
    else:
        loo_preds_display = loo_preds
        y_true_display = y_true
        
    residuals = y_true_display - loo_preds_display
    mae = float(np.mean(np.abs(residuals)))
    rmse = float(np.sqrt(np.mean(residuals ** 2)))
    
    y_bar = np.mean(y_true_display)
    ss_tot = np.sum((y_true_display - y_bar) ** 2)
    ss_res = np.sum(residuals ** 2)
    r2 = float(1.0 - (ss_res / (ss_tot + 1e-9))) if ss_tot > 1e-9 else 1.0
    
    lower_bounds = loo_preds_display - 1.96 * loo_stds
    upper_bounds = loo_preds_display + 1.96 * loo_stds
    coverage_mask = (y_true_display >= lower_bounds) & (y_true_display <= upper_bounds)
    picp = float(np.mean(coverage_mask) * 100.0)
    
    observation_residuals = []
    for i in range(n_samples):
        observation_residuals.append({
            "observationIndex": i + 1,
            "actual": float(y_true_display[i]),
            "predicted": float(loo_preds_display[i]),
            "stdDev": float(loo_stds[i]),
            "residual": float(residuals[i]),
            "inConfidenceInterval": bool(coverage_mask[i])
        })
        
    return {
        "status": "success",
        "nSamples": n_samples,
        "method": "exact leave-one-out with hyperparameters fitted on all completed trials",
        "metrics": {
            "mae": float(mae),
            "rmse": float(rmse),
            "r2Score": float(r2),
            "picpCoverage": float(picp)
        },
        "observations": observation_residuals
    }


def _closed_form_loo(X: np.ndarray, y: np.ndarray, alpha) -> Tuple[np.ndarray, np.ndarray]:
    """Exact leave-one-out predictions from a single GP fit.

    For a GP with fixed hyperparameters and training covariance K (noise
    included), the prediction for point i from the other n-1 points is
    (Rasmussen & Williams 2006, eq. 5.12):

        mean_i = y_i - [K^-1 y]_i / [K^-1]_ii
        var_i  = 1 / [K^-1]_ii

    This replaces n separate refits (each with its own hyperparameter search)
    with one fit plus one matrix inverse. Hyperparameters and input/output
    scaling come from the full dataset, the standard fixed-hyperparameter LOO.
    var_i is the variance of a new noisy observation; any fixed per-sample
    alpha is removed so the interval matches GaussianProcessModel.predict.
    """
    gp = GaussianProcessModel(alpha=alpha)
    gp.fit(X, y)
    reg = gp.gp
    X_scaled = gp.scaler_X.transform(X)

    alpha_vec = np.broadcast_to(np.asarray(reg.alpha, dtype=float), (len(y),)).astype(float)
    K = reg.kernel_(X_scaled) + np.diag(alpha_vec)

    y_arr = np.asarray(y, dtype=float)
    # Same target normalisation as GaussianProcessRegressor(normalize_y=True)
    y_mean = float(np.mean(y_arr))
    y_std = float(np.std(y_arr))
    if y_std == 0.0:
        y_std = 1.0
    y_norm = (y_arr - y_mean) / y_std

    L = cholesky(K, lower=True)
    K_inv = cho_solve((L, True), np.eye(len(y_arr)))
    K_inv_diag = np.diag(K_inv)

    mean_norm = y_norm - (K_inv @ y_norm) / K_inv_diag
    var_norm = np.clip(1.0 / K_inv_diag - alpha_vec, 1e-12, None)

    return mean_norm * y_std + y_mean, np.sqrt(var_norm) * y_std
