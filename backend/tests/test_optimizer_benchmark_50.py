import json

import numpy as np
import pytest

from experiments.benchmark_optimizer_50 import (
    _family_bootstrap_interval,
    _families,
    _reference_scale,
    _run_baseline,
    _wilson_interval,
    make_benchmark_cases,
    make_locked_benchmark_cases,
)


def test_benchmark_suite_has_50_cases_with_known_optima():
    cases = make_benchmark_cases()

    assert len(cases) == 50
    assert len({case.name for case in cases}) == 50
    assert {case.direction for case in cases} == {"minimize", "maximize"}

    for case in cases:
        assert float(case.loss(np.asarray(case.center))) == pytest.approx(0.0, abs=1e-8)
        assert _reference_scale(case) > 0


def test_function_family_optima_match_reference_values():
    for family in _families():
        value = float(family.evaluate(np.asarray(family.optimum)))
        assert value == pytest.approx(family.optimum_value, abs=1e-6)


def test_locked_benchmark_uses_unseen_function_families():
    cases = make_locked_benchmark_cases()

    assert len(cases) == 15
    assert {case.family.name for case in cases} == {
        "goldstein_price",
        "matyas",
        "bohachevsky",
    }
    assert not {case.family.name for case in cases}.intersection(
        family.name for family in _families()
    )
    for family in {case.family for case in cases}:
        assert float(family.evaluate(np.asarray(family.optimum))) == pytest.approx(
            family.optimum_value, abs=1e-8
        )


def test_random_and_space_filling_baselines_use_fixed_budget():
    case = make_benchmark_cases()[0]

    random_result = _run_baseline(case, "random", seed=1000, total_evaluations=8)
    random_repeat = _run_baseline(case, "random", seed=1000, total_evaluations=8)
    lhs_result = _run_baseline(case, "space_filling", seed=1000, total_evaluations=8)

    assert random_result["regret_trajectory"] == random_repeat["regret_trajectory"]
    for method, result in (("random", random_result), ("space_filling", lhs_result)):
        assert result["method"] == method
        assert result["evaluations"] == 8
        assert result["recommendations"] == 3
        assert len(json.loads(result["regret_trajectory"])) == 4
        assert result["normalized_regret"] >= 0


def test_family_bootstrap_resamples_function_families():
    results = [
        {"family": "easy", "success": True},
        {"family": "easy", "success": True},
        {"family": "hard", "success": False},
        {"family": "hard", "success": False},
    ]

    lower, upper = _family_bootstrap_interval(results, resamples=1000, seed=4)

    assert lower == pytest.approx(0.0, abs=1e-12)
    assert upper == pytest.approx(1.0, abs=1e-12)


def test_wilson_interval_matches_known_48_of_50_rate():
    lower, upper = _wilson_interval(48, 50)

    assert lower == pytest.approx(0.865, abs=0.001)
    assert upper == pytest.approx(0.989, abs=0.001)
