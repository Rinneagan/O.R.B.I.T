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
        
        # Ensure std is strictly positive to avoid division by zero
        # If std is 0, EI should be 0 unless mu - y_best - xi > 0
        with np.errstate(divide='ignore'):
            Z = (mu - y_best - self.xi) / std
            ei = (mu - y_best - self.xi) * norm.cdf(Z) + std * norm.pdf(Z)
            
            # Handle cases where std == 0
            ei[std == 0.0] = np.maximum(0.0, mu[std == 0.0] - y_best - self.xi)
            
        return ei
