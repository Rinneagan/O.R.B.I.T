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
    def __init__(self, config_path: str = "configs/milestone2.yaml", alpha=None, ard: bool = True):
        with open(config_path, "r") as f:
            self.config = yaml.safe_load(f)["gp_model"]

        self.ard = ard
        self.alpha_arg = alpha
        self.k_conf = self.config["kernel"]
        self.scaler_X = MinMaxScaler()
        self.is_fitted = False
        self.gp = self._build_gpr(n_features=1)

    def _build_gpr(self, n_features: int) -> GaussianProcessRegressor:
        k_conf = self.k_conf
        constant_kernel = ConstantKernel(
            constant_value=float(k_conf["constant_value"]),
            constant_value_bounds=(float(k_conf["constant_value_bounds"][0]), float(k_conf["constant_value_bounds"][1])),
        )
        base_ls = float(k_conf["length_scale"])
        ls_init = np.full(n_features, base_ls, dtype=float) if (self.ard and n_features > 1) else base_ls
        matern_kernel = Matern(
            length_scale=ls_init,
            length_scale_bounds=(float(k_conf["length_scale_bounds"][0]), float(k_conf["length_scale_bounds"][1])),
            nu=float(k_conf["nu"]),
        )
        white_kernel = WhiteKernel(
            noise_level=float(k_conf["noise_level"]),
            noise_level_bounds=(float(k_conf["noise_level_bounds"][0]), float(k_conf["noise_level_bounds"][1])),
        )

        kernel_base = constant_kernel * matern_kernel
        if self.alpha_arg is None:
            self.kernel = kernel_base + white_kernel
            alpha_val = 1e-10
        else:
            self.kernel = kernel_base
            alpha_val = self.alpha_arg

        return GaussianProcessRegressor(
            kernel=self.kernel,
            alpha=alpha_val,
            n_restarts_optimizer=self.config["n_restarts_optimizer"],
            random_state=42,
            normalize_y=True,
        )

    def fit(self, X: np.ndarray, y: np.ndarray):
        """
        Fits the GP model and optimizes hyperparameters via MLE.

        Args:
            X: Training features, shape (n_samples, n_features)
            y: Target values, shape (n_samples,)
        """
        logger.info(f"Fitting GP to {X.shape[0]} samples (ARD={self.ard}, d={X.shape[1]})...")
        self.gp = self._build_gpr(n_features=X.shape[1])
        X_scaled = self.scaler_X.fit_transform(X)  # type: ignore
        self.gp.fit(X_scaled, y)
        self.is_fitted = True
        logger.info(f"Fitted GP Kernel: {self.gp.kernel_}")

    def get_length_scales(self) -> np.ndarray:
        """Extract fitted Matérn length scales (1D array of length d)."""
        if not self.is_fitted:
            raise ValueError("GP model must be fitted first.")
        kernel = self.gp.kernel_
        # Handle both (Constant * Matern) + WhiteKernel and (Constant * Matern)
        prod_kernel = kernel.k1 if hasattr(kernel, "k1") and hasattr(kernel, "k2") and isinstance(kernel.k2, WhiteKernel) else kernel
        matern = prod_kernel.k2 if hasattr(prod_kernel, "k2") else prod_kernel
        ls = np.atleast_1d(np.asarray(matern.length_scale, dtype=float))
        n_feat = self.scaler_X.n_features_in_
        if ls.size == 1 and n_feat > 1:
            ls = np.full(n_feat, float(ls[0]))
        return ls

    def get_feature_sensitivities(self) -> np.ndarray:
        """Return normalized inverse length-scale importance scores summing to 1.0."""
        ls = self.get_length_scales()
        inv = 1.0 / np.clip(ls, 1e-6, None)
        return inv / np.sum(inv)
        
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
