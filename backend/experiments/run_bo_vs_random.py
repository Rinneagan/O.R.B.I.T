import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import yaml
from pathlib import Path

from src.simulation.objectives import CustomSmoothObjective
from src.optimization.bo_loop import BayesianOptimizer

def run_experiment():
    with open("configs/milestone4.yaml", "r") as f:
        config = yaml.safe_load(f)
        
    with open("configs/milestone1.yaml", "r") as f:
        bounds_dict = yaml.safe_load(f)['design_space']
        
    bounds = (tuple(bounds_dict['ph']), tuple(bounds_dict['dosage']))
    
    # Let's add some noise for realism
    objective = CustomSmoothObjective(bounds_dict, noise_std=1.0, seed=123)
    
    # 1. Run Bayesian Optimization
    print("Running Bayesian Optimization...")
    bo = BayesianOptimizer(objective, bounds, config)
    bo.X_hist, bo_y_hist = bo.run()
    
    # Calculate best-so-far for BO
    bo_best_so_far = np.maximum.accumulate(bo_y_hist)
    
    # 2. Run Random Search Baseline (equivalent total budget)
    total_budget = config["bo_loop"]["n_initial_samples"] + config["bo_loop"]["n_bo_iterations"]
    print(f"\nRunning Random Search Baseline ({total_budget} samples)...")
    np.random.seed(42)
    rs_X = np.zeros((total_budget, 2))
    rs_X[:, 0] = np.random.uniform(bounds[0][0], bounds[0][1], total_budget)
    rs_X[:, 1] = np.random.uniform(bounds[1][0], bounds[1][1], total_budget)
    
    rs_y = np.array([objective(x) for x in rs_X])
    rs_best_so_far = np.maximum.accumulate(rs_y)
    
    # 3. Run Grid Search Baseline
    print(f"Running Grid Search Baseline (approx {total_budget} samples)...")
    # For 20 total budget in 2D, we can do a 4x5 grid (20 points)
    grid_ph = np.linspace(bounds[0][0], bounds[0][1], 4)
    grid_dos = np.linspace(bounds[1][0], bounds[1][1], 5)
    PH, DOS = np.meshgrid(grid_ph, grid_dos)
    gs_X = np.c_[PH.ravel(), DOS.ravel()]
    
    gs_y = np.array([objective(x) for x in gs_X])
    gs_best_so_far = np.maximum.accumulate(gs_y)
    
    # 4. Plot Convergence
    plt.figure(figsize=(10, 6))
    iterations = np.arange(1, total_budget + 1)
    
    plt.plot(iterations, bo_best_so_far, label="Bayesian Optimization", linewidth=2, marker='o')
    plt.plot(iterations, rs_best_so_far, label="Random Search", linewidth=2, linestyle='--', marker='s')
    plt.plot(iterations[:len(gs_best_so_far)], gs_best_so_far, label="Grid Search", linewidth=2, linestyle='-.', marker='^')
    
    # Vertical line to separate initial samples from BO phase
    plt.axvline(x=config["bo_loop"]["n_initial_samples"], color='gray', linestyle=':', label="BO Initialization Ends")
    
    plt.title("Convergence: BO vs Random Search vs Grid Search (Custom Smooth Surface)")
    plt.xlabel("Number of Experiments")
    plt.ylabel("Best Observed Turbidity Removal (Noisy)")
    plt.legend()
    plt.grid(True, alpha=0.3)
    
    out_dir = Path("results/figures")
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / "convergence_bo_vs_random.png"
    plt.savefig(out_file)
    print(f"\nConvergence plot saved to {out_file}")
    
if __name__ == "__main__":
    run_experiment()
