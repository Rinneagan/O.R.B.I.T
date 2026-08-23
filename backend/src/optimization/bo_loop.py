import numpy as np
import pandas as pd
from pathlib import Path
from scipy.stats import qmc
import logging
from typing import Tuple, Callable

from src.models.gp import GaussianProcessModel
from src.acquisition.ei import ExpectedImprovement
from src.optimization.acq_optimizer import optimize_acquisition

logger = logging.getLogger(__name__)

class BayesianOptimizer:
    def __init__(self, objective_func: Callable, bounds: Tuple[Tuple[float, float], ...], config: dict):
        self.objective_func = objective_func
        self.bounds = bounds
        
        # M4 settings
        bo_config = config["bo_loop"]
        self.n_initial = bo_config["n_initial_samples"]
        self.n_iters = bo_config["n_bo_iterations"]
        self.seed = bo_config.get("random_seed", 42)
        
        # Output paths
        self.history_file = Path(bo_config.get("history_file", "results/data/bo_history.csv"))
        self.history_file.parent.mkdir(parents=True, exist_ok=True)
        
        # Early Stopping Settings
        es_config = bo_config.get("early_stopping", {})
        self.early_stopping_enabled = es_config.get("enabled", False)
        self.patience = es_config.get("patience", 3)
        self.tolerance = es_config.get("tolerance", 0.1)
        
        # Underlying Models
        self.gp = GaussianProcessModel() # Uses M2 config internally by default
        acq_config = config.get("acquisition", {})
        acq_type = acq_config.get("type", "expected_improvement")
        if acq_type == "upper_confidence_bound":
            from src.acquisition.ucb import UpperConfidenceBound
            self.acq_func = UpperConfidenceBound(kappa=acq_config.get("kappa", 2.5))
        else:
            self.acq_func = ExpectedImprovement(xi=acq_config.get("xi", 0.01))
            
        self.acq_res = config.get("optimization", {}).get("grid_resolution", 100)
        
        self.X_hist = []
        self.y_hist = []
        
    def _generate_initial_samples(self) -> np.ndarray:
        """Generates initial samples using Latin Hypercube Sampling."""
        sampler = qmc.LatinHypercube(d=len(self.bounds), seed=self.seed)
        sample_norm = sampler.random(n=self.n_initial)
        
        # Scale to bounds
        X = np.zeros_like(sample_norm)
        for i, (b_min, b_max) in enumerate(self.bounds):
            X[:, i] = b_min + sample_norm[:, i] * (b_max - b_min)
            
        return X
        
    def _save_history(self):
        """Persists trial history to a CSV file."""
        df = pd.DataFrame(np.array(self.X_hist), columns=[f"x{i}" for i in range(len(self.bounds))])
        df["y"] = self.y_hist
        df.to_csv(self.history_file, index=False)
        
    def run(self):
        """Executes the full Bayesian Optimization loop."""
        logger.info(f"Starting BO Loop: {self.n_initial} initial samples, {self.n_iters} BO iterations.")
        
        # 1. Initial Sampling
        X_init = self._generate_initial_samples()
        for x in X_init:
            y = self.objective_func(x)
            self.X_hist.append(x)
            self.y_hist.append(y)
            
        self._save_history()
        
        # 2. BO Iterations
        for i in range(self.n_iters):
            logger.info(f"--- BO Iteration {i+1}/{self.n_iters} ---")
            X_train = np.array(self.X_hist)
            y_train = np.array(self.y_hist)
            
            # Fit surrogate
            self.gp.fit(X_train, y_train)
            
            # Find next point
            y_best = np.max(y_train)
            next_x = optimize_acquisition(self.acq_func, self.gp, y_best, self.bounds, resolution=self.acq_res)
            
            # Evaluate objective
            next_y = self.objective_func(next_x)
            
            # Update history
            self.X_hist.append(next_x)
            self.y_hist.append(next_y)
            self._save_history()
            
            best_so_far = np.max(self.y_hist)
            logger.info(f"Evaluated x={next_x}, got y={next_y:.4f}. Best so far: {best_so_far:.4f}")
            
            # Early Stopping Check
            if self.early_stopping_enabled and len(self.y_hist) >= self.n_initial + self.patience:
                # Look at the best observed value before the window
                best_before_window = np.max(self.y_hist[:-self.patience])
                # Best observed value in the current window
                best_in_window = np.max(self.y_hist[-self.patience:])
                
                if (best_in_window - best_before_window) <= self.tolerance:
                    logger.info(f"Early stopping triggered at iteration {i+1}. "
                                f"No improvement > {self.tolerance} over {self.patience} steps.")
                    break
            
        return np.array(self.X_hist), np.array(self.y_hist)
