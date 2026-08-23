import numpy as np
import matplotlib.pyplot as plt
from pathlib import Path
import yaml

from src.simulation.objectives import CustomSmoothObjective
from src.models.gp import GaussianProcessModel
from src.acquisition.ei import ExpectedImprovement
from src.optimization.acq_optimizer import optimize_acquisition

def run_ei_surface_plot():
    with open("configs/milestone3.yaml", "r") as f:
        config_m3 = yaml.safe_load(f)
        
    with open("configs/milestone1.yaml", "r") as f:
        bounds_dict = yaml.safe_load(f)['design_space']
        
    bounds = (tuple(bounds_dict['ph']), tuple(bounds_dict['dosage']))
    
    # Ground truth function
    gt_func = CustomSmoothObjective(bounds_dict, noise_std=0.0)
    
    # 1. Generate 5 random training samples
    np.random.seed(42)
    n_train = 5
    X_train = np.zeros((n_train, 2))
    X_train[:, 0] = np.random.uniform(bounds[0][0], bounds[0][1], n_train)
    X_train[:, 1] = np.random.uniform(bounds[1][0], bounds[1][1], n_train)
    
    # Evaluate without noise for clean EI visualization
    y_train = np.array([gt_func(x) for x in X_train])
    y_best = np.max(y_train)
    
    # 2. Fit GP
    gp = GaussianProcessModel()
    gp.fit(X_train, y_train)
    
    # 3. Setup EI
    xi = config_m3['acquisition']['xi']
    ei_func = ExpectedImprovement(xi=xi)
    
    # 4. Generate grid for plotting
    res = 50
    ph = np.linspace(bounds[0][0], bounds[0][1], res)
    dos = np.linspace(bounds[1][0], bounds[1][1], res)
    PH, DOS = np.meshgrid(ph, dos)
    X_grid = np.c_[PH.ravel(), DOS.ravel()]
    
    # GP predictions
    mean, std = gp.predict(X_grid, return_std=True)
    Z_mean = mean.reshape(PH.shape)
    Z_std = std.reshape(PH.shape)
    
    # EI values
    ei_vals = ei_func(X_grid, gp, y_best)
    Z_ei = ei_vals.reshape(PH.shape)
    
    # Find next point
    next_x = optimize_acquisition(ei_func, gp, y_best, bounds, resolution=100)
    next_ei = ei_func(next_x.reshape(1, -1), gp, y_best)[0]
    
    # 5. Plotting
    fig = plt.figure(figsize=(18, 6))
    
    # GP Mean
    ax1 = fig.add_subplot(131, projection='3d')
    ax1.plot_surface(PH, DOS, Z_mean, cmap='viridis', alpha=0.8)
    ax1.scatter(X_train[:, 0], X_train[:, 1], y_train, color='red', s=50, label='Train')
    ax1.scatter(next_x[0], next_x[1], gp.predict(next_x.reshape(1, -1))[0], color='lime', s=100, marker='*', label='Next Point')
    ax1.set_title("GP Mean")
    ax1.set_xlabel("pH")
    ax1.set_ylabel("Dosage")
    
    # GP Uncertainty
    ax2 = fig.add_subplot(132, projection='3d')
    ax2.plot_surface(PH, DOS, Z_std, cmap='plasma', alpha=0.8)
    ax2.scatter(X_train[:, 0], X_train[:, 1], np.zeros_like(y_train), color='black', marker='x', s=50)
    ax2.scatter(next_x[0], next_x[1], gp.predict(next_x.reshape(1, -1), return_std=True)[1][0], color='lime', s=100, marker='*')
    ax2.set_title("GP Uncertainty (Std)")
    ax2.set_xlabel("pH")
    ax2.set_ylabel("Dosage")
    
    # Expected Improvement
    ax3 = fig.add_subplot(133, projection='3d')
    ax3.plot_surface(PH, DOS, Z_ei, cmap='magma', alpha=0.8)
    ax3.scatter(next_x[0], next_x[1], next_ei, color='lime', s=150, marker='*', label='Max EI')
    ax3.set_title("Expected Improvement (EI)")
    ax3.set_xlabel("pH")
    ax3.set_ylabel("Dosage")
    ax3.legend()
    
    plt.tight_layout()
    out_dir = Path("results/figures")
    out_dir.mkdir(parents=True, exist_ok=True)
    plt.savefig(out_dir / "ei_surface_comparison.png")
    plt.close()
    
    print("EI surface comparison generated in results/figures/ei_surface_comparison.png")
    print(f"Next best point found at pH: {next_x[0]:.2f}, Dosage: {next_x[1]:.2f}")

if __name__ == "__main__":
    run_ei_surface_plot()
