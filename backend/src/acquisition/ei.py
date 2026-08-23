import numpy as np
from scipy.stats import norm

class ExpectedImprovement:
    """
    Expected Improvement (EI) acquisition function for maximization.
    """
    def __init__(self, xi: float = 0.01):
        """
        Args:
            xi: Exploration parameter. Higher values encourage exploration.
        """
        self.xi = xi

    def __call__(self, X: np.ndarray, gp, y_best: float) -> np.ndarray:
        """
        Calculates the Expected Improvement at points X.
        
        Args:
            X: Points to evaluate, shape (n_samples, n_features)
            gp: Fitted GaussianProcessModel
            y_best: Best observed target value so far
            
        Returns:
            EI values, shape (n_samples,)
        """
        mu, std = gp.predict(X, return_std=True)
        ei = np.zeros_like(mu)
        mask = std > 1e-12
        if np.any(mask):
            diff = mu[mask] - y_best - self.xi
            Z = diff / std[mask]
            ei[mask] = diff * norm.cdf(Z) + std[mask] * norm.pdf(Z)
            
        if np.any(~mask):
            ei[~mask] = np.maximum(0.0, mu[~mask] - y_best - self.xi)
            
        return ei
