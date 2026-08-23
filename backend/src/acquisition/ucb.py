import numpy as np

class UpperConfidenceBound:
    """
    Upper Confidence Bound (UCB) acquisition function for maximization.
    """
    def __init__(self, kappa: float = 2.5):
        """
        Args:
            kappa: Exploration parameter. Higher values encourage exploration.
        """
        self.kappa = float(kappa)

    def __call__(self, X: np.ndarray, gp, y_best: float = 0.0) -> np.ndarray:
        """
        Calculates the Upper Confidence Bound at points X.
        
        Args:
            X: Points to evaluate, shape (n_samples, n_features)
            gp: Fitted GaussianProcessModel
            y_best: Best observed target value so far (unused by UCB, kept for API compatibility)
            
        Returns:
            UCB values, shape (n_samples,)
        """
        mu, std = gp.predict(X, return_std=True)
        return mu + self.kappa * std
