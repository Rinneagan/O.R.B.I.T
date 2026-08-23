import numpy as np
import matplotlib.pyplot as plt
from src.simulation.objectives import CustomSmoothObjective
from src.models.gp import GaussianProcessModel
from pathlib import Path
import yaml

def run_gp_surface_plot():
    with open("configs/milestone1.yaml", "r") as f:
        config_m1 = yaml.safe_load(f)
    
    bounds = config_m1['design_space']
    
    # Ground truth surface
    gt_func = CustomSmoothObjective(bounds, noise_std=0.0)
    
    # Generate random training samples
    np.random.seed(42)
    n_train = 15
    ph_b, dos_b = bounds['ph'], bounds['dosage']
    
    X_train = np.zeros((n_train, 2))
    X_train[:, 0] = np.random.uniform(ph_b[0], ph_b[1], n_train)
    X_train[:, 1] = np.random.uniform(dos_b[0], dos_b[1], n_train)
    
    # Add noise to training targets to test WhiteKernel
    gt_func_noisy = CustomSmoothObjective(bounds, noise_std=2.0, seed=42)
    y_train = np.array([gt_func_noisy(x) for x in X_train])
    
    # Fit GP
    gp = GaussianProcessModel()
    gp.fit(X_train, y_train)
    
    # Generate grid for plotting
    ph = np.linspace(ph_b[0], ph_b[1], 50)
    dos = np.linspace(dos_b[0], dos_b[1], 50)
    PH, DOS = np.meshgrid(ph, dos)
    
    X_grid = np.c_[PH.ravel(), DOS.ravel()]
    
    # Ground truth values
    Z_gt = np.array([gt_func(x) for x in X_grid]).reshape(PH.shape)
    
    # GP predictions
    mean, std = gp.predict(X_grid, return_std=True)
    Z_mean = mean.reshape(PH.shape)
    Z_std = std.reshape(PH.shape)
    
    # Plotting
    fig = plt.figure(figsize=(18, 6))
    
    # Ground Truth
    ax1 = fig.add_subplot(131, projection='3d')
    ax1.plot_surface(PH, DOS, Z_gt, cmap='viridis', alpha=0.8)
    ax1.scatter(X_train[:, 0], X_train[:, 1], y_train, color='red', s=50, label='Train (Noisy)')
    ax1.set_title("Ground Truth Surface")
    ax1.set_xlabel("pH")
    ax1.set_ylabel("Dosage")
    
    # GP Mean
    ax2 = fig.add_subplot(132, projection='3d')
    ax2.plot_surface(PH, DOS, Z_mean, cmap='viridis', alpha=0.8)
    ax2.scatter(X_train[:, 0], X_train[:, 1], y_train, color='red', s=50)
    ax2.set_title("GP Mean Prediction")
    ax2.set_xlabel("pH")
    ax2.set_ylabel("Dosage")
    
    # GP Uncertainty
    ax3 = fig.add_subplot(133, projection='3d')
    ax3.plot_surface(PH, DOS, Z_std, cmap='plasma', alpha=0.8)
    ax3.scatter(X_train[:, 0], X_train[:, 1], np.zeros_like(y_train), color='black', marker='x', s=50, label='Train locs')
    ax3.set_title("GP Predictive Uncertainty (Std)")
    ax3.set_xlabel("pH")
    ax3.set_ylabel("Dosage")
    
    plt.tight_layout()
    out_dir = Path("results/figures")
    out_dir.mkdir(parents=True, exist_ok=True)
    plt.savefig(out_dir / "gp_surface_comparison.png")
    plt.close()
    
    print("GP surface comparison generated in results/figures/gp_surface_comparison.png")

if __name__ == "__main__":
    run_gp_surface_plot()
