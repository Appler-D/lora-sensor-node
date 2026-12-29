from __future__ import annotations

import pytest

from lora_sim.simulation import SimulationConfig, resolve_overlap, simulate


def test_resolve_overlap_rules() -> None:
    assert resolve_overlap(-100.0, [], 6.0) == (False, False)
    assert resolve_overlap(-100.0, [-90.0], 6.0) == (True, False)
    assert resolve_overlap(-90.0, [-100.0], 6.0) == (True, True)
    assert resolve_overlap(-95.0, [-100.0], 6.0) == (True, False)
    assert resolve_overlap(-100.0, [-100.0], 0.0) == (True, True)


def test_capture_effect_only_adds_deliveries() -> None:
    def run(margin_db: float) -> dict:
        config = SimulationConfig(
            nodes=100,
            hours=0.015,
            interval_s=60,
            seed=3,
            distance_m=1000.0,
            retries=0,
            sf=12,
            timestep_s=2.0,
            capture_margin_db=margin_db,
        )
        return simulate(config)["summary"]

    without = run(1e9)
    with_capture = run(0.0)
    assert without["collisions"] > 0
    assert without["captured"] == 0
    assert with_capture["captured"] > 0
    assert with_capture["pdr"] > without["pdr"]
    assert with_capture["collisions"] == without["collisions"]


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
    with pytest.raises(ValueError):
        SimulationConfig(frequency_mhz=0)


def test_frequency_changes_rssi() -> None:
    def mean_rssi(frequency_mhz: float) -> float:
        config = SimulationConfig(
            nodes=20, hours=0.015, interval_s=60, seed=5, retries=0, frequency_mhz=frequency_mhz
        )
        return simulate(config)["summary"]["mean_rssi_dbm"]

    # One attempt per node and the same shadowing draws, so the only difference
    # is free-space loss: 20*log10(868/433) dB.
    assert mean_rssi(433.0) - mean_rssi(868.0) == pytest.approx(6.04, abs=0.02)
