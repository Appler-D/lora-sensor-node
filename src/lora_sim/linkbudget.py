"""Deterministic LoRa link-budget and range estimates for planning."""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, replace
from typing import Any

from lora_sim.channel import LoRaParams
from lora_sim.protocol import DATA_LEN

DEFAULT_FRAME_BYTES = DATA_LEN + 4


def free_space_path_loss_db(distance_m: float, frequency_mhz: float) -> float:
    """Free-space path loss in dB for isotropic antennas."""
    if distance_m <= 0:
        raise ValueError("distance_m must be positive")
    if frequency_mhz <= 0:
        raise ValueError("frequency_mhz must be positive")
    distance_km = distance_m / 1000.0
    return 32.44 + 20.0 * math.log10(distance_km) + 20.0 * math.log10(frequency_mhz)


def path_loss_db(distance_m: float, params: LoRaParams) -> float:
    """Log-distance path loss referenced to the free-space loss at 1 m."""
    if params.path_loss_exp <= 0:
        raise ValueError("path_loss_exp must be positive")
    reference = free_space_path_loss_db(1.0, params.frequency_mhz)
    return reference + 10.0 * params.path_loss_exp * math.log10(max(1.0, distance_m))


def _logistic(value: float) -> float:
    if value >= 0.0:
        return 1.0 / (1.0 + math.exp(-value))
    exp_value = math.exp(value)
    return exp_value / (1.0 + exp_value)


@dataclass(frozen=True, slots=True)
class LinkBudget:
    distance_m: float
    frequency_mhz: float
    sf: int
    bw_khz: float
    cr: int
    tx_power_dbm: float
    tx_gain_dbi: float
    rx_gain_dbi: float
    extra_loss_db: float
    path_loss_db: float
    rssi_dbm: float
    noise_floor_dbm: float
    snr_db: float
    sensitivity_dbm: float
    link_margin_db: float
    max_range_m: float
    airtime_s: float
    duty_cycle_pct: float
    success_probability: float
    bitrate_bps: float

    def as_dict(self) -> dict[str, float | int]:
        return asdict(self)


def estimate(
    params: LoRaParams,
    *,
    distance_m: float,
    frame_bytes: int = DEFAULT_FRAME_BYTES,
    interval_s: float = 60.0,
    tx_gain_dbi: float = 0.0,
    rx_gain_dbi: float = 0.0,
    extra_loss_db: float = 0.0,
    fade_margin_db: float = 10.0,
) -> LinkBudget:
    """Estimate one link at a fixed distance without shadow fading.

    `fade_margin_db` is the planning margin reserved for shadowing and
    implementation loss; it reduces the maximum range but not the reported
    RSSI or link margin at `distance_m`.
    """
    if distance_m <= 0:
        raise ValueError("distance_m must be positive")
    if frame_bytes <= 0:
        raise ValueError("frame_bytes must be positive")
    if interval_s <= 0:
        raise ValueError("interval_s must be positive")
    if fade_margin_db < 0:
        raise ValueError("fade_margin_db must be >= 0")

    loss = path_loss_db(distance_m, params)
    rssi = params.tx_power_dbm + tx_gain_dbi + rx_gain_dbi - extra_loss_db - loss
    sensitivity = params.sensitivity_dbm
    margin = rssi - sensitivity
    airtime = params.airtime_s(frame_bytes)

    reference_loss = free_space_path_loss_db(1.0, params.frequency_mhz)
    allowed_loss = (
        params.tx_power_dbm
        + tx_gain_dbi
        + rx_gain_dbi
        - extra_loss_db
        - sensitivity
        - fade_margin_db
    )
    range_exponent = (allowed_loss - reference_loss) / (10.0 * params.path_loss_exp)

    return LinkBudget(
        distance_m=distance_m,
        frequency_mhz=params.frequency_mhz,
        sf=params.sf,
        bw_khz=params.bw_khz,
        cr=params.cr,
        tx_power_dbm=params.tx_power_dbm,
        tx_gain_dbi=tx_gain_dbi,
        rx_gain_dbi=rx_gain_dbi,
        extra_loss_db=extra_loss_db,
        path_loss_db=loss,
        rssi_dbm=rssi,
        noise_floor_dbm=params.noise_floor_dbm,
        snr_db=rssi - params.noise_floor_dbm,
        sensitivity_dbm=sensitivity,
        link_margin_db=margin,
        max_range_m=10.0**range_exponent,
        airtime_s=airtime,
        duty_cycle_pct=airtime / interval_s * 100.0,
        success_probability=_logistic(margin / 2.0),
        bitrate_bps=params.bitrate_bps,
    )


def sweep_sf(params: LoRaParams, **kwargs: Any) -> list[LinkBudget]:
    """Estimate the same link for spreading factors 7 through 12."""
    return [estimate(replace(params, sf=sf), **kwargs) for sf in range(7, 13)]
