"""CLI for the LoRa sensor network simulator."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from lora_sim.channel import LoRaParams
from lora_sim.linkbudget import LinkBudget, estimate, sweep_sf
from lora_sim.protocol import DATA_LEN, FrameError, decode_frame
from lora_sim.simulation import SimulationConfig, simulate, write_csv, write_json
from lora_sim.sweep import sweep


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
    sim.add_argument("--freq", type=float, default=433.0)
    sim.add_argument("--battery-mah", type=float, default=2000.0)
    sim.add_argument("--capture-margin-db", type=float, default=6.0)
    sim.add_argument("--out", type=Path, default=Path("output/sim.csv"))
    sim.add_argument("--summary", type=Path, default=Path("output/sim.json"))

    budget = sub.add_parser("link-budget", help="estimate LoRa link budget and range")
    budget.add_argument("--distance", type=float, default=1000.0)
    budget.add_argument("--sf", type=int, default=7)
    budget.add_argument("--bw", type=float, default=125.0)
    budget.add_argument("--cr", type=int, default=1)
    budget.add_argument("--tx-power", type=float, default=14.0)
    budget.add_argument("--freq", type=float, default=433.0)
    budget.add_argument("--frame-bytes", type=int, default=DATA_LEN + 4)
    budget.add_argument("--interval", type=float, default=60.0)
    budget.add_argument("--tx-gain", type=float, default=0.0)
    budget.add_argument("--rx-gain", type=float, default=0.0)
    budget.add_argument("--extra-loss", type=float, default=0.0)
    budget.add_argument("--fade-margin", type=float, default=10.0)
    budget.add_argument("--path-loss-exp", type=float, default=2.7)
    budget.add_argument("--noise-floor", type=float, default=-120.0)
    budget.add_argument("--sweep-sf", action="store_true")
    budget.add_argument("--json", action="store_true")

    decode = sub.add_parser("decode", help="decode a hex frame")
    decode.add_argument("hex", help="hex bytes, e.g. AA5501...")

    sweep_parser = sub.add_parser("sweep", help="sweep SF and distance")
    sweep_parser.add_argument("--sf", nargs="+", type=int, default=[7, 9, 12])
    sweep_parser.add_argument(
        "--distances", nargs="+", type=float, default=[1000.0, 5000.0, 10000.0]
    )
    sweep_parser.add_argument("--nodes", type=int, default=5)
    sweep_parser.add_argument("--hours", type=float, default=6.0)
    sweep_parser.add_argument("--interval", type=float, default=60.0)
    sweep_parser.add_argument("--freq", type=float, default=433.0)
    sweep_parser.add_argument("--seed", type=int, default=7)
    sweep_parser.add_argument("--out", type=Path, default=Path("output/sweep.csv"))
    sweep_parser.add_argument("--summary", type=Path, default=Path("output/sweep.json"))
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
        frequency_mhz=args.freq,
        battery_mah=args.battery_mah,
        capture_margin_db=args.capture_margin_db,
    )
    result = simulate(config)
    write_csv(result["rows"], args.out)
    write_json(result["summary"], args.summary)
    print(json.dumps(result["summary"], ensure_ascii=False, indent=2))
    print(f"saved {args.out} and {args.summary}")
    return 0


def _format_budget(budget: LinkBudget) -> str:
    coding_rate = f"4/{4 + budget.cr}"
    rows = [
        ("distance_m", f"{budget.distance_m:.1f}"),
        ("frequency_mhz", f"{budget.frequency_mhz:.1f}"),
        ("sf", str(budget.sf)),
        ("bw_khz", f"{budget.bw_khz:.1f}"),
        ("coding_rate", coding_rate),
        ("bitrate_bps", f"{budget.bitrate_bps:.1f}"),
        ("tx_power_dbm", f"{budget.tx_power_dbm:.1f}"),
        ("path_loss_db", f"{budget.path_loss_db:.2f}"),
        ("rssi_dbm", f"{budget.rssi_dbm:.2f}"),
        ("snr_db", f"{budget.snr_db:.2f}"),
        ("sensitivity_dbm", f"{budget.sensitivity_dbm:.2f}"),
        ("link_margin_db", f"{budget.link_margin_db:.2f}"),
        ("max_range_m", f"{budget.max_range_m:.1f}"),
        ("airtime_s", f"{budget.airtime_s:.4f}"),
        ("duty_cycle_pct", f"{budget.duty_cycle_pct:.3f}"),
        ("success_probability", f"{budget.success_probability:.4f}"),
    ]
    width = max(len(name) for name, _ in rows)
    return "\n".join(f"{name:<{width}}  {value}" for name, value in rows)


def _format_sweep(budgets: list[LinkBudget]) -> str:
    header = (
        f"{'SF':>3}  {'bitrate_bps':>12}  {'sens_dbm':>9}  "
        f"{'airtime_s':>9}  {'max_range_m':>12}  {'margin_db':>10}"
    )
    lines = [header]
    for budget in budgets:
        lines.append(
            f"{budget.sf:>3}  {budget.bitrate_bps:>12.1f}  "
            f"{budget.sensitivity_dbm:>9.2f}  {budget.airtime_s:>9.4f}  "
            f"{budget.max_range_m:>12.1f}  {budget.link_margin_db:>10.2f}"
        )
    return "\n".join(lines)


def _cmd_link_budget(args: argparse.Namespace) -> int:
    params = LoRaParams(
        frequency_mhz=args.freq,
        tx_power_dbm=args.tx_power,
        sf=args.sf,
        bw_khz=args.bw,
        cr=args.cr,
        noise_floor_dbm=args.noise_floor,
        path_loss_exp=args.path_loss_exp,
    )
    kwargs = {
        "distance_m": args.distance,
        "frame_bytes": args.frame_bytes,
        "interval_s": args.interval,
        "tx_gain_dbi": args.tx_gain,
        "rx_gain_dbi": args.rx_gain,
        "extra_loss_db": args.extra_loss,
        "fade_margin_db": args.fade_margin,
    }
    budgets = sweep_sf(params, **kwargs) if args.sweep_sf else [estimate(params, **kwargs)]
    if args.json:
        payload = [budget.as_dict() for budget in budgets]
        print(json.dumps(payload if args.sweep_sf else payload[0], ensure_ascii=False, indent=2))
    elif args.sweep_sf:
        print(_format_sweep(budgets))
    else:
        print(_format_budget(budgets[0]))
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


def _cmd_sweep(args: argparse.Namespace) -> int:
    rows = sweep(
        args.sf,
        args.distances,
        nodes=args.nodes,
        hours=args.hours,
        interval_s=args.interval,
        frequency_mhz=args.freq,
        seed=args.seed,
        out_csv=args.out,
        out_json=args.summary,
    )
    for row in rows:
        print(
            f"SF{row['sf']:>2} {row['distance_m']:>7.0f}m  "
            f"PDR={row['pdr']:.3f}  lat={row['mean_latency_s']:.2f}s  "
            f"RSSI={row['mean_rssi_dbm']:.1f}  battery={row['mean_battery_life_days']:.0f}d"
        )
    print(f"saved {args.out} and {args.summary}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "simulate":
            return _cmd_simulate(args)
        if args.command == "link-budget":
            return _cmd_link_budget(args)
        if args.command == "decode":
            return _cmd_decode(args)
        if args.command == "sweep":
            return _cmd_sweep(args)
        parser.error(f"unknown command: {args.command}")
        return 2
    except KeyboardInterrupt:
        return 130
    except Exception as exc:
        print(f"lora-sim: {exc}", file=sys.stderr)
        return 1
