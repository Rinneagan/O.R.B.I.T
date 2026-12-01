# O.R.B.I.T: Optimization-driven Research through Bayesian Iterative Trial design

This repository contains **O.R.B.I.T.**, a standalone Python desktop application for **adaptive experimental design (Bayesian optimization)** in chemical and environmental processes.

---

## Key Scientific Features

1. **Universal Protocol Builder & Inter-Variable Constraints**: Declarative YAML protocols defining continuous, integer, and categorical parameters with bounds, units, objectives, derived metrics, and custom inter-variable inequality constraints (e.g. `Pressure <= 10 if Temperature > 450 else True`).
2. **Kriging Believer Batch Recommendation Engine ($N > 1$)**: Generates $N$ diverse, non-redundant parallel experiment recommendations (e.g. 2, 4, or 8 trials at once) for multi-well plates or parallel reactors.
3. **Multi-Objective Pareto Frontier Engine**: Evaluates competing trade-offs (e.g. Maximize Removal Efficiency while Minimizing Cost) by computing non-dominated Pareto optimal sets.
4. **Surrogate Model Diagnostics & LOO Cross-Validation**: Calculates **MAE**, **RMSE**, **$R^2$**, and **Predictive Interval Coverage Probability (PICP)** for internal model checks. These diagnostics are not independent experimental validation.
5. **Derived Calculations & Provenance**: Evaluates derived metrics (e.g. `(Initial - Final)/Initial * 100`) while retaining raw observations in CSV ledgers. Protocol expressions should be treated as trusted configuration; `asteval` is not a security boundary.
6. **Surrogate Model & Visualizations**: Anisotropic Gaussian Process regression ($\text{Matérn}_{5/2} + \text{WhiteKernel}$) with interactive 3D response surfaces, 2D uncertainty contours ($\sigma$), and 1D marginal effect slices rendered natively via Matplotlib & PySide6.
7. **Plain-English Rationale ("Why this experiment?")**: Calculates $Z$-scores and standard deviation relative to sample statistics to generate automated explanations (Exploitation vs Exploration vs Balanced).

Recommendations are candidates for researcher review, not instructions or certification that a physical trial is safe. The optimizer enforces protocol constraints, but researchers must verify real-world safety against approved laboratory procedures.

---

## Directory Structure & Architecture

```text
O.R.B.I.T/
└── backend/                  # Python Desktop Application & Scientific Engine
    ├── configs/              # Declarative YAML protocol specifications
    ├── experiments/          # Benchmarking scripts and simulation studies
    ├── results/              # CSV provenance data ledgers
    ├── src/                  # Core Python modules
    │   ├── acquisition/      # Expected Improvement (EI) & UCB
    │   ├── desktop/          # PySide6 Desktop GUI (MainWindow, Tabs, Dialogs)
    │   ├── evaluation/       # Diagnostics & LOO cross-validation engine
    │   ├── models/           # Anisotropic Gaussian Process models
    │   ├── optimization/     # Bayesian Optimization & Pareto Dominance engine
    │   ├── orchestration/    # ExperimentManager & Kriging Believer batch engine
    │   ├── schema/           # Protocol validator & specification model
    │   └── simulation/       # Synthetic objective functions (Branin, Six-Hump Camel)
    ├── tests/                # Pytest unit & integration test suite
    ├── run_desktop.py        # Desktop application entry point
    ├── build_exe.py          # PyInstaller Windows executable builder
    ├── pyproject.toml        # Python project configuration
    └── requirements.txt      # Python dependencies
```

---

## Getting Started

### 1. Launch the Desktop Application
From the repository root using the project virtual environment:
```bash
.\.venv\Scripts\python.exe backend\run_desktop.py
```

### 2. Build a Standalone Windows Executable (`.exe`)
```bash
.\.venv\Scripts\python.exe backend\build_exe.py
```
This packages `ORBIT.exe` along with `configs/` and `results/` into `backend/dist/ORBIT/`.

### 3. Follow a study
The desktop workspace keeps each stage available so teams can move back and forth:
1. **Campaign Overview:** the first available study is selected automatically when the app opens.
2. **Plan trials:** generate space-filling settings or import an existing results CSV. New settings are saved as **Planned**.
3. **Record results:** select a planned row to enter its measured results, or record another trial. Mark a trial **Completed** only after collecting its measurements.
4. **Model & Decisions:** inspect estimates and uncertainty, then decide whether a candidate is suitable for your approved lab procedures.

The **Virtual Lab (Practice)** area is separate from the real-study workflow. Its simulations are not physical measurements; adding a synthetic result to a study requires confirmation and can affect its model. LOO metrics are internal cross-validation, not external validation.

Repeated settings are retained as separate observations for replicate work; they are neither discarded nor automatically averaged. Every ledger update preserves the previous CSV as a `.bak` file, which can be restored from **Record results**.

---

## Testing

Run the complete backend and desktop service test suite:
```bash
cd backend
..\.venv\Scripts\python.exe -m pytest
```

### Reproducible benchmarks
The synthetic benchmark suite can be run from the repository root:
```powershell
.\.venv\Scripts\python.exe backend\experiments\benchmark_suite.py
```
It reports algorithmic measurements on synthetic objectives; those results should not be presented as evidence of real-world laboratory performance.
