import warnings
warnings.filterwarnings('ignore')
import numpy as np
import yaml
from pathlib import Path
import sys

sys.path.append(str(Path(__file__).parent.parent))

from src.simulation.objectives import BraninObjective, SixHumpCamelObjective, CustomSmoothObjective, CustomSharpObjective
from src.optimization.bo_loop import BayesianOptimizer

def run_benchmark():
    with open("configs/milestone5.yaml", "r") as f:
        config = yaml.safe_load(f)
    with open("configs/milestone1.yaml", "r") as f:
        bounds_dict = yaml.safe_load(f)['design_space']

    bounds = (tuple(bounds_dict['ph']), tuple(bounds_dict['dosage']))

    print("=== ORBIT BENCHMARK RESULTS ===")
    objectives = [
        ("Moringa Coagulation Water Purification (Custom Smooth)", CustomSmoothObjective, 95.0),
        ("High-Sensitivity Chemical Response (Custom Sharp)", CustomSharpObjective, 98.0),
        ("Branin Synthetic Optimization Benchmark", BraninObjective, 100.0),
        ("Six-Hump Camel Non-Convex Benchmark", SixHumpCamelObjective, 100.0)
    ]

    for name, obj_cls, global_opt in objectives:
        bo_trials = []
        rs_trials = []
        bo_final_regret = []
        rs_final_regret = []

        for seed in [42, 100, 200, 300, 400]:
            obj = obj_cls(bounds_dict, noise_std=0.5, seed=seed)
            config['bo_loop']['random_seed'] = seed
            config['bo_loop']['early_stopping']['enabled'] = False
            config['bo_loop']['history_file'] = f"results/data/temp_{seed}.csv"

            # BO
            bo = BayesianOptimizer(obj, bounds, config)
            _, y_bo = bo.run()
            bo_best = np.maximum.accumulate(y_bo)
            bo_final_regret.append(global_opt - bo_best[-1])

            # Target threshold: 95% of global optimum
            target = 0.95 * global_opt
            t_bo_idx = np.where(bo_best >= target)[0]
            t_bo = t_bo_idx[0] + 1 if len(t_bo_idx) > 0 else 20
            bo_trials.append(t_bo)

            # RS
            np.random.seed(seed)
            n_total = len(y_bo)
            rs_X = np.zeros((n_total, 2))
            rs_X[:, 0] = np.random.uniform(bounds[0][0], bounds[0][1], n_total)
            rs_X[:, 1] = np.random.uniform(bounds[1][0], bounds[1][1], n_total)
            y_rs = np.array([obj(x) for x in rs_X])
            rs_best = np.maximum.accumulate(y_rs)
            rs_final_regret.append(global_opt - rs_best[-1])

            t_rs_idx = np.where(rs_best >= target)[0]
            t_rs = t_rs_idx[0] + 1 if len(t_rs_idx) > 0 else 20
            rs_trials.append(t_rs)

        avg_bo = np.mean(bo_trials)
        avg_rs = np.mean(rs_trials)
        speedup = avg_rs / avg_bo if avg_bo > 0 else 1.0
        reagent_savings = ((avg_rs - avg_bo) / avg_rs) * 100.0

        print(f"\nObjective Domain: {name}")
        print(f"  • Mean Trials to 95% Global Optimum: ORBIT BO = {avg_bo:.1f} trials vs. Random Search = {avg_rs:.1f} trials")
        print(f"  • Convergence Speedup: {speedup:.2f}x faster convergence")
        print(f"  • Experimental Trial / Reagent Reduction: {reagent_savings:.1f}% fewer experimental runs")
        print(f"  • Final Simple Regret (Distance to Global Max @ 20 trials): ORBIT BO = {np.mean(bo_final_regret):.3f} vs. Random Search = {np.mean(rs_final_regret):.3f}")

if __name__ == "__main__":
    run_benchmark()
