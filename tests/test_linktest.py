from __future__ import annotations

from pathlib import Path

from lora_sim.linktest import (
    FrameStream,
    build_frame,
    main,
    open_port,
    receive_frames,
    report,
    run_both,
    send_frames,
)
from lora_sim.protocol import decode_frame


def corrupt_crc(frame: bytes) -> bytes:
    bad = bytearray(frame)
    bad[-1] ^= 0xFF
    return bytes(bad)


def test_frame_stream_resyncs_after_garbage_and_bad_crc() -> None:
    stream = FrameStream()
    good = build_frame(1, 1)
    frames = stream.feed(b"\x00\xff" + good[:5])
    frames += stream.feed(good[5:] + corrupt_crc(good) + build_frame(1, 2))
    assert [decode_frame(frame).seq for frame in frames] == [1, 2]
    assert stream.bad_frames == 1


def test_loopback_receives_every_frame() -> None:
    with open_port("loop://", 9600, timeout_s=0.2) as port:
        sent = send_frames(port, count=20, interval_s=0.0, node_id=1)
        received = receive_frames(port, duration_s=0.5)
    summary = report(sent, received)
    assert summary["sent"] == 20
    assert summary["received"] == 20
    assert summary["pdr"] == 1.0
    assert summary["duplicates"] == 0
    assert summary["bad_frames"] == 0
    assert summary["latency_samples"] == 20
    assert summary["mean_latency_s"] >= 0.0


def test_bad_frames_are_counted_and_dropped() -> None:
    with open_port("loop://", 9600, timeout_s=0.2) as port:
        sent = send_frames(port, count=2, interval_s=0.0, node_id=1)
        port.write(corrupt_crc(build_frame(1, 3)))
        port.flush()
        received = receive_frames(port, duration_s=0.3)
    summary = report(sent, received)
    assert summary["bad_frames"] == 1
    assert summary["received"] == 2
    assert summary["pdr"] == 1.0


def test_duplicates_are_counted_and_deduplicated() -> None:
    with open_port("loop://", 9600, timeout_s=0.2) as port:
        send_frames(port, count=5, interval_s=0.0, node_id=1)
        send_frames(port, count=5, interval_s=0.0, node_id=1)
        received = receive_frames(port, duration_s=0.5)
    sent = [{"seq": seq, "node_id": 1, "sent_at_s": 0.0} for seq in range(1, 6)]
    summary = report(sent, received)
    assert summary["received"] == 5
    assert summary["duplicates"] == 5
    assert summary["pdr"] == 1.0


def test_run_both_on_shared_loopback() -> None:
    with open_port("loop://", 9600, timeout_s=0.2) as port:
        sent, received = run_both(port, port, count=10, interval_s=0.0, node_id=2, drain_s=0.0)
    assert report(sent, received)["pdr"] == 1.0


def test_cli_report_from_csv(tmp_path: Path, capsys) -> None:
    with open_port("loop://", 9600, timeout_s=0.2) as port:
        sent = send_frames(port, count=3, interval_s=0.0, node_id=1)
        received = receive_frames(port, duration_s=0.3)
    sent_path = tmp_path / "sent.csv"
    recv_path = tmp_path / "recv.csv"
    sent_path.write_text(
        "seq,node_id,sent_at_s\n"
        + "".join(f"{r['seq']},{r['node_id']},{r['sent_at_s']}\n" for r in sent),
        encoding="utf-8",
    )
    recv_path.write_text(
        "status,node_id,seq,recv_at_s\n"
        + "".join(f"ok,{r['node_id']},{r['seq']},{r['recv_at_s']}\n" for r in received),
        encoding="utf-8",
    )
    assert main(["report", "--sent", str(sent_path), "--received", str(recv_path)]) == 0
    out = capsys.readouterr().out
    assert '"pdr": 1.0' in out
