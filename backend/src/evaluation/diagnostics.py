import numpy as np
from typing import Dict, Any, List
from src.models.gp import GaussianProcessModel

def compute_gp_diagnostics(X: np.ndarray, y: np.ndarray, alpha: float = 1e-6, direction: str = 'maximize') -> Dict[str, Any]:
    n_samples = len(X)
    if n_samples < 2:
        return {
            "status": "insufficient_data",
            "message": "At least 2 completed experiments are required for diagnostics."
        }
        
    loo_preds = []
    loo_stds = []
    
    if n_samples >= 3:
        for i in range(n_samples):
            mask = np.ones(n_samples, dtype=bool)
            mask[i] = False
            
            X_train, y_train = X[mask], y[mask]
            X_val, y_val = X[i:i+1], y[i:i+1]
            
            gp = GaussianProcessModel(alpha=alpha)
            gp.fit(X_train, y_train)
            
            mean, std = gp.predict(X_val, return_std=True)
            loo_preds.append(float(mean[0]))
            loo_stds.append(float(std[0]))
    else:
        gp = GaussianProcessModel(alpha=alpha)
        gp.fit(X, y)
        mean, std = gp.predict(X, return_std=True)
        loo_preds = mean.tolist()
        loo_stds = std.tolist()
        
    loo_preds = np.array(loo_preds)
    loo_stds = np.array(loo_stds)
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
        "metrics": {
            "mae": float(mae),
            "rmse": float(rmse),
            "r2Score": float(r2),
            "picpCoverage": float(picp)
        },
        "observations": observation_residuals
    }
