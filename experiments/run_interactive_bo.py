import numpy as np
import yaml
from pathlib import Path
from typing import Tuple

from src.optimization.bo_loop import BayesianOptimizer

class InteractiveObjective:
    """
    A generic objective function that pauses execution and asks the human operator
    to perform the physical experiment and input the result.
    """
    def __init__(self, var_names: list):
        self.var_names = var_names
        self.experiment_count = 1

    def __call__(self, x: np.ndarray) -> float:
        print(f"\n[{'='*40}]")
        print(f"🔬 EXPERIMENT #{self.experiment_count}")
        print(f"[{'='*40}]")
        print("Please configure your lab equipment with the following parameters:")
        for name, val in zip(self.var_names, x):
            print(f"  -> {name}: {val:.4f}")
        
        while True:
            try:
                result_str = input("\nEnter the measured result (or 'q' to quit): ")
                if result_str.lower() == 'q':
                    print("Exiting interactive optimization...")
                    exit(0)
                result = float(result_str)
                break
            except ValueError:
                print("Invalid input. Please enter a valid number.")
                
        self.experiment_count += 1
        return result

def run_interactive_mode():
    print("Welcome to O.R.B.I.T. Interactive Lab Mode!")
    print("This tool will guide you through your physical experiments step-by-step.\n")
    
    # 1. Setup variables
    num_vars = int(input("How many variables are you optimizing? (e.g., 2): "))
    var_names = []
    bounds_list = []
    
    for i in range(num_vars):
        name = input(f"Enter name for Variable {i+1} (e.g., 'pH'): ")
        b_min = float(input(f"Enter MIN bound for {name}: "))
        b_max = float(input(f"Enter MAX bound for {name}: "))
        var_names.append(name)
        bounds_list.append((b_min, b_max))
        
    bounds = tuple(bounds_list)
    
    # 2. Setup Loop Config
    print("\n--- Configuration ---")
    n_initial = int(input("How many initial random/LHS samples to perform? (e.g., 3): "))
    n_iters = int(input("How many BO iterations after initialization? (e.g., 10): "))
    
    # Load base config to get GP and Acq defaults
    with open("configs/milestone5.yaml", "r") as f:
        config = yaml.safe_load(f)
        
    # Override with interactive settings
    config["bo_loop"]["n_initial_samples"] = n_initial
    config["bo_loop"]["n_bo_iterations"] = n_iters
    config["bo_loop"]["history_file"] = "results/data/interactive_lab_history.csv"
    
    # Early stopping config
    use_es = input("Enable Early Stopping? (y/n): ").lower() == 'y'
    config["bo_loop"]["early_stopping"]["enabled"] = use_es
    if use_es:
        config["bo_loop"]["early_stopping"]["patience"] = int(input("  Patience (iterations without improvement): "))
        config["bo_loop"]["early_stopping"]["tolerance"] = float(input("  Tolerance (minimum required improvement): "))
        
    objective = InteractiveObjective(var_names)
    
    print("\nStarting Interactive Optimization Loop...")
    print(f"Data will be continuously saved to: {config['bo_loop']['history_file']}")
    
    optimizer = BayesianOptimizer(objective, bounds, config)
    try:
        optimizer.run()
        print("\nOptimization Complete! Check the CSV for the full history.")
    except Exception as e:
        print(f"\nAn error occurred: {e}")
        print("Progress up to this point has been saved in the history file.")

if __name__ == "__main__":
    run_interactive_mode()
