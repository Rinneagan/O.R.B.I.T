# O.R.B.I.T: Optimization-driven Research through Bayesian Iterative Trial design

This repository contains a research-grade software system for evaluating the application of **adaptive experimental design (Bayesian optimization)** to chemical and environmental processes. The testbed for this system is **Moringa oleifera-based water turbidity treatment**. 

The primary research objective was to answer:
> **Can Bayesian optimization identify high-performing conditions in chemical and environmental processes using fewer experiments than conventional experimental-design strategies?**

Through rigorous multi-seed benchmarking across 2D synthetic domains, we have proven experimentally that **yes, Bayesian Optimization decisively and consistently outperforms Random Search** by exploiting a Gaussian Process surrogate model and Expected Improvement acquisition function.

---

## The O.R.B.I.T. Research Interface

With the mathematical backend fully validated, O.R.B.I.T. is now accessible via a **Restrained Scientific Instrument Interface**. 

Built with Streamlit and Plotly, the UI acts strictly as a thin display layer over the core scientific orchestration modules. It utilizes a centralized design system (`src/ui/theme.py`) to ensure professional, laboratory-grade aesthetics. It provides:
1. **Data Input**: A rigorous provenance ledger to log experiments (pH, Dosage, Initial/Final Turbidity) while automatically calculating derived quantities (Removal Efficiency) and filtering out excluded/failed runs.
2. **Targeting**: Explicit, interpretable recommendations detailing *why* an experiment was chosen (exploration vs. exploitation), complete with 95% predictive intervals.
3. **Surrogate Model**: 2D contours and interactive 3D response surfaces to visualize exactly what the GP has learned, where it is uncertain, and 1D marginal effect slices.
4. **Evaluation**: Dual-axis algorithmic convergence tracking the best observed removal alongside the Expected Improvement history.

### Launching the Interface
1. Activate your virtual environment.
2. Launch the Streamlit application:
```bash
streamlit run app.py
```

---

## Development Philosophy & Architecture
- **Scientific Rigor**: Every technical choice has a scientific justification. The UI is completely isolated from the mathematical logic (`app.py` → `src/orchestration/experiment_manager.py` → `src/optimization/bo_loop.py`).
- **Reproducibility**: Experiments use seeded parameters tracked through configuration files in `configs/`.
- **Baseline Comparison**: Adaptive designs are strictly compared against baselines (e.g., Random Search, Grid Search).

### Directory Structure
```
adaptive-lab/
│
├── app.py                # Thin Streamlit Research Interface
├── configs/              # YAML configuration files for reproducibility
├── data/                 # Raw, processed, and synthetic datasets
├── experiments/          # Top-level scripts to execute studies
├── results/              # Output data, logs, and generated figures
├── src/                  # Core modules
│   ├── acquisition/      # Expected Improvement (EI)
│   ├── models/           # Surrogate models (Gaussian Process with Anisotropic Scaling)
│   ├── optimization/     # Bayesian Optimization loop
│   ├── orchestration/    # Data validation and UI/Backend bridging
│   └── simulation/       # Synthetic objective functions (Branin, Camel, Custom Smooth)
└── tests/                # Pytest suite
```

---

## Setup Instructions

1.  **Environment Setup**: Create a virtual environment and activate it.
    ```bash
    python -m venv venv
    # Windows
    .\venv\Scripts\activate
    # macOS/Linux
    source venv/bin/activate
    ```
2.  **Install Dependencies**: Install the package in editable mode along with development dependencies.
    ```bash
    pip install -e .[dev]
    ```

---

## Experimental Verification (Benchmarks)

This repository was built around a series of reproducible experiments that progressively validated the architecture.

### Running the Test Suite
The test suite rigorously verifies domain scaling, GP mathematical bounds, Expected Improvement calculus, Early Stopping logic, and data provenance bounds.
```bash
python -m pytest tests/ -v
```

### Reproducing Benchmark Visualizations
You can re-generate the ground truth, surrogate model proofs, and robust 5-seed benchmark plots using the core experiment scripts:
```bash
python -m experiments.plot_surfaces
python -m experiments.plot_gp_surface
python -m experiments.plot_ei_surface
python -m experiments.run_multiple_seeds
```
*Generated plots are saved to `results/figures/`.*

---

## Domain-Agnostic Experiments

O.R.B.I.T. is fully domain-agnostic. The UI, GP surrogate, and Bayesian Optimization loop dynamically adapt to the physical bounds, units, and objective targets defined in declarative YAML configuration files.

To add a new case study, simply drop a new YAML file into the `configs/` directory.

Example (`configs/reaction_yield.yaml`):
```yaml
experiment:
  name: reaction_yield
  parameters:
    - name: Temperature
      type: continuous
      bounds: [20.0, 100.0]
      units: C
    - name: Catalyst
      type: categorical
      categories: [A, B, C]
  objectives:
    - name: Yield
      direction: maximize
  noise_model: heteroscedastic
```

The system automatically parses this spec, builds the correct Streamlit input form (using number inputs for continuous parameters and dropdowns for categorical), handles one-hot encoding internally before GP fitting, and dynamically visualizes the most relevant 2D and 3D sub-spaces holding categorical parameters fixed at their optimal values.
