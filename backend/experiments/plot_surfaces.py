import numpy as np
import matplotlib.pyplot as plt
from pathlib import Path
import yaml
from src.simulation.objectives import (
    BraninObjective,
    SixHumpCamelObjective,
    CustomSmoothObjective,
    CustomSharpObjective
)

def plot_surface(obj_func, bounds, title, filename):
    ph_b = bounds['ph']
    dos_b = bounds['dosage']
    
    ph = np.linspace(ph_b[0], ph_b[1], 100)
    dos = np.linspace(dos_b[0], dos_b[1], 100)
    
    PH, DOS = np.meshgrid(ph, dos)
    Z = np.zeros_like(PH)
    
    for i in range(PH.shape[0]):
        for j in range(PH.shape[1]):
            Z[i, j] = obj_func(np.array([PH[i, j], DOS[i, j]]))
            
    fig = plt.figure(figsize=(10, 8))
    ax = fig.add_subplot(111, projection='3d')
    surf = ax.plot_surface(PH, DOS, Z, cmap='viridis', edgecolor='none')
    
    ax.set_xlabel('pH')
    ax.set_ylabel('Dosage (mg/L)')
    ax.set_zlabel('Turbidity Removal (%)')
    ax.set_title(title)
    
    fig.colorbar(surf, shrink=0.5, aspect=5)
    
    out_dir = Path("results/figures")
    out_dir.mkdir(parents=True, exist_ok=True)
    plt.savefig(out_dir / filename)
    plt.close()

if __name__ == "__main__":
    with open("configs/milestone1.yaml", "r") as f:
        config = yaml.safe_load(f)
        
    bounds = config['design_space']
    
    # Instantiate without noise for clear surfaces
    branin = BraninObjective(bounds, noise_std=0.0)
    camel = SixHumpCamelObjective(bounds, noise_std=0.0)
    smooth = CustomSmoothObjective(bounds, noise_std=0.0)
    sharp = CustomSharpObjective(bounds, noise_std=0.0)
    
    plot_surface(branin, bounds, "Branin (Adapted)", "surface_branin.png")
    plot_surface(camel, bounds, "Six-Hump Camel (Adapted)", "surface_camel.png")
    plot_surface(smooth, bounds, "Custom Smooth (Turbidity Removal)", "surface_smooth.png")
    plot_surface(sharp, bounds, "Custom Sharp (Turbidity Removal)", "surface_sharp.png")
    
    print("Surfaces generated in results/figures/")
