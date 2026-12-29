from __future__ import annotations

import random

import pytest

from lora_sim.channel import SENSITIVITY_DBM, Channel, LoRaParams


def test_sensitivity_matches_sx1276_datasheet() -> None:
    assert LoRaParams(sf=7, bw_khz=125).sensitivity_dbm == SENSITIVITY_DBM[125.0][7] == -123.0
    assert LoRaParams(sf=12, bw_khz=125).sensitivity_dbm == -136.0
    # Wider bandwidth raises noise power, so sensitivity gets worse.
    assert LoRaParams(sf=7, bw_khz=250).sensitivity_dbm == -120.0
    assert LoRaParams(sf=7, bw_khz=500).sensitivity_dbm == -116.0


def test_sensitivity_scales_for_other_bandwidths() -> None:
    # 62.5 kHz is half of 125 kHz: about 3 dB less noise, 3 dB more sensitive.
    assert LoRaParams(sf=9, bw_khz=62.5).sensitivity_dbm == pytest.approx(-132.01, abs=0.01)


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
