from __future__ import annotations

import random

from lora_sim.channel import Channel, LoRaParams


def test_near_has_higher_rssi() -> None:
    channel = Channel(LoRaParams(), random.Random(1))
    near = channel.rssi_dbm(100.0)
    far = channel.rssi_dbm(10_000.0)
    assert near > far


def test_sf12_is_more_sensitive_and_slower() -> None:
    sf7 = LoRaParams(sf=7)
    sf12 = LoRaParams(sf=12)
    assert sf12.sensitivity_dbm < sf7.sensitivity_dbm
    assert sf12.airtime_s(17) > sf7.airtime_s(17)


def test_success_probability_monotonic() -> None:
    channel = Channel(LoRaParams(), random.Random(1))
    weak = channel.success_probability(-130.0)
    strong = channel.success_probability(-90.0)
    assert 0.0 <= weak < strong <= 1.0


def test_transmit_returns_values() -> None:
    channel = Channel(LoRaParams(), random.Random(1))
    result = channel.transmit(1000.0, 17)
    assert result.airtime_s > 0
    assert result.path_loss_db > 0
    assert -200.0 < result.rssi_dbm < 50.0
    assert 0.0 <= channel.success_probability(result.rssi_dbm) <= 1.0
