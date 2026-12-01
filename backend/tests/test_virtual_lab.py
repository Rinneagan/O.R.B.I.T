"""Tests for the Virtual Lab simulators, DoE starter, CSV import, budget summary, and OFAT benchmark."""

from pathlib import Path
from src.desktop import service
from src.simulation.virtual_lab import evaluate_custom_expression


def test_list_lab_simulators():
    sims = service.list_lab_simulators()
    assert len(sims) >= 4
    ids = {s["id"] for s in sims}
    assert "battery_electrolyte" in ids
    assert "thermal_heat_exchanger" in ids
    assert "catalytic_reaction" not in ids
    assert "moringa_coagulation" not in ids


def test_simulate_single_trial_all_builtin():
    for sim in service.list_lab_simulators():
        params = {}
        for p in sim["parameters"]:
            if p["type"] == "categorical":
                params[p["name"]] = p["categories"][0]
            else:
                params[p["name"]] = (p["bounds"][0] + p["bounds"][1]) / 2.0
        res = service.simulate_single_trial(sim["id"], params, noise_scale=0.5, seed=123)
        assert "value" in res
        assert "true_value" in res


def test_custom_expression_simulator():
    res = evaluate_custom_expression("2 * x + y", {"x": 5.0, "y": 3.0}, noise_std=0.0)
    assert res["true_value"] == 13.0
    assert res["value"] == 13.0


def test_run_virtual_campaign_with_ofat_and_failures():
    res = service.run_virtual_campaign(
        simulator_id="battery_electrolyte",
        initial_trials=3,
        bo_steps=3,
        batch_size=1,
        noise_scale=0.5,
        failure_rate=0.1,
        seed=7,
    )
    assert res["status"] == "success"
    assert res["totalTrials"] == 6
    assert len(res["boTrajectory"]) == 6
    assert len(res["randomTrajectory"]) == 6
    assert len(res["ofatTrajectory"]) == 6
    assert res["moneySaved"] > 0
    assert res["hoursSaved"] > 0


def test_campaign_summary_and_interactive_surrogate():
    created = service.create_protocol(
        name="temp_virtual_lab_summary",
        parameters=[
            {"name": "x", "type": "continuous", "bounds": [0.0, 1.0]},
            {"name": "y", "type": "continuous", "bounds": [0.0, 1.0]},
        ],
        objective={"name": "response", "direction": "maximize"},
    )
    try:
        config_name = created["filename"]
        summary = service.get_campaign_summary(config_name)
        assert "budgetSpent" in summary
        assert "moneySaved" in summary
        assert "stoppingAdvice" in summary

        detail = service.get_protocol_detail(config_name)
        cont = [p["name"] for p in detail["parameters"] if p["type"] in ("continuous", "integer")]
        surr = service.get_surrogate_model(config_name, x_param=cont[1], y_param=cont[0])
        assert surr["status"] == "insufficient_data"
    finally:
        service.delete_protocol(created["filename"])


def test_multi_objective_doe_and_csv_import(tmp_path: Path):
    temp_name = "temp_test_revamp_study"
    temp_file = f"{temp_name}.yaml"
    try:
        res = service.create_protocol(
            name=temp_name,
            parameters=[
                {"name": "Temp", "type": "continuous", "bounds": [20.0, 80.0], "units": "C"},
                {"name": "Conc", "type": "continuous", "bounds": [1.0, 10.0], "units": "M"},
            ],
            objectives=[
                {"name": "Yield", "direction": "maximize"},
                {"name": "Cost", "direction": "minimize"},
            ],
            cost_per_trial=200.0,
            hours_per_trial=3.0,
            budget_limit=5000.0,
        )
        assert res["filename"] == temp_file

        cands = service.generate_starter_design(temp_file, n_trials=4, simulate=False, seed=42)
        assert len(cands) == 4

        csv_path = tmp_path / "import_test.csv"
        csv_path.write_text("Temp,Conc,Yield,Cost,Status\n50.0,5.0,88.5,120.0,Completed\n", encoding="utf-8")
        imported = service.import_csv(temp_file, str(csv_path))
        assert imported == 1

        detail = service.get_protocol_detail(temp_file)
        assert len(detail["objectives"]) == 2
        assert len(detail["log"]) == 5
    finally:
        try:
            service.delete_protocol(temp_file)
        except Exception:
            pass
