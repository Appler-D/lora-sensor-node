"""Discrete-time network simulation: nodes, channel, retries, gateway, energy."""

from __future__ import annotations

import csv
import json
import random
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from lora_sim.channel import Channel, LoRaParams
from lora_sim.gateway import Gateway
from lora_sim.node import NodeConfig, NodeState, SensorModel
from lora_sim.protocol import DataFrame, encode_data


@dataclass(frozen=True, slots=True)
class SimulationConfig:
    nodes: int = 10
    hours: float = 24.0
    interval_s: float = 60.0
    seed: int = 7
    distance_m: float = 1000.0
    retries: int = 2
    sf: int = 7
    tx_power_dbm: float = 14.0
    frequency_mhz: float = 433.0
    battery_mah: float = 2000.0
    timestep_s: float = 1.0
    retry_backoff_s: float = 2.0
    # A frame overlapping a weaker frame still decodes when it is stronger
    # by this margin; this is a modeling assumption, not a datasheet value.
    capture_margin_db: float = 6.0

    def __post_init__(self) -> None:
        if not 1 <= self.nodes <= 250:
            raise ValueError("nodes must be 1..250")
        if self.hours <= 0:
            raise ValueError("hours must be positive")
        if self.interval_s <= 0:
            raise ValueError("interval_s must be positive")
        if self.timestep_s <= 0:
            raise ValueError("timestep_s must be positive")
        if self.retries < 0:
            raise ValueError("retries must be >= 0")
        if self.frequency_mhz <= 0:
            raise ValueError("frequency_mhz must be positive")
        if self.capture_margin_db < 0:
            raise ValueError("capture_margin_db must be >= 0")


def _mean(values: list[float], default: float = 0.0) -> float:
    return sum(values) / len(values) if values else default


def _p95(values: list[float], default: float = 0.0) -> float:
    if not values:
        return default
    ordered = sorted(values)
    index = min(len(ordered) - 1, round(0.95 * (len(ordered) - 1)))
    return ordered[index]


def resolve_overlap(
    rssi_dbm: float, overlapping_rssi: list[float], capture_margin_db: float
) -> tuple[bool, bool]:
    """Return (collision, captured) for a frame that starts while others are on air."""
    collision = bool(overlapping_rssi)
    captured = collision and rssi_dbm - max(overlapping_rssi) >= capture_margin_db
    return collision, captured


def simulate(config: SimulationConfig) -> dict[str, Any]:
    rng = random.Random(config.seed)
    channel = Channel(
        LoRaParams(
            sf=config.sf, tx_power_dbm=config.tx_power_dbm, frequency_mhz=config.frequency_mhz
        ),
        rng,
    )
    gateway = Gateway()
    nodes: list[NodeState] = []
    for index in range(config.nodes):
        node_config = NodeConfig(
            node_id=index + 1,
            interval_s=config.interval_s,
            retries=config.retries,
            distance_m=config.distance_m,
            battery_mah=config.battery_mah,
        )
        nodes.append(
            NodeState(
                config=node_config,
                sensor=SensorModel(config.seed + index + 1),
                next_tx=rng.uniform(0.0, config.interval_s),
            )
        )

    duration_s = int(config.hours * 3600)
    # node_id -> (transmission end time, RSSI) of the frame still on air.
    active: dict[int, tuple[float, float]] = {}
    rows: list[dict[str, Any]] = []
    total_airtime_s = 0.0

    def attempt(node: NodeState, now: float, new_reading: bool) -> None:
        nonlocal total_airtime_s
        if node.pending_reading is None:
            return
        frame = DataFrame(
            node_id=node.config.node_id,
            seq=node.seq,
            flags=0,
            reading=node.pending_reading,
        )
        encoded = encode_data(frame)
        link = channel.transmit(node.config.distance_m, len(encoded))
        overlapping_rssi = [
            rssi
            for other, (end, rssi) in active.items()
            if other != node.config.node_id and end > now + 1e-9
        ]
        active[node.config.node_id] = (now + link.airtime_s, link.rssi_dbm)
        total_airtime_s += link.airtime_s

        collision, captured = resolve_overlap(
            link.rssi_dbm, overlapping_rssi, config.capture_margin_db
        )

        node.attempts += 1
        node.attempts_this_reading += 1
        node.rssis.append(link.rssi_dbm)
        node.snrs.append(link.snr_db)
        if collision:
            node.collisions += 1
        if captured:
            node.captured += 1

        sensor_energy = 0.0
        if new_reading:
            sensor_energy = (
                node.config.sensor_current_ma
                / 1000.0
                * node.config.supply_v
                * node.config.sensor_time_s
            )
        active_energy = node.config.active_current_ma / 1000.0 * node.config.supply_v * 0.05
        tx_energy = node.config.tx_current_ma / 1000.0 * node.config.supply_v * link.airtime_s
        rx_energy = node.config.rx_current_ma / 1000.0 * node.config.supply_v * 0.05
        node.energy_j += sensor_energy + active_energy + tx_energy + rx_energy

        success = link.success and (not collision or captured)
        latency_value: float | str = ""
        if success and node.first_attempt is not None:
            latency_value = round(now - node.first_attempt, 3)
        if success:
            _, is_new = gateway.process(encoded, now)
            if is_new:
                node.delivered += 1
                if node.first_attempt is not None:
                    node.latencies.append(now - node.first_attempt)
            node.pending = False
            node.pending_reading = None
            node.retries_left = 0
            node.first_attempt = None
            node.next_tx = now + config.interval_s
        elif node.retries_left > 0:
            node.pending = True
            node.retries_left -= 1
            node.retries += 1
            node.retry_at = now + config.retry_backoff_s
        else:
            node.pending = False
            node.pending_reading = None
            node.first_attempt = None
            node.next_tx = now + config.interval_s

        rows.append(
            {
                "time_s": round(now, 3),
                "node_id": node.config.node_id,
                "seq": node.seq,
                "attempt": node.attempts_this_reading,
                "rssi_dbm": round(link.rssi_dbm, 3),
                "snr_db": round(link.snr_db, 3),
                "collision": int(collision),
                "captured": int(captured),
                "success": int(success),
                "latency_s": latency_value,
            }
        )

    t = 0.0
    while t <= duration_s:
        for node in nodes:
            if node.pending and t >= node.retry_at:
                attempt(node, t, new_reading=False)
            elif not node.pending and t >= node.next_tx:
                node.readings += 1
                node.seq = (node.seq + 1) & 0xFFFF
                node.pending_reading = node.sensor.next()
                node.first_attempt = t
                node.retries_left = node.config.retries
                node.attempts_this_reading = 0
                attempt(node, t, new_reading=True)
        t += config.timestep_s

    for node in nodes:
        node.energy_j += node.config.sleep_current_ma / 1000.0 * node.config.supply_v * duration_s

    node_summaries = []
    for node in nodes:
        avg_current_ma = (
            node.energy_j / (duration_s * node.config.supply_v) * 1000.0 if duration_s > 0 else 0.0
        )
        battery_life_days = (
            node.config.battery_mah / avg_current_ma / 24.0 if avg_current_ma > 0 else 0.0
        )
        node_summaries.append(
            {
                "node_id": node.config.node_id,
                "readings": node.readings,
                "delivered": node.delivered,
                "pdr": round(node.delivered / node.readings, 6) if node.readings else 0.0,
                "attempts": node.attempts,
                "retries": node.retries,
                "collisions": node.collisions,
                "captured": node.captured,
                "mean_latency_s": round(_mean(node.latencies), 3),
                "p95_latency_s": round(_p95(node.latencies), 3),
                "mean_rssi_dbm": round(_mean(node.rssis), 3),
                "mean_snr_db": round(_mean(node.snrs), 3),
                "energy_j": round(node.energy_j, 3),
                "avg_current_ma": round(avg_current_ma, 4),
                "battery_life_days": round(battery_life_days, 1),
            }
        )

    total_readings = sum(node.readings for node in nodes)
    total_delivered = sum(node.delivered for node in nodes)
    all_latencies = [latency for node in nodes for latency in node.latencies]
    all_rssis = [rssi for node in nodes for rssi in node.rssis]
    all_snrs = [snr for node in nodes for snr in node.snrs]
    total_energy = sum(node.energy_j for node in nodes)
    avg_battery_life = _mean([item["battery_life_days"] for item in node_summaries])
    summary: dict[str, Any] = {
        "config": asdict(config),
        "total_readings": total_readings,
        "delivered": total_delivered,
        "pdr": round(total_delivered / total_readings, 6) if total_readings else 0.0,
        "attempts": sum(node.attempts for node in nodes),
        "retries": sum(node.retries for node in nodes),
        "collisions": sum(node.collisions for node in nodes),
        "captured": sum(node.captured for node in nodes),
        "mean_latency_s": round(_mean(all_latencies), 3),
        "p95_latency_s": round(_p95(all_latencies), 3),
        "mean_rssi_dbm": round(_mean(all_rssis), 3),
        "mean_snr_db": round(_mean(all_snrs), 3),
        "duty_cycle_pct": round(total_airtime_s / (duration_s * config.nodes) * 100.0, 4),
        "energy_j": round(total_energy, 3),
        "mean_battery_life_days": round(avg_battery_life, 1),
        "nodes": node_summaries,
    }
    return {"summary": summary, "rows": rows}


def write_csv(rows: list[dict[str, Any]], path: str | Path) -> None:
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "time_s",
                "node_id",
                "seq",
                "attempt",
                "rssi_dbm",
                "snr_db",
                "collision",
                "captured",
                "success",
                "latency_s",
            ],
        )
        writer.writeheader()
        writer.writerows(rows)


def write_json(summary: dict[str, Any], path: str | Path) -> None:
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
