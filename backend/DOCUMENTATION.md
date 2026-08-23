# O.R.B.I.T. Comprehensive System Documentation & Technical Reference

This document provides complete, end-to-end documentation for **O.R.B.I.T.** (Optimization-driven Research through Bayesian Iterative Trial design). It details the mathematical foundations, system architecture, API endpoints, schema definitions, diagnostics calibration, constraints evaluation, Pareto frontier sorting, and batch optimization mechanics.

---

## Table of Contents
1. [System Overview & Purpose](#1-system-overview--purpose)
2. [Mathematical & Optimization Foundations](#2-mathematical--optimization-foundations)
   - [Gaussian Process Surrogate Model](#21-gaussian-process-surrogate-model)
   - [Acquisition Functions (EI & UCB)](#22-acquisition-functions-ei--ucb)
   - [Kriging Believer Batch Optimization ($N > 1$)](#23-kriging-believer-batch-optimization-n--1)
   - [Mixed-Variable One-Hot Encoding](#24-mixed-variable-one-hot-encoding)
3. [Multi-Objective Optimization & Pareto Frontier Engine](#3-multi-objective-optimization--pareto-frontier-engine)
   - [Pareto Dominance Mathematical Definition](#31-pareto-dominance-mathematical-definition)
   - [Pareto Non-Dominated Sorting Algorithm](#32-pareto-non-dominated-sorting-algorithm)
4. [Inter-Variable Inequality Constraints Evaluator](#4-inter-variable-inequality-constraints-evaluator)
5. [Surrogate Model Diagnostics & LOO Cross-Validation](#5-surrogate-model-diagnostics--loo-cross-validation)
   - [Leave-One-Out (LOO) Cross-Validation](#51-leave-one-out-loo-cross-validation)
   - [Quantitative Diagnostic Metrics](#52-quantitative-diagnostic-metrics)
6. [System Architecture & Data Flow](#6-system-architecture--data-flow)
7. [Declarative YAML Protocol Specs](#7-declarative-yaml-protocol-specs)
8. [REST API Endpoint Reference](#8-rest-api-endpoint-reference)
9. [Data Provenance & asteval Expression Engine](#9-data-provenance--asteval-expression-engine)
10. [Running & Testing Guide](#10-running--testing-guide)

---

## 1. System Overview & Purpose

O.R.B.I.T. is a domain-agnostic research platform designed to minimize experimental trials required to optimize chemical, environmental, and biological processes. 

Instead of traditional grid search or One-Factor-At-A-Time (OFAT) methodologies, O.R.B.I.T. constructs an adaptive statistical surrogate model of the response surface and uses decision-theoretic acquisition functions to recommend optimal next trials.

---

## 2. Mathematical & Optimization Foundations

### 2.1 Gaussian Process Surrogate Model
O.R.B.I.T. models the unknown objective function $f(x)$ as a Gaussian Process:

$$f(x) \sim \mathcal{GP}(m(x), k(x, x'))$$

We use a composite kernel combining an anisotropic Matérn kernel ($\nu = 5/2$) and a WhiteNoise kernel to account for observation noise:

$$k(x, x') = \sigma_f^2 \left(1 + \sqrt{5}d + \frac{5}{3}d^2\right) \exp\left(-\sqrt{5}d\right) + \sigma_n^2 \delta_{x, x'}$$

where $d = \sqrt{\sum_{i=1}^D \frac{(x_i - x_i')^2}{\ell_i^2}}$ with independent hyperparameter length-scales $\ell_i$ for each input dimension.

Given observations $\mathcal{D}_n = \{(x_i, y_i)\}_{i=1}^n$, the posterior predictive distribution at any candidate point $x_*$ is Gaussian $\mathcal{N}(\mu(x_*), \sigma^2(x_*))$:

$$\mu(x_*) = k_*^T (K + \sigma_n^2 I)^{-1} y$$

$$\sigma^2(x_*) = k(x_*, x_*) - k_*^T (K + \sigma_n^2 I)^{-1} k_*$$

### 2.2 Acquisition Functions

#### Expected Improvement (EI)
Measures the expected improvement over the current best observed value $y^+ = \max y_i$:

$$\text{EI}(x) = (\mu(x) - y^+ - \xi) \Phi(Z) + \sigma(x) \phi(Z)$$

where $Z = \frac{\mu(x) - y^+ - \xi}{\sigma(x)}$, $\Phi(\cdot)$ is the standard normal CDF, $\phi(\cdot)$ is the standard normal PDF, and $\xi \ge 0$ controls exploration.

#### Upper Confidence Bound (UCB)
Explicitly balances mean expectation and model variance:

$$\text{UCB}(x) = \mu(x) + \kappa \cdot \sigma(x)$$

where $\kappa > 0$ dictates exploration weight.

### 2.3 Kriging Believer Batch Optimization ($N > 1$)
To recommend $N$ parallel experiments simultaneously (for multi-well plates or parallel reactors):
1. Candidate 1 ($x_1$) is selected by maximizing $\alpha(x)$ over the dataset $\mathcal{D}_n$.
2. The surrogate model predicts $\hat{y}_1 = \mu(x_1)$.
3. The point $(x_1, \hat{y}_1)$ is appended as a temporary "hallucinated" observation to $\mathcal{D}_{n+1}$.
4. The GP is updated (which reduces variance $\sigma(x)$ around $x_1$).
5. Candidate 2 ($x_2$) is selected. Steps 2–4 repeat until $N$ non-redundant, spatially spread candidate recommendations are selected.

---

## 3. Multi-Objective Optimization & Pareto Frontier Engine

### 3.1 Pareto Dominance Mathematical Definition
For an experimental system with $M$ competing objectives $(f_1, \dots, f_M)$, an observation vector $y^A$ Pareto-dominates observation $y^B$ ($y^A \succ y^B$) if and only if:

$$\forall m \in \{1, \dots, M\}, \quad y_m^A \ge y_m^B \quad \text{and} \quad \exists k \in \{1, \dots, M\}, \quad y_k^A > y_k^B$$

(assuming objective values normalized to maximization).

### 3.2 Pareto Non-Dominated Sorting Algorithm
1. Objectives oriented to `minimize` are flipped ($y_m \rightarrow -y_m$).
2. Pairwise dominance comparisons filter out all dominated points.
3. The non-dominated set $\mathcal{P}^* = \{y \in \mathcal{Y} \mid \nexists y' \in \mathcal{Y}: y' \succ y\}$ is returned as the Pareto optimal trade-off frontier.

---

## 4. Inter-Variable Inequality Constraints Evaluator

Real chemical and environmental research involves parameter relationships beyond independent box bounds $[min, max]$.

O.R.B.I.T. evaluates user-defined string inequality constraints during candidate acquisition search:

```yaml
constraints:
  - "Pressure <= 10.0 if Temperature > 450.0 else True"
  - "Dosage_A + Dosage_B <= 200.0"
```

During acquisition optimization, candidate points violating any constraint are assigned an acquisition value of $-\infty$, ensuring O.R.B.I.T. **never recommends unfeasible or unsafe trials**.

---

## 5. Surrogate Model Diagnostics & LOO Cross-Validation

### 5.1 Leave-One-Out (LOO) Cross-Validation
To evaluate how accurately the Gaussian Process is modeling the real physical system without overfitting:
1. For each observation $i \in \{1, \dots, n\}$, a temporary GP is fitted on all data except $(x_i, y_i)$.
2. The model predicts out-of-sample mean $\hat{y}_{-i}$ and standard deviation $\hat{\sigma}_{-i}$.

### 5.2 Quantitative Diagnostic Metrics
- **Mean Absolute Error (MAE)**: $\frac{1}{n} \sum |y_i - \hat{y}_{-i}|$
- **Root Mean Squared Error (RMSE)**: $\sqrt{\frac{1}{n} \sum (y_i - \hat{y}_{-i})^2}$
- **$R^2$ Score**: $1 - \frac{\sum (y_i - \hat{y}_{-i})^2}{\sum (y_i - \bar{y})^2}$
- **Predictive Interval Coverage Probability (PICP)**: Percentage of true observations falling within $[\hat{y}_{-i} \pm 1.96\hat{\sigma}_{-i}]$.

---

## 6. System Architecture & Data Flow

```text
  ┌────────────────────────────────────────────────────────┐
  │                 Next.js Web Frontend                   │
  │     (Data Input, Targeting, Surrogate, Evaluation)     │
  └──────────────────────────┬─────────────────────────────┘
                             │ HTTP REST Requests
                             ▼
  ┌────────────────────────────────────────────────────────┐
  │                 FastAPI REST API Layer                 │
  │                  (backend/src/api/main.py)             │
  └──────────────────────────┬─────────────────────────────┘
                             │
                             ▼
  ┌────────────────────────────────────────────────────────┐
  │                  ExperimentManager                     │
  │          (Orchestration & Data Validation)             │
  └──────┬───────────────────┬──────────────────────┬──────┘
         │                   │                      │
         ▼                   ▼                      ▼
  ┌─────────────┐     ┌─────────────┐        ┌─────────────┐
  │  Gaussian   │     │ Pareto &    │        │   asteval   │
  │   Process   │     │ Constraints │        │ Math Engine │
  └─────────────┘     └─────────────┘        └─────────────┘
```

---

## 7. Declarative YAML Protocol Specs

Protocols are defined declaratively in `backend/configs/<protocol_name>.yaml`:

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

## 8. REST API Endpoint Reference

### `GET /api/protocols`
Returns list of available protocol specs.

### `GET /api/protocols/{config_name}`
Returns spec detail, parameters, objectives, constraints, and historical CSV observation rows.

### `POST /api/protocols`
Creates and validates a new protocol specification file.

### `POST /api/experiments`
Logs a new experimental observation, automatically evaluating derived mathematical metrics via `asteval`.

### `POST /api/recommendations`
Calculates optimal candidate recommendations for single or batch ($N > 1$) execution subject to all protocol constraints.

### `GET /api/pareto/{config_name}`
Returns non-dominated Pareto frontier observation points and objective trade-off summary.

### `GET /api/diagnostics/{config_name}`
Returns quantitative Leave-One-Out (LOO) cross-validation diagnostics (MAE, RMSE, $R^2$, PICP) and out-of-sample prediction residuals.

### `GET /api/surrogate/{config_name}`
Returns 2D grid predictions, 3D scatter observations, 2D uncertainty heatmaps, and 1D marginal slice curves.

### `GET /api/evaluation/{config_name}`
Returns dataset summary, best observed target value, and algorithmic convergence trajectory.

---

## 9. Data Provenance & asteval Expression Engine

All experimental observations are stored persistently in CSV files under `backend/results/data/<protocol_name>.csv`.

When an experiment is submitted, raw measurements are passed to `asteval.Interpreter()`. Derived expressions are calculated in a sandboxed Python execution context, retaining complete raw input data for auditing.

---

## 10. Running & Testing Guide

### Running Backend API Server
```bash
cd backend
..\venv\Scripts\python.exe -m uvicorn src.api.main:app --port 8000 --reload
```

### Running Test Suite
```bash
cd backend
..\venv\Scripts\python.exe -m pytest
```
*38 unit and integration tests verify all acquisition functions, GP surrogate models, LOO diagnostics, Pareto dominance filters, constraint filters, asteval math calculations, and API endpoints.*
