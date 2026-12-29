"""Simplified LoRa channel model for reproducible experiments."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

# LoRa receiver sensitivity in dBm (typical) from the Semtech SX1276/77/78/79
# datasheet Rev. 7 p.20, RFS_L*_HF rows: Band 1 (862-960 MHz), highest LNA gain,
# LnaBoost, split Rx/Tx path. The datasheet gives no Band 2 (433 MHz) values at
# 125 kHz, so these are a conservative choice for the 433 MHz E32 module.
SENSITIVITY_DBM: dict[float, dict[int, float]] = {
    125.0: {7: -123.0, 8: -126.0, 9: -129.0, 10: -132.0, 11: -133.0, 12: -136.0},
    250.0: {7: -120.0, 8: -123.0, 9: -125.0, 10: -128.0, 11: -130.0, 12: -133.0},
    500.0: {7: -116.0, 8: -119.0, 9: -122.0, 10: -125.0, 11: -128.0, 12: -130.0},
}


def free_space_path_loss_db(distance_m: float, frequency_mhz: float) -> float:
    """Free-space path loss in dB for isotropic antennas."""
    if distance_m <= 0:
        raise ValueError("distance_m must be positive")
    if frequency_mhz <= 0:
        raise ValueError("frequency_mhz must be positive")
    distance_km = distance_m / 1000.0
    return 32.44 + 20.0 * math.log10(distance_km) + 20.0 * math.log10(frequency_mhz)


@dataclass(frozen=True, slots=True)
class LoRaParams:
    frequency_mhz: float = 433.0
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
        table = SENSITIVITY_DBM.get(self.bw_khz)
        if table is not None:
            return table[self.sf]
        # Noise power scales with bandwidth, so shift the 125 kHz table.
        return SENSITIVITY_DBM[125.0][self.sf] + 10.0 * math.log10(self.bw_khz / 125.0)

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
        base = free_space_path_loss_db(1.0, self.params.frequency_mhz)
        loss = base + 10.0 * self.params.path_loss_exp * math.log10(distance)
        return loss + self.rng.gauss(0.0, self.params.shadow_sigma_db)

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
