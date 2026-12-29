from __future__ import annotations

import json

from lora_sim.channel import LoRaParams
from lora_sim.cli import main
from lora_sim.linkbudget import estimate, sweep_sf


def test_estimate_is_consistent_with_channel_reference() -> None:
    budget = estimate(LoRaParams(), distance_m=1000.0)
    # 433 MHz, 1 km, n = 2.7: 14 dBm - (25.2 + 81.0) dB = -92.2 dBm.
    assert -93.0 < budget.rssi_dbm < -91.0
    assert budget.link_margin_db > 20.0
    assert budget.max_range_m > 1000.0
    assert 0.0 < budget.success_probability <= 1.0
    assert budget.duty_cycle_pct > 0.0


def test_sweep_sf_trades_range_for_airtime() -> None:
    budgets = sweep_sf(LoRaParams(), distance_m=1000.0)
    assert [budget.sf for budget in budgets] == list(range(7, 13))
    assert budgets[-1].max_range_m > budgets[0].max_range_m
    assert budgets[-1].airtime_s > budgets[0].airtime_s
    assert budgets[-1].sensitivity_dbm < budgets[0].sensitivity_dbm


def test_cli_link_budget_json(capsys) -> None:
    code = main(["link-budget", "--distance", "1000", "--json", "--sweep-sf"])
    assert code == 0
    payload = json.loads(capsys.readouterr().out)
    assert len(payload) == 6
    assert payload[0]["sf"] == 7
    assert payload[-1]["sf"] == 12
