import numpy as np
import matplotlib.pyplot as plt
import yaml
from pathlib import Path

from src.simulation.objectives import CustomSmoothObjective
from src.optimization.bo_loop import BayesianOptimizer
from src.evaluation.metrics import simple_regret

def run_multiple_seeds():
    with open("configs/milestone5.yaml", "r") as f:
        config = yaml.safe_load(f)
        
    with open("configs/milestone1.yaml", "r") as f:
        bounds_dict = yaml.safe_load(f)['design_space']
        
    bounds = (tuple(bounds_dict['ph']), tuple(bounds_dict['dosage']))
    
    y_true_opt = 98.5
    
    # Run BO and RS 5 times with different seeds
    seeds = [42, 100, 200, 300, 400]
    n_total = config["bo_loop"]["n_initial_samples"] + config["bo_loop"]["n_bo_iterations"]
    
    all_regrets_bo = []
    all_regrets_rs = []
    
    print(f"Running BO vs Random Search across {len(seeds)} random seeds for robust benchmarking...")
    
    # Disable early stopping for this benchmark so arrays are all the same length
    config["bo_loop"]["early_stopping"]["enabled"] = False
    
    for seed in seeds:
        print(f"  Running seed {seed}...")
        objective = CustomSmoothObjective(bounds_dict, noise_std=1.0, seed=seed)
        
        # --- Bayesian Optimization ---
        config["bo_loop"]["random_seed"] = seed
        config["bo_loop"]["history_file"] = f"results/data/bo_history_seed_{seed}.csv"
        
        bo = BayesianOptimizer(objective, bounds, config)
        _, y_hist_bo = bo.run()
        
        regret_bo = np.maximum(0.0, simple_regret(y_hist_bo, y_true_opt))
        all_regrets_bo.append(regret_bo)
        
        # --- Random Search Baseline ---
        np.random.seed(seed)
        rs_X = np.zeros((n_total, 2))
        rs_X[:, 0] = np.random.uniform(bounds[0][0], bounds[0][1], n_total)
        rs_X[:, 1] = np.random.uniform(bounds[1][0], bounds[1][1], n_total)
        
        y_hist_rs = np.array([objective(x) for x in rs_X])
        regret_rs = np.maximum(0.0, simple_regret(y_hist_rs, y_true_opt))
        all_regrets_rs.append(regret_rs)
        
    mean_regret_bo = np.mean(all_regrets_bo, axis=0)
    std_regret_bo = np.std(all_regrets_bo, axis=0)
    
    mean_regret_rs = np.mean(all_regrets_rs, axis=0)
    std_regret_rs = np.std(all_regrets_rs, axis=0)
    
    # Plotting
    iterations = np.arange(1, n_total + 1)
    
    plt.figure(figsize=(10, 6))
    
    # Plot Random Search
    plt.plot(iterations, mean_regret_rs, 'r--', label='Mean Simple Regret (Random Search)', linewidth=2)
    plt.fill_between(iterations, 
                     np.maximum(0, mean_regret_rs - std_regret_rs), 
                     mean_regret_rs + std_regret_rs, 
                     color='r', alpha=0.2)
                     
    # Plot Bayesian Optimization
    plt.plot(iterations, mean_regret_bo, 'b-', label='Mean Simple Regret (Bayesian Optimization)', linewidth=2)
    plt.fill_between(iterations, 
                     np.maximum(0, mean_regret_bo - std_regret_bo), 
                     mean_regret_bo + std_regret_bo, 
                     color='b', alpha=0.2)
                     
    plt.axvline(x=config["bo_loop"]["n_initial_samples"], color='gray', linestyle=':', label="BO Initialization Ends")
    
    plt.title("Robust Benchmarking: Bayesian Optimization vs Random Search (5 seeds)")
    plt.xlabel("Number of Experiments")
    plt.ylabel("Simple Regret (Distance to True Global Optimum)")
    plt.yscale('log')
    plt.legend()
    plt.grid(True, alpha=0.3, which='both')
    
    out_dir = Path("results/figures")
    out_file = out_dir / "mean_simple_regret_comparison.png"
    plt.savefig(out_file)
    print(f"\nRobust multi-seed comparison plot saved to {out_file}")

if __name__ == "__main__":
    run_multiple_seeds()
