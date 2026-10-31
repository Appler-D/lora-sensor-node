from __future__ import annotations

from pathlib import Path

from lora_sim.sweep import sweep


def test_sweep_outputs(tmp_path: Path) -> None:
    rows = sweep(
        sf_values=(7, 12),
        distances_m=(1000.0, 10000.0),
        nodes=2,
        hours=0.1,
        interval_s=60.0,
        out_csv=tmp_path / "sweep.csv",
        out_json=tmp_path / "sweep.json",
    )
    assert len(rows) == 4
    assert {row["sf"] for row in rows} == {7, 12}
    assert all(0.0 <= row["pdr"] <= 1.0 for row in rows)
    assert (tmp_path / "sweep.csv").exists()
    assert (tmp_path / "sweep.json").exists()
