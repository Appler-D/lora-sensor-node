"""Simplified LoRa channel model for reproducible experiments."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class LoRaParams:
    frequency_mhz: float = 868.0
    tx_power_dbm: float = 14.0
    sf: int = 7
    bw_khz: float = 125.0
    cr: int = 1
    preamble_s: float = 0.02
    noise_floor_dbm: float = -120.0
    path_loss_exp: float = 2.7
    shadow_sigma_db: float = 4.0

    def __post_init__(self) -> None:
        if not 7 <= self.sf <= 12:
            raise ValueError("sf must be 7..12")
        if self.bw_khz <= 0:
            raise ValueError("bandwidth must be positive")
        if not 1 <= self.cr <= 4:
            raise ValueError("cr must be 1..4")

    @property
    def sensitivity_dbm(self) -> float:
        return -123.0 - (self.sf - 7) * 2.5

    @property
    def bitrate_bps(self) -> float:
        bw_hz = self.bw_khz * 1000.0
        return self.sf * bw_hz / (2**self.sf) * (4.0 / (4.0 + self.cr))

    def airtime_s(self, payload_bytes: int) -> float:
        return self.preamble_s + payload_bytes * 8.0 / self.bitrate_bps


@dataclass(frozen=True, slots=True)
class LinkResult:
    success: bool
    rssi_dbm: float
    snr_db: float
    airtime_s: float
    path_loss_db: float


class Channel:
    def __init__(self, params: LoRaParams, rng: random.Random) -> None:
        self.params = params
        self.rng = rng

    def path_loss_db(self, distance_m: float) -> float:
        distance = max(1.0, distance_m)
        base = 31.2 + 10.0 * self.params.path_loss_exp * math.log10(distance)
        return base + self.rng.gauss(0.0, self.params.shadow_sigma_db)

    def rssi_dbm(self, distance_m: float) -> float:
        return self.params.tx_power_dbm - self.path_loss_db(distance_m)

    def success_probability(self, rssi_dbm: float) -> float:
        margin = rssi_dbm - self.params.sensitivity_dbm
        return 1.0 / (1.0 + math.exp(-margin / 2.0))

    def transmit(self, distance_m: float, payload_bytes: int) -> LinkResult:
        path_loss = self.path_loss_db(distance_m)
        rssi = self.params.tx_power_dbm - path_loss
        snr = rssi - self.params.noise_floor_dbm
        airtime = self.params.airtime_s(payload_bytes)
        success = self.rng.random() < self.success_probability(rssi)
        return LinkResult(success, rssi, snr, airtime, path_loss)
