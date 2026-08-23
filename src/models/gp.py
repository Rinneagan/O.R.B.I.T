import yaml
from pathlib import Path
import numpy as np
from sklearn.gaussian_process import GaussianProcessRegressor
from sklearn.gaussian_process.kernels import Matern, ConstantKernel, WhiteKernel
from sklearn.preprocessing import MinMaxScaler
import logging

logger = logging.getLogger(__name__)

class GaussianProcessModel:
    """
    Wrapper around scikit-learn's GaussianProcessRegressor tailored for ORBIT.
    Configured with a composite kernel: ConstantKernel * Matern(nu=2.5) + WhiteKernel
    to handle physical/chemical processes with experimental noise.
    """
    def __init__(self, config_path: str = "configs/milestone2.yaml", alpha=None):
        with open(config_path, "r") as f:
            self.config = yaml.safe_load(f)["gp_model"]
            
        k_conf = self.config["kernel"]
        
        # Build composite kernel, ensuring float type for bounds parsed from YAML
        constant_kernel = ConstantKernel(
            constant_value=float(k_conf["constant_value"]),
            constant_value_bounds=(float(k_conf["constant_value_bounds"][0]), float(k_conf["constant_value_bounds"][1]))
        )
        matern_kernel = Matern(
            length_scale=float(k_conf["length_scale"]),
            length_scale_bounds=(float(k_conf["length_scale_bounds"][0]), float(k_conf["length_scale_bounds"][1])),
            nu=float(k_conf["nu"])
        )
        white_kernel = WhiteKernel(
            noise_level=float(k_conf["noise_level"]),
            noise_level_bounds=(float(k_conf["noise_level_bounds"][0]), float(k_conf["noise_level_bounds"][1]))
        )
        
        kernel_base = constant_kernel * matern_kernel
        
        if alpha is None:
            self.kernel = kernel_base + white_kernel
            alpha_val = 1e-10
        else:
            self.kernel = kernel_base
            alpha_val = alpha
        
        self.gp = GaussianProcessRegressor(
            kernel=self.kernel,
            alpha=alpha_val,
            n_restarts_optimizer=self.config["n_restarts_optimizer"],
            random_state=42,
            normalize_y=True # Important for stabilizing optimization when y scale varies
        )
        
        self.scaler_X = MinMaxScaler()
        self.is_fitted = False
        
    def fit(self, X: np.ndarray, y: np.ndarray):
        """
        Fits the GP model and optimizes hyperparameters via MLE.
        
        Args:
            X: Training features, shape (n_samples, n_features)
            y: Target values, shape (n_samples,)
        """
        logger.info(f"Fitting GP to {X.shape[0]} samples...")
        X_scaled = self.scaler_X.fit_transform(X)  # type: ignore
        self.gp.fit(X_scaled, y)
        self.is_fitted = True
        logger.info(f"Fitted GP Kernel: {self.gp.kernel_}")
        
    def predict(self, X: np.ndarray, return_std: bool = True):
        """
        Predicts mean and optionally standard deviation.
        
        Args:
            X: Features to predict, shape (n_samples, n_features)
            return_std: If True, returns (mean, std). If False, returns mean.
            
        Returns:
            np.ndarray or Tuple[np.ndarray, np.ndarray]
        """
        if not self.is_fitted:
            raise ValueError("GP model must be fitted before predicting.")
        
        X_scaled = self.scaler_X.transform(X)  # type: ignore
        return self.gp.predict(X_scaled, return_std=return_std)
