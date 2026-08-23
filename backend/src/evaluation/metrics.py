import numpy as np

def simple_regret(y_history: np.ndarray, y_true_opt: float) -> np.ndarray:
    """
    Calculates the Simple Regret at each step.
    Simple Regret is the difference between the true optimum and the BEST observation SO FAR.
    
    Args:
        y_history: 1D array of observed targets
        y_true_opt: The true global maximum of the objective function
        
    Returns:
        1D array of simple regret values for each step
    """
    best_so_far = np.maximum.accumulate(y_history)
    return y_true_opt - best_so_far

def cumulative_regret(y_history: np.ndarray, y_true_opt: float) -> np.ndarray:
    """
    Calculates the Cumulative Regret at each step.
    Cumulative Regret is the running sum of the difference between the true optimum 
    and the ACTUALLY OBSERVED value at each step.
    
    Args:
        y_history: 1D array of observed targets
        y_true_opt: The true global maximum of the objective function
        
    Returns:
        1D array of cumulative regret values for each step
    """
    instant_regret = y_true_opt - y_history
    return np.cumsum(instant_regret)
