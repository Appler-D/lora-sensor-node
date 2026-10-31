"""CLI for the LoRa sensor network simulator."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from lora_sim.protocol import FrameError, decode_frame
from lora_sim.simulation import SimulationConfig, simulate, write_csv, write_json


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="lora-sim")
    sub = parser.add_subparsers(dest="command", required=True)

    sim = sub.add_parser("simulate", help="run a network simulation")
    sim.add_argument("--nodes", type=int, default=10)
    sim.add_argument("--hours", type=float, default=24.0)
    sim.add_argument("--interval", type=float, default=60.0)
    sim.add_argument("--seed", type=int, default=7)
    sim.add_argument("--distance", type=float, default=1000.0)
    sim.add_argument("--retries", type=int, default=2)
    sim.add_argument("--sf", type=int, default=7)
    sim.add_argument("--tx-power", type=float, default=14.0)
    sim.add_argument("--battery-mah", type=float, default=2000.0)
    sim.add_argument("--out", type=Path, default=Path("output/sim.csv"))
    sim.add_argument("--summary", type=Path, default=Path("output/sim.json"))

    decode = sub.add_parser("decode", help="decode a hex frame")
    decode.add_argument("hex", help="hex bytes, e.g. AA5501...")
    return parser


def _cmd_simulate(args: argparse.Namespace) -> int:
    config = SimulationConfig(
        nodes=args.nodes,
        hours=args.hours,
        interval_s=args.interval,
        seed=args.seed,
        distance_m=args.distance,
        retries=args.retries,
        sf=args.sf,
        tx_power_dbm=args.tx_power,
        battery_mah=args.battery_mah,
    )
    result = simulate(config)
    write_csv(result["rows"], args.out)
    write_json(result["summary"], args.summary)
    print(json.dumps(result["summary"], ensure_ascii=False, indent=2))
    print(f"saved {args.out} and {args.summary}")
    return 0


def _cmd_decode(args: argparse.Namespace) -> int:
    try:
        data = bytes.fromhex(args.hex)
        frame = decode_frame(data)
    except (ValueError, FrameError) as exc:
        print(f"lora-sim: {exc}", file=sys.stderr)
        return 1
    print(frame)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "simulate":
            return _cmd_simulate(args)
        if args.command == "decode":
            return _cmd_decode(args)
        parser.error(f"unknown command: {args.command}")
        return 2
    except KeyboardInterrupt:
        return 130
    except Exception as exc:
        print(f"lora-sim: {exc}", file=sys.stderr)
        return 1
