from __future__ import annotations

from lora_sim.simulation import SimulationConfig, simulate


def test_simulation_runs_and_reports_metrics() -> None:
    config = SimulationConfig(nodes=3, hours=1, interval_s=60, seed=7)
    result = simulate(config)
    summary = result["summary"]
    assert summary["total_readings"] > 0
    assert 0.0 <= summary["pdr"] <= 1.0
    assert summary["attempts"] >= summary["total_readings"]
    assert len(summary["nodes"]) == 3
    assert summary["mean_battery_life_days"] > 0
    assert result["rows"], "simulation should produce attempt rows"


def test_simulation_is_deterministic() -> None:
    config = SimulationConfig(nodes=3, hours=1, interval_s=60, seed=11)
    first = simulate(config)["summary"]
    second = simulate(config)["summary"]
    assert first["total_readings"] == second["total_readings"]
    assert first["pdr"] == second["pdr"]
    assert first["attempts"] == second["attempts"]


def test_bad_config() -> None:
    import pytest

    with pytest.raises(ValueError):
        SimulationConfig(nodes=0)
    with pytest.raises(ValueError):
        SimulationConfig(hours=0)
