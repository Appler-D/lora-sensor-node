"""Parameter sweep for SF and distance."""

from __future__ import annotations

import csv
import json
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from lora_sim.simulation import SimulationConfig, simulate

FIELDNAMES = [
    "sf",
    "distance_m",
    "frequency_mhz",
    "pdr",
    "mean_latency_s",
    "mean_rssi_dbm",
    "mean_snr_db",
    "mean_battery_life_days",
    "duty_cycle_pct",
    "retries",
    "collisions",
    "captured",
]


def sweep(
    sf_values: Iterable[int] = (7, 9, 12),
    distances_m: Iterable[float] = (1000.0, 5000.0, 10000.0),
    *,
    nodes: int = 5,
    hours: float = 6.0,
    interval_s: float = 60.0,
    frequency_mhz: float = 433.0,
    seed: int = 7,
    out_csv: str | Path | None = None,
    out_json: str | Path | None = None,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for sf in sf_values:
        for distance in distances_m:
            config = SimulationConfig(
                nodes=nodes,
                hours=hours,
                interval_s=interval_s,
                seed=seed,
                distance_m=float(distance),
                sf=sf,
                frequency_mhz=frequency_mhz,
            )
            summary = simulate(config)["summary"]
            rows.append(
                {
                    "sf": sf,
                    "distance_m": float(distance),
                    "frequency_mhz": frequency_mhz,
                    "pdr": summary["pdr"],
                    "mean_latency_s": summary["mean_latency_s"],
                    "mean_rssi_dbm": summary["mean_rssi_dbm"],
                    "mean_snr_db": summary["mean_snr_db"],
                    "mean_battery_life_days": summary["mean_battery_life_days"],
                    "duty_cycle_pct": summary["duty_cycle_pct"],
                    "retries": summary["retries"],
                    "collisions": summary["collisions"],
                    "captured": summary["captured"],
                }
            )

    if out_csv is not None:
        output = Path(out_csv)
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=FIELDNAMES)
            writer.writeheader()
            writer.writerows(rows)
    if out_json is not None:
        output = Path(out_json)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    return rows
