"""Sensor model and per-node state for the simulation."""

from __future__ import annotations

import random
from dataclasses import dataclass, field

from lora_sim.protocol import Reading


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


class SensorModel:
    def __init__(self, seed: int) -> None:
        self.rng = random.Random(seed)
        self.temperature = 22.0
        self.humidity = 55.0
        self.soil = 40.0

    def next(self) -> Reading:
        self.temperature = _clamp(self.temperature + self.rng.gauss(0.0, 0.05), -20.0, 60.0)
        self.humidity = _clamp(self.humidity + self.rng.gauss(0.0, 0.20), 10.0, 95.0)
        self.soil = _clamp(self.soil + self.rng.gauss(0.0, 0.30), 5.0, 95.0)
        return Reading(
            temperature_c=round(self.temperature, 2),
            humidity_pct=round(self.humidity, 2),
            soil_pct=round(self.soil, 2),
            battery_mv=3600,
        )


@dataclass(frozen=True, slots=True)
class NodeConfig:
    node_id: int
    interval_s: float = 60.0
    retries: int = 2
    distance_m: float = 1000.0
    battery_mah: float = 2000.0
    sleep_current_ma: float = 0.02
    active_current_ma: float = 10.0
    tx_current_ma: float = 120.0
    rx_current_ma: float = 10.0
    sensor_current_ma: float = 5.0
    sensor_time_s: float = 0.02
    supply_v: float = 3.6

    def __post_init__(self) -> None:
        if not 1 <= self.node_id <= 255:
            raise ValueError("node_id must be 1..255")
        if self.interval_s <= 0:
            raise ValueError("interval_s must be positive")
        if self.retries < 0:
            raise ValueError("retries must be >= 0")


@dataclass(slots=True)
class NodeState:
    config: NodeConfig
    sensor: SensorModel
    next_tx: float
    seq: int = 0
    pending: bool = False
    retries_left: int = 0
    retry_at: float = 0.0
    first_attempt: float | None = None
    pending_reading: Reading | None = None
    attempts_this_reading: int = 0
    energy_j: float = 0.0
    readings: int = 0
    delivered: int = 0
    attempts: int = 0
    retries: int = 0
    collisions: int = 0
    captured: int = 0
    latencies: list[float] = field(default_factory=list)
    rssis: list[float] = field(default_factory=list)
    snrs: list[float] = field(default_factory=list)
