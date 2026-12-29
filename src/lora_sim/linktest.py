"""Serial link test for E32 transparent mode: send frames, receive frames, report PDR."""

from __future__ import annotations

import argparse
import csv
import json
import threading
import time
from pathlib import Path
from typing import Any

import serial

from lora_sim.gateway import Gateway
from lora_sim.protocol import (
    DATA_LEN,
    SYNC,
    DataFrame,
    FrameError,
    Reading,
    decode_frame,
    encode_data,
)

SENT_FIELDS = ["seq", "node_id", "sent_at_s"]
RECV_FIELDS = ["status", "node_id", "seq", "recv_at_s"]
PLACEHOLDER_READING = Reading(temperature_c=20.0, humidity_pct=50.0, soil_pct=40.0, battery_mv=3600)


def build_frame(node_id: int, seq: int) -> bytes:
    return encode_data(DataFrame(node_id=node_id, seq=seq, flags=0, reading=PLACEHOLDER_READING))


class FrameStream:
    """Reassembles data frames from a byte stream, resyncing after bad sync or CRC."""

    def __init__(self) -> None:
        self.buffer = bytearray()
        self.bad_frames = 0

    def feed(self, data: bytes) -> list[bytes]:
        self.buffer.extend(data)
        frames: list[bytes] = []
        while True:
            start = self.buffer.find(SYNC)
            if start < 0:
                # Keep the last byte: it may be the first half of a sync word.
                if len(self.buffer) > 1:
                    del self.buffer[:-1]
                break
            if start > 0:
                del self.buffer[:start]
            if len(self.buffer) < DATA_LEN:
                break
            candidate = bytes(self.buffer[:DATA_LEN])
            try:
                decode_frame(candidate)
            except FrameError:
                self.bad_frames += 1
                del self.buffer[: len(SYNC)]
            else:
                frames.append(candidate)
                del self.buffer[:DATA_LEN]
        return frames


def open_port(url: str, baudrate: int, timeout_s: float) -> serial.Serial:
    if "://" in url:
        return serial.serial_for_url(url, timeout=timeout_s)
    return serial.serial_for_url(url, baudrate=baudrate, timeout=timeout_s)


def send_frames(
    port: serial.Serial, *, count: int, interval_s: float, node_id: int
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for seq in range(1, count + 1):
        port.write(build_frame(node_id, seq))
        port.flush()
        rows.append({"seq": seq, "node_id": node_id, "sent_at_s": round(time.time(), 6)})
        if seq < count:
            time.sleep(interval_s)
    return rows


def receive_frames(
    port: serial.Serial,
    *,
    duration_s: float,
    stop: threading.Event | None = None,
    drain_s: float = 2.0,
) -> list[dict[str, Any]]:
    """Read frames until `duration_s` elapses, or until `stop` is set and the
    port stays quiet for `drain_s` (frames may still be in flight after the sender ends)."""
    stream = FrameStream()
    gateway = Gateway()
    rows: list[dict[str, Any]] = []
    bad_before = 0
    last_data = time.time()
    deadline = last_data + duration_s
    while time.time() < deadline:
        data = port.read(64)
        if not data:
            if stop is not None and stop.is_set() and time.time() - last_data >= drain_s:
                break
            continue
        last_data = time.time()
        for frame_bytes in stream.feed(data):
            _, is_new = gateway.process(frame_bytes, time.time())
            frame = decode_frame(frame_bytes)
            assert isinstance(frame, DataFrame)
            rows.append(
                {
                    "status": "ok" if is_new else "duplicate",
                    "node_id": frame.node_id,
                    "seq": frame.seq,
                    "recv_at_s": round(time.time(), 6),
                }
            )
        if stream.bad_frames > bad_before:
            for _ in range(stream.bad_frames - bad_before):
                rows.append(
                    {"status": "bad", "node_id": "", "seq": "", "recv_at_s": round(time.time(), 6)}
                )
            bad_before = stream.bad_frames
    return rows


def report(sent_rows: list[dict[str, Any]], recv_rows: list[dict[str, Any]]) -> dict[str, Any]:
    sent_keys = {(int(row["node_id"]), int(row["seq"])) for row in sent_rows}
    sent_at = {(int(row["node_id"]), int(row["seq"])): float(row["sent_at_s"]) for row in sent_rows}
    first_recv: dict[tuple[int, int], float] = {}
    duplicates = 0
    bad = 0
    for row in recv_rows:
        if row["status"] == "bad":
            bad += 1
            continue
        key = (int(row["node_id"]), int(row["seq"]))
        if key in first_recv:
            duplicates += 1
        else:
            first_recv[key] = float(row["recv_at_s"])
    received = len(set(first_recv) & sent_keys)
    latencies = sorted(
        recv_at - sent_at[key] for key, recv_at in first_recv.items() if key in sent_at
    )
    p95_index = min(len(latencies) - 1, round(0.95 * (len(latencies) - 1))) if latencies else 0
    return {
        "sent": len(sent_keys),
        "received": received,
        "pdr": round(received / len(sent_keys), 6) if sent_keys else 0.0,
        "duplicates": duplicates,
        "bad_frames": bad,
        "latency_samples": len(latencies),
        "mean_latency_s": round(sum(latencies) / len(latencies), 6) if latencies else 0.0,
        "p95_latency_s": round(latencies[p95_index], 6) if latencies else 0.0,
    }


def read_csv(path: str | Path) -> list[dict[str, Any]]:
    with Path(path).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(rows: list[dict[str, Any]], fieldnames: list[str], path: str | Path) -> None:
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def run_both(
    send_port: serial.Serial,
    recv_port: serial.Serial,
    *,
    count: int,
    interval_s: float,
    node_id: int,
    drain_s: float = 2.0,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Send on one port while receiving on another; returns (sent_rows, recv_rows)."""
    stop = threading.Event()
    result: dict[str, list[dict[str, Any]]] = {}

    def sender() -> None:
        try:
            result["sent"] = send_frames(
                send_port, count=count, interval_s=interval_s, node_id=node_id
            )
        finally:
            stop.set()

    thread = threading.Thread(target=sender)
    thread.start()
    recv_rows = receive_frames(
        recv_port, duration_s=count * interval_s + 60.0, stop=stop, drain_s=drain_s
    )
    thread.join()
    return result["sent"], recv_rows


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="lora-linktest", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    send = sub.add_parser("send", help="send data frames over a serial port")
    send.add_argument("--port", required=True, help="serial port, e.g. COM3 or loop://")
    send.add_argument("--baud", type=int, default=9600)
    send.add_argument("--count", type=int, default=100)
    send.add_argument("--interval", type=float, default=1.0)
    send.add_argument("--node-id", type=int, default=1)
    send.add_argument("--out", type=Path, default=Path("output/sent.csv"))

    recv = sub.add_parser("recv", help="receive data frames from a serial port")
    recv.add_argument("--port", required=True, help="serial port, e.g. COM4 or loop://")
    recv.add_argument("--baud", type=int, default=9600)
    recv.add_argument("--duration", type=float, default=120.0)
    recv.add_argument("--out", type=Path, default=Path("output/recv.csv"))

    both = sub.add_parser("both", help="send on one port and receive on another at once")
    both.add_argument("--send-port", required=True)
    both.add_argument("--recv-port", required=True)
    both.add_argument("--baud", type=int, default=9600)
    both.add_argument("--count", type=int, default=100)
    both.add_argument("--interval", type=float, default=1.0)
    both.add_argument("--node-id", type=int, default=1)
    both.add_argument("--sent-out", type=Path, default=Path("output/sent.csv"))
    both.add_argument("--recv-out", type=Path, default=Path("output/recv.csv"))

    report_parser = sub.add_parser("report", help="compute PDR from sent/received CSV files")
    report_parser.add_argument("--sent", type=Path, default=Path("output/sent.csv"))
    report_parser.add_argument("--received", type=Path, default=Path("output/recv.csv"))
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "send":
        with open_port(args.port, args.baud, timeout_s=1.0) as port:
            rows = send_frames(
                port, count=args.count, interval_s=args.interval, node_id=args.node_id
            )
        write_csv(rows, SENT_FIELDS, args.out)
        print(json.dumps({"sent": len(rows), "out": str(args.out)}, ensure_ascii=False))
    elif args.command == "recv":
        with open_port(args.port, args.baud, timeout_s=0.2) as port:
            rows = receive_frames(port, duration_s=args.duration)
        write_csv(rows, RECV_FIELDS, args.out)
        print(json.dumps({"received_rows": len(rows), "out": str(args.out)}, ensure_ascii=False))
    elif args.command == "both":
        with (
            open_port(args.send_port, args.baud, timeout_s=1.0) as send_port,
            open_port(args.recv_port, args.baud, timeout_s=0.2) as recv_port,
        ):
            sent_rows, recv_rows = run_both(
                send_port,
                recv_port,
                count=args.count,
                interval_s=args.interval,
                node_id=args.node_id,
            )
        write_csv(sent_rows, SENT_FIELDS, args.sent_out)
        write_csv(recv_rows, RECV_FIELDS, args.recv_out)
        print(json.dumps(report(sent_rows, recv_rows), ensure_ascii=False, indent=2))
    else:
        summary = report(read_csv(args.sent), read_csv(args.received))
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
