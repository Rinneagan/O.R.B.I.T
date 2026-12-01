"""Reproducible scientific benchmark suite to measure real algorithmic progress in O.R.B.I.T."""

import sys
import time
from pathlib import Path
import numpy as np

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from src.models.gp import GaussianProcessModel
from src.desktop import service


def benchmark_ard_vs_isotropic() -> None:
    """
    Benchmark #1: 5D function where only x0 and x1 affect the output,
    while x2, x3, x4 are irrelevant noise/nuisance lab parameters.
    Measures held-out RMSE, R^2, and whether ARD identifies x0/x1 as dominant.
    """
    rng = np.random.default_rng(42)
    X_train = rng.uniform(0.0, 1.0, size=(30, 5))
    X_test = rng.uniform(0.0, 1.0, size=(200, 5))

    def true_fn(X: np.ndarray) -> np.ndarray:
        return 80.0 - 40.0 * (X[:, 0] - 0.65) ** 2 - 30.0 * (X[:, 1] - 0.35) ** 2 + 10.0 * np.sin(6.0 * X[:, 0])

    y_train = true_fn(X_train) + rng.normal(0.0, 0.8, size=len(X_train))
    y_test = true_fn(X_test)

    config_path = str(BACKEND_DIR / "configs" / "milestone2.yaml")
    iso_gp = GaussianProcessModel(config_path=config_path, ard=False)
    iso_gp.fit(X_train, y_train)
    pred_iso = iso_gp.predict(X_test, return_std=False)

    ard_gp = GaussianProcessModel(config_path=config_path, ard=True)
    ard_gp.fit(X_train, y_train)
    pred_ard = ard_gp.predict(X_test, return_std=False)

    def _metrics(y_true: np.ndarray, y_pred: np.ndarray):
        rmse = float(np.sqrt(np.mean((y_true - y_pred) ** 2)))
        ss_res = float(np.sum((y_true - y_pred) ** 2))
        ss_tot = float(np.sum((y_true - np.mean(y_true)) ** 2))
        r2 = 1.0 - ss_res / ss_tot
        return rmse, r2

    rmse_iso, r2_iso = _metrics(y_test, pred_iso)
    rmse_ard, r2_ard = _metrics(y_test, pred_ard)
    sens = ard_gp.get_feature_sensitivities()

    print("=== Benchmark #1: Isotropic GP vs. ARD GP (5D, 2 Active + 3 Dummy) ===")
    print(f"Isotropic GP -> Test RMSE: {rmse_iso:.3f}, R^2: {r2_iso:.4f}")
    print(f"ARD GP       -> Test RMSE: {rmse_ard:.3f}, R^2: {r2_ard:.4f}")
    print(f"ARD Parameter Importance (x0..x4): {[round(float(s) * 100, 1) for s in sens]} %")
    print(f"Active (x0+x1) share: {(sens[0] + sens[1]) * 100:.1f}% vs Dummy (x2+x3+x4): {(sens[2] + sens[3] + sens[4]) * 100:.1f}%")


def benchmark_high_dim_qmc_lbfgs() -> None:
    """
    Benchmark #2: High-Dimensional Acquisition Optimization (2D, 4D, 8D).
    Previously 40^d meshgrid froze/exploded at d >= 4 (40^4 = 2.56M, 40^8 = 6.5e12).
    Measures per-step recommendation latency and optimization quality in 2D, 4D, and 8D.
    """
    print("\n=== Benchmark #2: High-Dimensional QMC + L-BFGS-B Optimization ===")
    for dim in (2, 4, 8):
        temp_name = f"temp_bench_dim{dim}"
        temp_file = f"{temp_name}.yaml"
        params = [{"name": f"x{i}", "type": "continuous", "bounds": [0.0, 1.0]} for i in range(dim)]
        try:
            service.create_protocol(
                name=temp_name,
                parameters=params,
                objective={"name": "Response", "direction": "maximize"},
            )
            rng = np.random.default_rng(42)
            # Plant 5 initial observations around a hidden optimum at x_i = 0.7
            for _ in range(5):
                x = rng.uniform(0.0, 1.0, size=dim)
                y = 100.0 - 50.0 * float(np.mean((x - 0.7) ** 2))
                row = {f"x{i}": float(x[i]) for i in range(dim)}
                row["Response"] = y
                row["Status"] = "Completed"
                service.log_experiment(temp_file, row)

            t0 = time.perf_counter()
            rec = service.get_recommendation(temp_file, batch_size=1)
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            cand = rec["recommendation"]
            true_y = 100.0 - 50.0 * float(np.mean([(cand[f"x{i}"] - 0.7) ** 2 for i in range(dim)]))
            print(f"{dim}D Protocol -> Recommendation in {elapsed_ms:6.1f} ms | True Value at Rec: {true_y:.2f}/100.0")
        finally:
            try:
                service.delete_protocol(temp_file)
            except Exception:
                pass


if __name__ == "__main__":
    benchmark_ard_vs_isotropic()
    benchmark_high_dim_qmc_lbfgs()
