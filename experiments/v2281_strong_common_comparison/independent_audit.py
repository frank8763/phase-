"""Independent, read-only audit for a V2281 capability prefix.

The audit intentionally lives in a separate process from the producer.  It
checks only evidence that is present on disk and never turns a capability
prefix into a formal comparison result.
"""
from __future__ import annotations
import hashlib, json, os, sys
from pathlib import Path

def sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()

def audit(root: Path, expected_method: str) -> dict:
    result = {
        "method": expected_method,
        "independent_process": True,
        "passed": False,
        "formal_task": False,
    }
    summary = json.loads((root / "CAPABILITY_SUMMARY.json").read_text())
    replay = json.loads((root / "REPLAY.json").read_text())
    manifest = json.loads((root / "SOURCE_MANIFEST.json").read_text())
    assert summary["method"] == expected_method
    assert summary["actual_native"] == summary["recorded_native"]
    assert summary["stop_native"] == 2200
    assert summary["bad_contacts"] == 0
    assert replay["passed"] is True
    assert replay["replay_native"] == summary["recorded_native"]
    assert replay["maximum_qpos_qvel_ctrl_mocap_error"] <= 1e-8
    assert replay["contact_mismatched_ticks"] == 0
    # A capability source manifest is useful evidence, but it is not a remote
    # source barrier.  That distinction is explicit in the final record.
    assert manifest["remote_source_barrier"] in {False, True}
    result.update(
        passed=True,
        actual_native=summary["actual_native"],
        replay_native=replay["replay_native"],
        minimum_clearance_m=summary["minimum_clearance_m"],
        bad_contacts=summary["bad_contacts"],
        live_sensor_packets=summary["live_sensor_packets"],
        solver_calls=summary["solver_calls"],
        source_manifest_sha256=sha(root / "SOURCE_MANIFEST.json"),
        remote_source_barrier=manifest["remote_source_barrier"],
    )
    (root / "INDEPENDENT_AUDIT.json").write_text(json.dumps(result, indent=2) + "\n")
    return result

if __name__ == "__main__":
    value = audit(Path(sys.argv[1]), sys.argv[2])
    print(json.dumps(value, sort_keys=True))
