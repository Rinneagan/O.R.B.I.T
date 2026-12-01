import yaml
from pathlib import Path
import numpy as np
from sklearn.gaussian_process import GaussianProcessRegressor
from sklearn.gaussian_process.kernels import Matern, ConstantKernel, WhiteKernel
from sklearn.preprocessing import MinMaxScaler
import copy
import hashlib
import logging
from collections import OrderedDict
from typing import Optional

logger = logging.getLogger(__name__)

# Built-in GP settings, so the app never depends on a config file being present
# (the packaged release ships only study protocols). Matches the values the
# research configs (configs/milestone2.yaml, milestone5.yaml) have always used.
DEFAULT_GP_CONFIG = {
    "n_restarts_optimizer": 10,
    "kernel": {
        "constant_value": 1.0,
        "constant_value_bounds": [1e-3, 1e3],
        "length_scale": 1.0,
        "length_scale_bounds": [1e-2, 1e2],
        "noise_level": 1.0,
        "noise_level_bounds": [1e-5, 1e1],
        "nu": 2.5,
    },
}

# Above this many trials, hyperparameters are first tuned (with restarts) on a
# fixed random sample, then refined with a single optimiser pass on all trials.
# Each likelihood evaluation costs O(n^3), so the restarts run on the cheap
# sample and only one pass pays the full-data cost.
HYPERPARAM_FIT_MAX_SAMPLES = 200

# Fitted kernels keyed by a hash of the training data and model settings.
# Tuning is deterministic (fixed random_state), so reusing a cached kernel for
# identical data gives exactly the same model without re-running the optimiser.
_KERNEL_CACHE: "OrderedDict[str, object]" = OrderedDict()
_KERNEL_CACHE_SIZE = 32

class GaussianProcessModel:
    """
    Wrapper around scikit-learn's GaussianProcessRegressor tailored for ORBIT.
    Configured with a composite kernel: ConstantKernel * Matern(nu=2.5) + WhiteKernel
    to handle physical/chemical processes with experimental noise.
    """
    def __init__(
        self,
        config_path: Optional[str] = None,
        alpha=None,
        ard: bool = True,
        n_restarts: Optional[int] = None,
    ):
        if config_path is None:
            self.config = copy.deepcopy(DEFAULT_GP_CONFIG)
        else:
            with open(config_path, "r") as f:
                self.config = yaml.safe_load(f)["gp_model"]

        self.ard = ard
        self.alpha_arg = alpha
        # None = scale restarts with data size (see restarts_for); an int forces a count.
        self.n_restarts = n_restarts
        self.k_conf = self.config["kernel"]
        self.scaler_X = MinMaxScaler()
        self.is_fitted = False
        self.gp = self._build_gpr(n_features=1)

    def restarts_for(self, n_samples: int) -> int:
        """Hyperparameter optimizer restarts for a dataset of n_samples.

        Restarts guard against poor local optima, which matter most with little
        data. Each restart costs a full O(n^3) optimisation, so larger datasets
        use fewer: the likelihood surface is better determined there anyway.
        """
        if self.n_restarts is not None:
            return int(self.n_restarts)
        configured = int(self.config["n_restarts_optimizer"])
        if n_samples <= 50:
            return configured
        if n_samples <= 150:
            return min(configured, 3)
        return min(configured, 1)

    def _build_gpr(self, n_features: int, n_samples: int = 0) -> GaussianProcessRegressor:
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
            n_restarts_optimizer=self.restarts_for(n_samples),
            random_state=42,
            normalize_y=True,
        )

    def fit(self, X: np.ndarray, y: np.ndarray, kernel=None, alpha=None):
        """
        Fits the GP model and optimizes hyperparameters via MLE.

        Args:
            X: Training features, shape (n_samples, n_features)
            y: Target values, shape (n_samples,)
            kernel: Optional already-fitted kernel (e.g. another model's
                ``gp.kernel_``). When given, its hyperparameters are kept as-is
                and only the posterior is recomputed, which is far cheaper.
            alpha: Optional per-sample noise overriding the constructor's alpha,
                e.g. when the training set grows during batch selection.
        """
        logger.info(f"Fitting GP to {X.shape[0]} samples (ARD={self.ard}, d={X.shape[1]})...")
        if alpha is not None:
            self.alpha_arg = alpha
        X_scaled = self.scaler_X.fit_transform(X)  # type: ignore

        if kernel is None:
            cache_key = self._cache_key(X, y)
            kernel = _KERNEL_CACHE.get(cache_key)
            if kernel is None:
                kernel = self._tune_kernel(X_scaled, np.asarray(y, dtype=float))
                _KERNEL_CACHE[cache_key] = kernel
                while len(_KERNEL_CACHE) > _KERNEL_CACHE_SIZE:
                    _KERNEL_CACHE.popitem(last=False)
            else:
                _KERNEL_CACHE.move_to_end(cache_key)

        self.gp = self._build_gpr(n_features=X.shape[1], n_samples=X.shape[0])
        self.gp.set_params(kernel=kernel, optimizer=None, n_restarts_optimizer=0)
        self.gp.fit(X_scaled, y)
        self.is_fitted = True
        logger.info(f"Fitted GP Kernel: {self.gp.kernel_}")

    def _cache_key(self, X: np.ndarray, y: np.ndarray) -> str:
        h = hashlib.sha256()
        for arr in (X, y, self.alpha_arg if self.alpha_arg is not None else np.array([])):
            arr = np.ascontiguousarray(np.asarray(arr, dtype=float))
            h.update(str(arr.shape).encode())
            h.update(arr.tobytes())
        h.update(repr((self.ard, self.n_restarts, sorted(self.k_conf.items()),
                       self.config["n_restarts_optimizer"])).encode())
        return h.hexdigest()

    def _tune_kernel(self, X_scaled: np.ndarray, y: np.ndarray):
        """Optimise kernel hyperparameters, on a fixed sample for large datasets."""
        n = len(y)
        idx = np.arange(n)
        if n > HYPERPARAM_FIT_MAX_SAMPLES:
            idx = np.sort(np.random.default_rng(42).choice(n, HYPERPARAM_FIT_MAX_SAMPLES, replace=False))
        saved_alpha = self.alpha_arg
        if saved_alpha is not None and np.ndim(saved_alpha) > 0:
            self.alpha_arg = np.asarray(saved_alpha, dtype=float)[idx]
        try:
            tuner = self._build_gpr(n_features=X_scaled.shape[1], n_samples=len(idx))
            tuner.fit(X_scaled[idx], y[idx])
        finally:
            self.alpha_arg = saved_alpha
        if len(idx) == n:
            return tuner.kernel_

        # The sample only finds a good starting point. One optimiser pass on
        # all trials from there reaches the full-data optimum (the sample's
        # own optimum can fit the full data noticeably worse).
        refiner = self._build_gpr(n_features=X_scaled.shape[1], n_samples=n)
        refiner.set_params(kernel=tuner.kernel_, n_restarts_optimizer=0)
        refiner.fit(X_scaled, y)
        return refiner.kernel_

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
