from __future__ import annotations

from pathlib import Path

from lora_sim.cli import main


def test_cli_simulate(tmp_path: Path) -> None:
    out = tmp_path / "sim.csv"
    summary = tmp_path / "sim.json"
    code = main(
        [
            "simulate",
            "--nodes",
            "2",
            "--hours",
            "0.2",
            "--interval",
            "60",
            "--out",
            str(out),
            "--summary",
            str(summary),
        ]
    )
    assert code == 0
    assert out.exists()
    assert summary.exists()
    assert out.read_text(encoding="utf-8").startswith("time_s,node_id,seq")
