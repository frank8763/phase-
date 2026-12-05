"""Verify saved command timing, stop tail and task identity in a separate process."""
import json
from pathlib import Path
import sys

import numpy as np


def main(root):
    capability = json.loads((root / "CAPABILITY_SUMMARY.json").read_text())
    commands = json.loads((root / "vehicle/BODY_COMMANDS.json").read_text())
    normal = capability["normal_native"]
    assert normal % 5 == 0 and len(commands) == normal + 2200
    with (root / "DECISIONS.jsonl").open() as journal:
        rows = [json.loads(line) for line in journal]
    if rows and rows[-1]["kind"] == "TERMINAL_REFUSAL":
        assert rows.pop()["native_tick"] == normal
    assert len(rows) == normal // 5
    with np.load(root / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as trace:
        assert np.isfinite(trace["qpos"]).all()
        assert len(trace["qpos"]) == len(commands)
        assert float(np.min(trace["clearance"])) >= 0.15 - 1e-8
        assert np.max(np.abs(trace["time"] - 0.01 * np.arange(1,len(commands)+1))) <= 1e-8
        speed = np.linalg.norm(trace["qvel"][:, :2], axis=1)
    for i, row in enumerate(rows):
        tick = 5*i
        assert row["native_tick"] == tick
        if tick:
            assert abs(row["planar_speed_m_s"] - speed[tick-1]) <= 1e-12
        expected = row["command"]
        assert all(c[1:3] == expected for c in commands[tick:tick+5])
        if row["kind"] != "APPLY":
            assert expected == [0,0]
    assert all(c[1:3] == [0,0] for c in commands[normal:])
    (root / "TRACE_AUDIT.json").write_text(json.dumps({
        "passed": True, "native_rows": len(commands), "decisions": len(rows), "stop_native": 2200
    }, indent=2) + "\n")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
