import numpy as np
from typing import Tuple, List

def optimize_acquisition(acq_func, gp, y_best: float, bounds: Tuple[Tuple[float, float], ...], resolution: int = 100) -> np.ndarray:
    """
    Optimizes the acquisition function using a dense grid search.
    
    Args:
        acq_func: Callable acquisition function (e.g., ExpectedImprovement instance)
        gp: Fitted GaussianProcessModel
        y_best: Best observed value so far
        bounds: Tuple of (min, max) bounds for each dimension
        resolution: Number of grid points per dimension
        
    Returns:
        The point X (shape: (n_features,)) that maximizes the acquisition function.
    """
    n_dims = len(bounds)
    if n_dims != 2:
        raise ValueError("Grid search optimizer currently strictly supports 2D bounds.")
        
    # Generate 1D grids for each dimension
    grids = [np.linspace(b[0], b[1], resolution) for b in bounds]
    
    # Create 2D meshgrid
    mesh = np.meshgrid(*grids)
    
    # Flatten into (N, 2) array of points
    X_grid = np.c_[mesh[0].ravel(), mesh[1].ravel()]
    
    # Evaluate acquisition function
    acq_values = acq_func(X_grid, gp, y_best)
    
    # Find the maximum
    max_idx = np.argmax(acq_values)
    
    return X_grid[max_idx]
