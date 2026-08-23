import numpy as np
from abc import ABC, abstractmethod
from typing import Tuple, Dict

class ObjectiveFunction(ABC):
    """
    Base class for synthetic objective functions.
    By default, we frame the problem as MAXIMIZATION of turbidity removal efficiency.
    Standard benchmarks are usually MINIMIZATION problems, so they will be inverted.
    """
    def __init__(self, bounds: Dict[str, Tuple[float, float]], noise_std: float = 0.0, seed: int | None = None):
        """
        Args:
            bounds: Dictionary of variable bounds, e.g., {'ph': (4.0, 9.0), 'dosage': (20.0, 150.0)}
            noise_std: Standard deviation of Gaussian noise to add to the evaluation
            seed: Random seed for noise generation
        """
        self.bounds = bounds
        self.noise_std = noise_std
        self.rng = np.random.default_rng(seed)

    def _add_noise(self, value: float) -> float:
        """Adds Gaussian noise to a value."""
        if self.noise_std > 0:
            return value + self.rng.normal(0, self.noise_std)
        return value

    @abstractmethod
    def evaluate(self, x: np.ndarray) -> float:
        """
        Evaluate the objective function at x.
        Args:
            x: 1D numpy array of shape (d,) representing the input variables
        Returns:
            Observed response (e.g., turbidity removal %)
        """
        pass

    def __call__(self, x: np.ndarray) -> float:
        return self.evaluate(x)


def scale_to_native(x: np.ndarray, current_bounds: Tuple[Tuple[float, float], ...], native_bounds: Tuple[Tuple[float, float], ...]) -> np.ndarray:
    """
    Scales a point from the current experimental bounds to the native benchmark bounds.
    
    Args:
        x: 1D numpy array in current bounds
        current_bounds: Tuple of (min, max) pairs for each dimension
        native_bounds: Tuple of (min, max) pairs in the benchmark's native space
        
    Returns:
        1D numpy array scaled to the native bounds
    """
    out = np.zeros_like(x, dtype=float)
    for i in range(len(x)):
        cb = current_bounds[i]
        nb = native_bounds[i]
        # Normalize to [0, 1]
        x_norm = (x[i] - cb[0]) / (cb[1] - cb[0])
        # Scale to native
        out[i] = nb[0] + x_norm * (nb[1] - nb[0])
    return out


class BraninObjective(ObjectiveFunction):
    """
    Branin function (adapted for maximization).
    Native domain: x1 in [-5, 10], x2 in [0, 15]
    Has three global optima.
    """
    NATIVE_BOUNDS = ((-5.0, 10.0), (0.0, 15.0))
    
    def evaluate(self, x: np.ndarray) -> float:
        # Unpack testbed-specific keys into an ordered tuple
        current_bounds = (self.bounds['ph'], self.bounds['dosage'])
        x_nat = scale_to_native(x, current_bounds, self.NATIVE_BOUNDS)
        x1, x2 = x_nat[0], x_nat[1]
        
        a = 1.0
        b = 5.1 / (4.0 * np.pi**2)
        c = 5.0 / np.pi
        r = 6.0
        s = 10.0
        t = 1.0 / (8.0 * np.pi)
        
        val = a * (x2 - b * x1**2 + c * x1 - r)**2 + s * (1 - t) * np.cos(x1) + s
        
        # Rescaled for maximization; range is not bounded to a fixed interval
        y = 100.0 - (val / 3.0)
        
        return self._add_noise(y)


class SixHumpCamelObjective(ObjectiveFunction):
    """
    Six-Hump Camel function (adapted for maximization).
    Native domain: x1 in [-3, 3], x2 in [-2, 2]
    Has two global optima and four local optima.
    """
    NATIVE_BOUNDS = ((-3.0, 3.0), (-2.0, 2.0))
    
    def evaluate(self, x: np.ndarray) -> float:
        # Unpack testbed-specific keys into an ordered tuple
        current_bounds = (self.bounds['ph'], self.bounds['dosage'])
        x_nat = scale_to_native(x, current_bounds, self.NATIVE_BOUNDS)
        x1, x2 = x_nat[0], x_nat[1]
        
        term1 = (4 - 2.1 * x1**2 + (x1**4)/3) * x1**2
        term2 = x1 * x2
        term3 = (-4 + 4 * x2**2) * x2**2
        
        val = term1 + term2 + term3
        
        # Rescaled for maximization; range is not bounded to a fixed interval
        y = 100.0 - (val + 1.0316) * 2.0
        
        return self._add_noise(y)


class CustomSmoothObjective(ObjectiveFunction):
    """
    Plausible turbidity removal surface (broad optimum around pH 7, 70 mg/L).
    """
    def evaluate(self, x: np.ndarray) -> float:
        ph, dosage = x[0], x[1]
        
        # Optimal parameters
        opt_ph = 7.0
        opt_dos = 70.0
        
        # Gaussian-like decay from the optimal point
        ph_term = -((ph - opt_ph) ** 2) / 4.0
        dos_term = -((dosage - opt_dos) ** 2) / 2500.0
        
        # Max efficiency 95%
        y = 95.0 * np.exp(ph_term + dos_term)
        
        # Add baseline
        y = max(10.0, y)
        
        return self._add_noise(y)


class CustomSharpObjective(ObjectiveFunction):
    """
    Higher sensitivity/sharper drop-off when deviating from optimal pH to test the algorithm's exploitation capabilities.
    """
    def evaluate(self, x: np.ndarray) -> float:
        ph, dosage = x[0], x[1]
        
        opt_ph = 6.8
        opt_dos = 85.0
        
        # Sharper decay for pH, asymmetric for dosage (overdosing penalizes less than underdosing)
        ph_term = -((ph - opt_ph) ** 2) / 0.5  # Very sharp in pH
        
        if dosage < opt_dos:
            dos_term = -((dosage - opt_dos) ** 2) / 500.0  # Sharp drop below optimum
        else:
            dos_term = -((dosage - opt_dos) ** 2) / 4000.0 # Slow drop above optimum
            
        # Max efficiency 98%
        y = 98.0 * np.exp(ph_term + dos_term)
        
        y = max(5.0, y)
        
        return self._add_noise(y)
