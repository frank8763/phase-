"""Bind the three post-brake roots and qualify a bounded next segment."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import sys


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
WAVE = "phase-v2604-vertical-stopped-native-continuation"
SHORT = RUNS / "v2602_vertical_native_2600_pair"
LONG = RUNS / "v2599_vertical_native_matched_commitment"
SHORT_TAG = "phase-v2602-vertical-native-2600-pair"
LONG_TAG = "phase-v2599-vertical-native-matched-commitment"
LABELS = {"RP-CCR": (LONG, LONG_TAG, "west-rp-ccr"), "RPP": (SHORT, SHORT_TAG, "west-rpp"),
          "DWA": (SHORT, SHORT_TAG, "west-dwa")}
DURATIONS = (5, 1600, 2100, 2600, 3400)


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


physical = load(EXP / "v2599_vertical_native_matched_commitment/dispatch.py")


def bind_worker():
    sys.modules["dispatch"] = physical
    return load(physical.HERE / "run.py", "phase_2604_frozen_native_worker")


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for scope in (SHORT, LONG):
        assert (scope / "QUEUE.once").is_file()
        closed(scope)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    record = base.record
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    sources = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py")]
    sources.append(physical.HERE / "dispatch.py")
    inherited = {}
    for scope, tag, label in LABELS.values():
        drive = scope / label / "drive"
        receipt = helper.receipt(f"{tag}-{label}-physical")
        manifest = scope / "SOURCE_READBACK.json"
        reports = [drive / (name + ".json") for name in ("RESULT", *physical.AUDITS)]
        for path in (manifest, *reports):
            binder.bound_git(base, path, receipt)
        assert all(base.read(path)["passed"] for path in reports)
        assert base.read(reports[0])["stop_native"] == physical.STOP
        sources.extend((receipt, manifest, *reports))
        for name, sha in base.read(manifest)["files"].items():
            if name.startswith(("experiments/", "runtime/")) or name in {
                "runs/v1806_dwa_common_phase/REFERENCE_CONFIG.json",
                "runs/v1675_dwa_reference_intake/upstream/PathPlanning/DynamicWindowApproach/dynamic_window_approach.py",
                "runs/v2519_heldout_layout_extension_four_methods/BUILD.json",
                "runs/v2580_vertical_reserved_route_dynamic_transfer/horizontal_west_limit/TASK.json",
            } or Path(name).suffix == ".so":
                assert inherited.get(name, sha) == sha
                inherited[name] = sha
        indexed = indexer.indexed_members(base, receipt, token)
        for name in ("SETUP.json", "INITIAL_STATE.npz", "NATIVE_TRACE.npz", "BODY_COMMANDS.json",
                     "CONTACTS.json.gz", "SENSORS.json.gz"):
            path = drive / "vehicle" / name
            relative = str(path.relative_to(ROOT))
            inherited[relative] = indexed[relative]
    for name, sha in inherited.items():
        assert binder.digest(record, ROOT / name) == sha, name
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    sources = sorted(set(sources))
    remote = OUT / "SOURCE_READBACK.json"
    freeze(base, record, [*sources, once], "Freeze stopped native continuation roots from audited physical tapes", remote, inherited)
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(held)
    try:
        console = helper.invoke(base, "saved", "screen", 720)
    finally:
        with base.locks():
            assert not gate.exists()
            held.rename(gate)
    receipt = helper.publish(base, "readout", OUT, [*sources, once, remote, console, OUT / "OWNED_CHILD"])
    result = OUT / "drive/RESULT.json"
    binder.bound_git(base, result, receipt)
    assert base.read(result)["completed"]


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
