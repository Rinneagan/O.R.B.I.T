import numpy as np
from typing import List, Tuple, Dict, Any

def find_pareto_frontier(Y: np.ndarray, directions: List[str]) -> Tuple[np.ndarray, List[int]]:
    if len(Y) == 0:
        return np.array([], dtype=bool), []
        
    Y_norm = Y.copy().astype(float)
    if Y_norm.ndim == 1:
        Y_norm = Y_norm.reshape(-1, 1)
        
    for i, dir_str in enumerate(directions):
        if dir_str.lower() == 'minimize':
            Y_norm[:, i] = -Y_norm[:, i]
            
    n_points = len(Y_norm)
    is_pareto = np.ones(n_points, dtype=bool)
    
    for i in range(n_points):
        for j in range(n_points):
            if i != j and is_pareto[j]:
                if np.all(Y_norm[j] >= Y_norm[i]) and np.any(Y_norm[j] > Y_norm[i]):
                    is_pareto[i] = False
                    break
                    
    pareto_indices = np.where(is_pareto)[0].tolist()
    return is_pareto, pareto_indices
