# O.R.B.I.T: Optimization-driven Research through Bayesian Iterative Trial design

This repository contains **O.R.B.I.T.**, a research-grade software system for evaluating the application of **adaptive experimental design (Bayesian optimization)** to chemical and environmental processes.

---

## Key Scientific Features

1. **Universal Protocol Builder & Inter-Variable Constraints**: Declarative YAML protocols defining continuous, integer, and categorical parameters with bounds, units, objectives, derived metrics, and custom inter-variable inequality constraints (e.g. `Pressure <= 10 if Temperature > 450 else True`).
2. **Kriging Believer Batch Recommendation Engine ($N > 1$)**: Generates $N$ diverse, non-redundant parallel experiment recommendations (e.g. 4, 8, or 16 trials at once) for multi-well plates or parallel reactors without hardware modifications.
3. **Multi-Objective Pareto Frontier Engine**: Evaluates competing trade-offs (e.g. Maximize Removal Efficiency while Minimizing Cost) by computing non-dominated Pareto optimal sets.
4. **Surrogate Model Diagnostics & LOO Cross-Validation**: Calculates quantitative model quality metrics—**MAE**, **RMSE**, **$R^2$ Score**, and **Predictive Interval Coverage Probability (PICP)**—alongside out-of-sample prediction residuals to ensure scientific trust before executing trial recommendations.
5. **Safe Derived Calculation Engine**: Uses `asteval` to safely compute mathematical functions (e.g. `(Initial - Final)/Initial * 100`) while preserving raw observations in CSV ledgers.
6. **Surrogate Model & Visualizations**: Anisotropic Gaussian Process regression ($\text{Matérn}_{5/2} + \text{WhiteKernel}$) with interactive 3D response surfaces, 2D uncertainty heatmaps ($\sigma$), and 1D marginal effect slices.
7. **Plain-English Rationale ("Why this experiment?")**: Calculates $Z$-scores and standard deviation relative to sample statistics to generate automated explanations (Exploitation vs Exploration vs Balanced).

---

## Declarative Multi-Objective YAML Example

```yaml
name: formulation_study
noise_model: gaussian

parameters:
  - name: Temperature
    type: continuous
    bounds: [300.0, 500.0]
    units: K

  - name: Dosage
    type: continuous
    bounds: [10.0, 100.0]
    units: mg/L

objectives:
  - name: yield
    direction: maximize
  - name: cost
    direction: minimize
```

---

## Directory Structure & Architecture

The repository is organized into two primary folders:

```text
O.R.B.I.T-1/
├── backend/                  # Python FastAPI & Scientific Engine
│   ├── configs/              # Declarative YAML protocol specifications
│   ├── experiments/          # Benchmarking scripts and simulation studies
│   ├── results/              # CSV provenance data ledgers
│   ├── src/                  # Core Python modules
│   │   ├── acquisition/      # Expected Improvement (EI) & UCB
│   │   ├── api/              # REST API layer (FastAPI & Uvicorn endpoints)
│   │   ├── evaluation/       # Diagnostics & LOO cross-validation engine
│   │   ├── models/           # Anisotropic Gaussian Process models
│   │   ├── optimization/     # Bayesian Optimization & Pareto Dominance engine
│   │   ├── orchestration/    # ExperimentManager & Kriging Believer batch engine
│   │   ├── schema/           # Protocol validator & specification model
│   │   └── simulation/       # Synthetic objective functions (Branin, Six-Hump Camel)
│   ├── tests/                # Pytest unit & integration test suite (38 passing tests)
│   ├── pyproject.toml        # Python project configuration
│   └── requirements.txt      # Python dependencies
│
└── frontend/                 # Next.js React Web Application
    ├── app/                  # Next.js App Router
    ├── components/           # Reusable UI components
    ├── lib/                  # REST API client library
    └── package.json          # Next.js & TailwindCSS dependencies
```

---

## REST API Specifications

### Recommendations (`POST /api/recommendations`)
Calculates single or batch experiment recommendations subject to all protocol bounds and inter-variable inequality constraints.

**Request Body**:
```json
{
  "config_name": "moringa_coagulation.yaml",
  "batch_size": 4
}
```

### Pareto Frontier (`GET /api/pareto/{config_name}`)
Returns non-dominated Pareto frontier observations for multi-objective trade-off evaluation.

**Response**:
```json
{
  "status": "success",
  "totalCompleted": 15,
  "paretoCount": 4,
  "objectives": [
    { "name": "yield", "displayName": "Yield", "direction": "maximize" },
    { "name": "cost", "displayName": "Cost", "direction": "minimize" }
  ],
  "paretoPoints": [
    { "Temperature": 420.0, "Dosage": 45.0, "yield": 94.2, "cost": 12.5 }
  ]
}
```

---

## Getting Started

### 1. Launch Python FastAPI Backend
```bash
cd backend
..\venv\Scripts\python.exe -m uvicorn src.api.main:app --port 8000 --reload
```
*API Swagger Documentation is available at [http://localhost:8000/docs](http://localhost:8000/docs).*

### 2. Launch Next.js Web Application
```bash
cd frontend
npm run dev
```
*Open [http://localhost:3000](http://localhost:3000) in your browser.*

---

## Testing

Run the complete backend test suite (38 tests):
```bash
cd backend
..\venv\Scripts\python.exe -m pytest
```
