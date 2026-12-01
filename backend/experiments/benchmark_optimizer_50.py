"""Reproducible 50-case known-optimum benchmark for the desktop optimizer."""

import argparse
import csv
import json
import math
import os
import shutil
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, List, Optional, Tuple

import numpy as np
import yaml
from scipy.stats import qmc

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from src.orchestration.experiment_manager import ExperimentManager


ArrayFunction = Callable[[np.ndarray], np.ndarray]


@dataclass(frozen=True)
class FunctionFamily:
    name: str
    evaluate: ArrayFunction
    optimum: Tuple[float, float]
    optimum_value: float
    scale: Tuple[float, float]


@dataclass(frozen=True)
class BenchmarkCase:
    name: str
    family: FunctionFamily
    center: Tuple[float, float]
    angle: float
    scale_multiplier: float
    direction: str

    def loss(self, unit_x: np.ndarray) -> np.ndarray:
        points = np.asarray(unit_x, dtype=float)
        delta = points - np.asarray(self.center)
        cosine = math.cos(self.angle)
        sine = math.sin(self.angle)
        rotation = np.array([[cosine, -sine], [sine, cosine]])
        scaled = delta * np.asarray(self.family.scale) * self.scale_multiplier
        native = np.asarray(self.family.optimum) + scaled @ rotation.T
        values = self.family.evaluate(native)
        return np.maximum(np.asarray(values, dtype=float) - self.family.optimum_value, 0.0)


def _families() -> List[FunctionFamily]:
    def sphere(x: np.ndarray) -> np.ndarray:
        return np.sum(x**2, axis=-1)

    def ellipsoid(x: np.ndarray) -> np.ndarray:
        return 100.0 * x[..., 0] ** 2 + x[..., 1] ** 2

    def rosenbrock(x: np.ndarray) -> np.ndarray:
        return (1.0 - x[..., 0]) ** 2 + 100.0 * (x[..., 1] - x[..., 0] ** 2) ** 2

    def rastrigin(x: np.ndarray) -> np.ndarray:
        return 20.0 + np.sum(x**2 - 10.0 * np.cos(2.0 * np.pi * x), axis=-1)

    def ackley(x: np.ndarray) -> np.ndarray:
        mean_square = np.mean(x**2, axis=-1)
        mean_cosine = np.mean(np.cos(2.0 * np.pi * x), axis=-1)
        return (
            -20.0 * np.exp(-0.2 * np.sqrt(mean_square))
            - np.exp(mean_cosine)
            + 20.0
            + np.e
        )

    def beale(x: np.ndarray) -> np.ndarray:
        x1, x2 = x[..., 0], x[..., 1]
        return (
            (1.5 - x1 + x1 * x2) ** 2
            + (2.25 - x1 + x1 * x2**2) ** 2
            + (2.625 - x1 + x1 * x2**3) ** 2
        )

    def himmelblau(x: np.ndarray) -> np.ndarray:
        x1, x2 = x[..., 0], x[..., 1]
        return (x1**2 + x2 - 11.0) ** 2 + (x1 + x2**2 - 7.0) ** 2

    def branin(x: np.ndarray) -> np.ndarray:
        x1, x2 = x[..., 0], x[..., 1]
        a = 1.0
        b = 5.1 / (4.0 * np.pi**2)
        c = 5.0 / np.pi
        r = 6.0
        s = 10.0
        t = 1.0 / (8.0 * np.pi)
        return a * (x2 - b * x1**2 + c * x1 - r) ** 2 + s * (1.0 - t) * np.cos(x1) + s

    def six_hump_camel(x: np.ndarray) -> np.ndarray:
        x1, x2 = x[..., 0], x[..., 1]
        return (
            (4.0 - 2.1 * x1**2 + x1**4 / 3.0) * x1**2
            + x1 * x2
            + (-4.0 + 4.0 * x2**2) * x2**2
        )

    def cross_in_tray(x: np.ndarray) -> np.ndarray:
        x1, x2 = x[..., 0], x[..., 1]
        inner = np.abs(
            np.sin(x1)
            * np.sin(x2)
            * np.exp(np.abs(100.0 - np.sqrt(x1**2 + x2**2) / np.pi))
        )
        return -0.0001 * (inner + 1.0) ** 0.1

    return [
        FunctionFamily("sphere", sphere, (0.0, 0.0), 0.0, (4.0, 4.0)),
        FunctionFamily("ellipsoid", ellipsoid, (0.0, 0.0), 0.0, (3.0, 3.0)),
        FunctionFamily("rosenbrock", rosenbrock, (1.0, 1.0), 0.0, (2.5, 2.5)),
        FunctionFamily("rastrigin", rastrigin, (0.0, 0.0), 0.0, (4.0, 4.0)),
        FunctionFamily("ackley", ackley, (0.0, 0.0), 0.0, (4.0, 4.0)),
        FunctionFamily("beale", beale, (3.0, 0.5), 0.0, (3.0, 3.0)),
        FunctionFamily("himmelblau", himmelblau, (3.0, 2.0), 0.0, (4.0, 4.0)),
        FunctionFamily(
            "branin",
            branin,
            (np.pi, 2.275),
            0.39788735772973816,
            (7.5, 7.5),
        ),
        FunctionFamily(
            "six_hump_camel",
            six_hump_camel,
            (0.08984201368301331, -0.7126564032704135),
            -1.031628453489877,
            (2.5, 2.0),
        ),
        FunctionFamily(
            "cross_in_tray",
            cross_in_tray,
            (1.34940668535334, 1.349406608602084),
            -2.062611870822739,
            (3.5, 3.5),
        ),
    ]


def _locked_families() -> List[FunctionFamily]:
    def goldstein_price(x: np.ndarray) -> np.ndarray:
        x1, x2 = x[..., 0], x[..., 1]
        first = 1.0 + (x1 + x2 + 1.0) ** 2 * (
            19.0 - 14.0 * x1 + 3.0 * x1**2 - 14.0 * x2 + 6.0 * x1 * x2 + 3.0 * x2**2
        )
        second = 30.0 + (2.0 * x1 - 3.0 * x2) ** 2 * (
            18.0 - 32.0 * x1 + 12.0 * x1**2 + 48.0 * x2 - 36.0 * x1 * x2 + 27.0 * x2**2
        )
        return first * second

    def matyas(x: np.ndarray) -> np.ndarray:
        x1, x2 = x[..., 0], x[..., 1]
        return 0.26 * (x1**2 + x2**2) - 0.48 * x1 * x2

    def bohachevsky(x: np.ndarray) -> np.ndarray:
        x1, x2 = x[..., 0], x[..., 1]
        return (
            x1**2
            + 2.0 * x2**2
            - 0.3 * np.cos(3.0 * np.pi * x1)
            - 0.4 * np.cos(4.0 * np.pi * x2)
            + 0.7
        )

    return [
        FunctionFamily(
            "goldstein_price",
            goldstein_price,
            (0.0, -1.0),
            3.0,
            (1.8, 1.8),
        ),
        FunctionFamily("matyas", matyas, (0.0, 0.0), 0.0, (8.0, 8.0)),
        FunctionFamily("bohachevsky", bohachevsky, (0.0, 0.0), 0.0, (5.0, 5.0)),
    ]


def _cases_for_families(families: List[FunctionFamily]) -> List[BenchmarkCase]:
    centers = ((0.2, 0.2), (0.2, 0.8), (0.8, 0.2), (0.8, 0.8), (0.5, 0.5))
    angles = (0.0, np.pi / 6.0, np.pi / 4.0, np.pi / 3.0, np.pi / 2.0)
    multipliers = (0.7, 1.0, 1.3, 1.7, 2.0)
    cases = []
    for family in families:
        for variant, (center, angle, multiplier) in enumerate(
            zip(centers, angles, multipliers), start=1
        ):
            direction = "minimize" if variant % 2 else "maximize"
            cases.append(
                BenchmarkCase(
                    name=f"{family.name}-v{variant}",
                    family=family,
                    center=center,
                    angle=angle,
                    scale_multiplier=multiplier,
                    direction=direction,
                )
            )
    return cases


def make_benchmark_cases() -> List[BenchmarkCase]:
    return _cases_for_families(_families())


def make_locked_benchmark_cases() -> List[BenchmarkCase]:
    return _cases_for_families(_locked_families())


def _reference_scale(case: BenchmarkCase) -> float:
    """Use the largest loss on a fixed 81-by-81 normalized-domain grid."""
    axis = np.linspace(0.0, 1.0, 81)
    grid = np.stack(np.meshgrid(axis, axis), axis=-1).reshape(-1, 2)
    return max(float(np.max(case.loss(grid))), 1e-12)


def _initial_design(seed: int, n_samples: int = 5) -> np.ndarray:
    return qmc.LatinHypercube(d=2, seed=seed).random(n=n_samples)


def _run_baseline(
    case: BenchmarkCase, method: str, seed: int, total_evaluations: int
) -> dict:
    initial_samples = 5
    recommendation_budget = total_evaluations - initial_samples
    initial_points = _initial_design(seed, initial_samples)
    if method == "random":
        recommendation_points = np.random.default_rng(seed + 50_000).random(
            (recommendation_budget, 2)
        )
    elif method == "space_filling":
        recommendation_points = qmc.LatinHypercube(
            d=2, seed=seed + 50_000
        ).random(n=recommendation_budget)
    else:
        raise ValueError(f"Unknown baseline method: {method}")

    scale = _reference_scale(case)
    best_loss = min(float(case.loss(point)) for point in initial_points)
    regret_trajectory = [best_loss / scale]
    observed_points = [point.copy() for point in initial_points]
    duplicate_recommendations = 0
    started = time.perf_counter()
    for point in recommendation_points:
        if min(np.linalg.norm(point - observed) for observed in observed_points) < 0.01:
            duplicate_recommendations += 1
        observed_points.append(point.copy())
        best_loss = min(best_loss, float(case.loss(point)))
        regret_trajectory.append(best_loss / scale)

    normalized_regret = best_loss / scale
    return {
        "method": method,
        "case": case.name,
        "family": case.family.name,
        "direction": case.direction,
        "acquisition": "",
        "xi": "",
        "kappa": "",
        "noise_model": "",
        "matern_nu": "",
        "length_scale_min": "",
        "total_evaluation_budget": total_evaluations,
        "initial_samples": initial_samples,
        "seed": seed,
        "evaluations": total_evaluations,
        "recommendations": recommendation_budget,
        "best_loss": best_loss,
        "normalized_regret": normalized_regret,
        "success": normalized_regret <= 0.05,
        "duplicate_recommendations": duplicate_recommendations,
        "runtime_seconds": time.perf_counter() - started,
        "regret_trajectory": json.dumps(regret_trajectory),
    }


def _run_case(
    case: BenchmarkCase,
    seed: int,
    temp_dir: Path,
    acquisition_type: str,
    acquisition_xi: float,
    acquisition_kappa: float,
    noise_model: str,
    matern_nu: float,
    length_scale_min: float,
    total_evaluations: int,
) -> dict:
    config_name = f"bench_{case.name}_{seed}.yaml"
    config_path = temp_dir / "configs" / config_name
    protocol = {
        "experiment": {
            "name": f"bench_{case.name}_{seed}",
            "parameters": [
                {"name": "Water Temp", "type": "continuous", "bounds": [20.0, 40.0]},
                {
                    "name": "Stirring Speed",
                    "type": "continuous",
                    "bounds": [100.0, 400.0],
                },
            ],
            "objectives": [{"name": "dissolution time", "direction": case.direction}],
            "noise_model": noise_model,
            "acquisition": {
                "type": acquisition_type,
                "xi": acquisition_xi,
                "kappa": acquisition_kappa,
            },
            "cost_per_trial": 0.0,
            "hours_per_trial": 0.0,
        }
    }
    config_path.write_text(yaml.safe_dump(protocol, sort_keys=False), encoding="utf-8")
    manager = ExperimentManager(config_name)

    lower = np.array([parameter.bounds[0] for parameter in manager.spec.parameters])
    upper = np.array([parameter.bounds[1] for parameter in manager.spec.parameters])
    initial_samples = 5
    recommendation_budget = total_evaluations - initial_samples
    unit_design = _initial_design(seed, initial_samples)

    scale = _reference_scale(case)
    best_loss = float("inf")
    initial_rows = []
    for unit_x in unit_design:
        loss = float(case.loss(unit_x))
        best_loss = min(best_loss, loss)
        values = lower + unit_x * (upper - lower)
        response = loss if case.direction == "minimize" else -loss
        initial_rows.append(
            {
                "Water Temp": float(values[0]),
                "Stirring Speed": float(values[1]),
                "dissolution time": response,
                "Status": "Completed",
            }
        )
    manager.add_experiments(initial_rows)
    regret_trajectory = [best_loss / scale]

    started = time.perf_counter()
    successful_recommendations = 0
    duplicate_recommendations = 0
    observed_unit_points = [point.copy() for point in unit_design]

    for _ in range(recommendation_budget):
        recommendation = manager.get_recommendation()
        if recommendation.get("status") != "success":
            break
        values = recommendation["recommendation"]
        physical_x = np.array([values["Water Temp"], values["Stirring Speed"]])
        unit_x = (physical_x - lower) / (upper - lower)
        if min(np.linalg.norm(unit_x - point) for point in observed_unit_points) < 0.01:
            duplicate_recommendations += 1
        observed_unit_points.append(unit_x.copy())

        loss = float(case.loss(unit_x))
        best_loss = min(best_loss, loss)
        regret_trajectory.append(best_loss / scale)
        response = loss if case.direction == "minimize" else -loss
        manager.add_experiment(
            {
                "Water Temp": float(physical_x[0]),
                "Stirring Speed": float(physical_x[1]),
                "dissolution time": response,
                "Status": "Completed",
            }
        )
        successful_recommendations += 1

    normalized_regret = best_loss / scale
    return {
        "method": f"orbit-{acquisition_type}",
        "case": case.name,
        "family": case.family.name,
        "direction": case.direction,
        "acquisition": acquisition_type,
        "xi": acquisition_xi,
        "kappa": acquisition_kappa,
        "noise_model": noise_model,
        "matern_nu": matern_nu,
        "length_scale_min": length_scale_min,
        "total_evaluation_budget": total_evaluations,
        "initial_samples": initial_samples,
        "seed": seed,
        "evaluations": initial_samples + successful_recommendations,
        "recommendations": successful_recommendations,
        "best_loss": best_loss,
        "normalized_regret": normalized_regret,
        "success": normalized_regret <= 0.05,
        "duplicate_recommendations": duplicate_recommendations,
        "runtime_seconds": time.perf_counter() - started,
        "regret_trajectory": json.dumps(regret_trajectory),
    }


def _wilson_interval(successes: int, total: int) -> Tuple[float, float]:
    if total == 0:
        return 0.0, 0.0
    z = 1.96
    proportion = successes / total
    denominator = 1.0 + z**2 / total
    center = (proportion + z**2 / (2.0 * total)) / denominator
    margin = (
        z
        * math.sqrt(
            proportion * (1.0 - proportion) / total + z**2 / (4.0 * total**2)
        )
        / denominator
    )
    return center - margin, center + margin


def _family_bootstrap_interval(
    results: List[dict], resamples: int = 10_000, seed: int = 42
) -> Tuple[float, float]:
    family_rates = []
    for family in sorted({result["family"] for result in results}):
        family_results = [result for result in results if result["family"] == family]
        family_rates.append(
            float(np.mean([bool(result["success"]) for result in family_results]))
        )
    if not family_rates:
        return 0.0, 0.0
    rates = np.asarray(family_rates, dtype=float)
    rng = np.random.default_rng(seed)
    samples = rng.choice(rates, size=(resamples, len(rates)), replace=True).mean(axis=1)
    lower, upper = np.quantile(samples, [0.025, 0.975])
    return float(lower), float(upper)


def run_benchmark(
    output_path: Path,
    seed_count: int = 3,
    limit: int = 0,
    families: Optional[List[str]] = None,
    acquisition_type: str = "expected_improvement",
    acquisition_xi: float = 0.01,
    acquisition_kappa: float = 2.5,
    noise_model: str = "gaussian",
    matern_nu: float = 2.5,
    length_scale_min: float = 0.01,
    total_evaluations: int = 20,
    suite: str = "development",
    methods: Optional[List[str]] = None,
) -> List[dict]:
    if suite == "development":
        cases = make_benchmark_cases()
    elif suite == "locked":
        cases = make_locked_benchmark_cases()
    elif suite == "all":
        cases = make_benchmark_cases() + make_locked_benchmark_cases()
    else:
        raise ValueError(f"Unknown benchmark suite: {suite}")
    if families:
        cases = [case for case in cases if case.family.name in families]
    if limit:
        cases = cases[:limit]
    if not cases:
        raise ValueError("No benchmark cases selected.")
    methods = methods or ["orbit", "random", "space_filling"]
    if not methods or any(
        method not in {"orbit", "random", "space_filling"} for method in methods
    ):
        raise ValueError("Methods must be selected from orbit, random, space_filling.")
    output_path = output_path.resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)

    results = []
    with tempfile.TemporaryDirectory(prefix="orbit-bench-50-") as temp_name:
        temp_dir = Path(temp_name)
        configs_dir = temp_dir / "configs"
        configs_dir.mkdir()
        for config_name in ("milestone2.yaml", "milestone5.yaml"):
            shutil.copy2(BACKEND_DIR / "configs" / config_name, configs_dir / config_name)
        config_path = configs_dir / "milestone2.yaml"
        gp_config = yaml.safe_load(config_path.read_text(encoding="utf-8"))
        gp_config["gp_model"]["kernel"]["nu"] = matern_nu
        gp_config["gp_model"]["kernel"]["length_scale_bounds"][0] = length_scale_min
        config_path.write_text(yaml.safe_dump(gp_config, sort_keys=False), encoding="utf-8")

        original_cwd = Path.cwd()
        os.chdir(temp_dir)
        try:
            for case_index, case in enumerate(cases, start=1):
                for seed in range(seed_count):
                    run_seed = 1000 + seed
                    for method in methods:
                        if method == "orbit":
                            result = _run_case(
                                case,
                                seed=run_seed,
                                temp_dir=temp_dir,
                                acquisition_type=acquisition_type,
                                acquisition_xi=acquisition_xi,
                                acquisition_kappa=acquisition_kappa,
                                noise_model=noise_model,
                                matern_nu=matern_nu,
                                length_scale_min=length_scale_min,
                                total_evaluations=total_evaluations,
                            )
                        else:
                            result = _run_baseline(
                                case,
                                method=method,
                                seed=run_seed,
                                total_evaluations=total_evaluations,
                            )
                        result["suite"] = suite
                        results.append(result)
                        print(
                            f"[{case_index:02d}/{len(cases):02d} seed {seed + 1}/{seed_count} "
                            f"{method}] {case.name}: "
                            f"regret={result['normalized_regret']:.4f}, "
                            f"success={result['success']}, "
                            f"evaluations={result['evaluations']}"
                        )
        finally:
            os.chdir(original_cwd)

    fieldnames = list(results[0]) if results else []
    with output_path.open("w", newline="", encoding="utf-8") as output_file:
        writer = csv.DictWriter(output_file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(results)

    for method in methods:
        method_results = [result for result in results if result["method"] == (
            f"orbit-{acquisition_type}" if method == "orbit" else method
        )]
        successes = sum(bool(result["success"]) for result in method_results)
        rate = successes / len(method_results)
        interval = _family_bootstrap_interval(method_results)
        wilson = _wilson_interval(successes, len(method_results))
        print(
            f"\n{method}: {successes}/{len(method_results)} successful runs "
            f"({rate:.1%}); family-cluster bootstrap 95% CI "
            f"{interval[0]:.1%}-{interval[1]:.1%}; "
            f"run-level Wilson CI {wilson[0]:.1%}-{wilson[1]:.1%}"
        )
    print(f"Results written to: {output_path}")
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=3)
    parser.add_argument(
        "--total-evaluations",
        type=int,
        default=20,
        help="Total trials per task, including 5 initial Latin-hypercube samples.",
    )
    parser.add_argument("--limit", type=int, default=0, help="Run only the first N cases.")
    parser.add_argument(
        "--suite",
        choices=("development", "locked", "all"),
        default="development",
        help="Keep the new locked function families separate from the development suite.",
    )
    parser.add_argument(
        "--families",
        nargs="+",
        choices=sorted(
            {
                family.name
                for family in _families() + _locked_families()
            }
        ),
        help="Run only selected function families.",
    )
    parser.add_argument(
        "--methods",
        nargs="+",
        choices=("orbit", "random", "space_filling"),
        default=("orbit", "random", "space_filling"),
    )
    parser.add_argument(
        "--xi",
        type=float,
        default=0.01,
        help="Expected-improvement exploration parameter.",
    )
    parser.add_argument(
        "--acquisition",
        choices=("expected_improvement", "upper_confidence_bound"),
        default="expected_improvement",
    )
    parser.add_argument("--kappa", type=float, default=2.5)
    parser.add_argument(
        "--noise-model", choices=("gaussian", "heteroscedastic"), default="gaussian"
    )
    parser.add_argument(
        "--matern-nu", type=float, choices=(0.5, 1.5, 2.5), default=2.5
    )
    parser.add_argument("--length-scale-min", type=float, default=0.01)
    parser.add_argument(
        "--output",
        type=Path,
        default=BACKEND_DIR / "results" / "benchmarks" / "optimizer_50.csv",
    )
    args = parser.parse_args()
    if args.seeds < 1:
        parser.error("--seeds must be at least 1")
    if args.limit < 0 or args.limit > 50:
        parser.error("--limit must be between 0 and 50")
    if args.total_evaluations < 5:
        parser.error("--total-evaluations must be at least 5")
    if args.xi < 0:
        parser.error("--xi must not be negative")
    if args.kappa < 0:
        parser.error("--kappa must not be negative")
    if args.length_scale_min <= 0 or args.length_scale_min >= 100:
        parser.error("--length-scale-min must be between 0 and 100")
    if args.suite == "development" and args.families:
        available = {family.name for family in _families()}
        if not set(args.families).issubset(available):
            parser.error("The development suite only accepts development families.")
    if args.suite == "locked" and args.families:
        available = {family.name for family in _locked_families()}
        if not set(args.families).issubset(available):
            parser.error("The locked suite only accepts locked families.")

    os.chdir(BACKEND_DIR)
    run_benchmark(
        args.output,
        seed_count=args.seeds,
        limit=args.limit,
        families=args.families,
        acquisition_type=args.acquisition,
        acquisition_xi=args.xi,
        acquisition_kappa=args.kappa,
        noise_model=args.noise_model,
        matern_nu=args.matern_nu,
        length_scale_min=args.length_scale_min,
        total_evaluations=args.total_evaluations,
        suite=args.suite,
        methods=list(args.methods),
    )


if __name__ == "__main__":
    main()
