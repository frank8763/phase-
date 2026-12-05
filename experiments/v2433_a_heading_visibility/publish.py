"""Publish the finished fixed-heading geometry and bind its measured inputs."""
import importlib.util
import os
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP = ROOT / "experiments"
RUNS = ROOT / "runs"
OUT = RUNS / "v2433_a_heading_visibility"
WAVE = "phase-v2433-a-heading-visibility"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(OUT)
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    publisher = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    publisher.OUT, publisher.HERE, publisher.WAVE = OUT, HERE, WAVE
    publisher.configure(base, helper)
    base.record.transport.api = base.transport_api

    receipt = helper.receipt("phase-v2427-a-late-measurement-comparison-readout")
    manifest = RUNS / "v2427_a_late_measurement_comparison/SOURCE_READBACK.json"
    assert publisher.bound_git(base, manifest, receipt)["release_id"] == 470685977
    hashes = base.read(manifest)["files"]
    result = base.read(OUT / "drive/RESULT.json")
    assert result["new_physical_steps"] == result["new_formal_tasks"] == 0
    assert [case["arm"] for case in result["cases"]] == ["stationary", "active"]
    for case in result["cases"]:
        source = RUNS / "v2426_a_late_paired_observation" / case["arm"] / "visible_crossing_A/PEEK/drive/vehicle"
        assert len(case["rows"]) == 5 and all(len(row["offsets"]) == 5 for row in case["rows"])
        scan = source / "SENSORS.json.gz"
        assert case["source_scan_sha256"] == hashes[str(scan.relative_to(ROOT))]
        for path in (scan, source / "SETUP.json"):
            assert publisher.digest(base.record, path) == hashes[str(path.relative_to(ROOT))]

    payload = [HERE / name for name in ("PROTOCOL.md", "screen.py", "publish.py")]
    payload.extend(OUT / name for name in ("QUEUE.once", "OWNED_CHILD", "QUEUE_EXIT"))
    helper.publish(base, "readout", OUT, [*payload, manifest, receipt])


if __name__ == "__main__":
    main()
