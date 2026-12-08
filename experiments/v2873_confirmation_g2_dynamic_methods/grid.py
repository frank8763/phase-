"""Regenerate a frozen V2852 public grid on the Phase geometry core."""

import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "experiments/v2854_confirmation_input_adapter")]
from experiments.v2854_confirmation_input_adapter import inputs
from experiments.v2854_confirmation_input_adapter.check import raster

if __name__ == "__main__":
    assert os.sched_getaffinity(0) == {4}
    key, out = sys.argv[1:]
    assert key in ("D101", "D301")
    layouts = inputs.read(inputs.DESIGN / "REGISTRATION.json")["layouts"]
    layout, = [row for row in layouts if row["layout_id"] == key]
    pathset = inputs.read(ROOT / "runs/v2854_confirmation_input_adapter/GEOMETRY.json")["results"]["layouts"]
    witness, = [row for row in pathset if row["layout_id"] == key]
    public = inputs.public_inputs(layout, witness["reference_sha256"])
    template = inputs.read(ROOT / inputs.GRID_TEMPLATE)
    grid = {name: template[name] for name in ("origin", "width", "height", "resolution")}
    grid.update(data=raster(public, template), public_input_sha256=inputs.digest(inputs.encode(public)))
    raw = inputs.encode(grid)
    assert inputs.digest(raw) == witness["grid_sha256"]
    target = Path(out) / "INPUTS/drive/PUBLIC_STATIC_GRID.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        assert target.read_bytes() == raw
    else:
        with target.open("xb") as stream:
            stream.write(raw)
