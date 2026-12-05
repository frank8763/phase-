"""Freeze and close the two retimed arms on the unchanged shifted condition."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import time


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP = ROOT / "experiments"
RUNS = ROOT / "runs"
OUT = RUNS / "v2448_phase_transfer_earlier_pair"
PARENT = RUNS / "v2446_a_phase_noise_transfer"
SCREEN = RUNS / "v2447_phase_transfer_causal_timing"
WAVE = "phase-v2448-phase-transfer-earlier-pair"
ARMS = ("stationary", "active")
CASE = "visible_crossing_A"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def bind(base, helper, binding):
    record = base.record
    receipt = helper.receipt("phase-v2447-phase-transfer-causal-timing-readout")
    original = SCREEN / "SOURCE_READBACK.json"
    result = SCREEN / "drive/RESULT.json"
    for path in (result, original):
        binding.bound_git(base, path, receipt)
    checked = []
    for case in base.read(result)["cases"]:
        row = next(item for item in case["rows"] if item["native_tick"] == 3750)
        chosen = next(action for action in row["actions"] if action["pulse_native"] == 3400)
        checked.append((case["arm"], chosen["admitted"]))
    assert checked == [("stationary", False), ("active", True)]
    frozen = dict(base.read(original)["files"])
    assert all(binding.digest(record, ROOT / name) == value for name, value in frozen.items())
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    anchors = [result, original, receipt]
    for arm in ARMS:
        scope = PARENT / arm
        previous = helper.receipt(f"phase-v2446-a-phase-noise-transfer-{arm}-physical")
        entries = indexer.indexed_members(base, previous, token)
        vehicle = scope / CASE / "NAVIGATE/drive/vehicle"
        for path in (vehicle / "INITIAL_STATE.npz", vehicle / "CONTACTS.json.gz", scope / "CANDIDATE_TASKS.json",
                     scope / "PREFLIGHT.json", scope / "REGISTERED_CERTIFICATES.json"):
            relative = str(path.relative_to(ROOT))
            assert binding.digest(record, path) == entries[relative]
            assert frozen.setdefault(relative, entries[relative]) == entries[relative]
        anchors.append(previous)
    return frozen, anchors


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    deadline = time.monotonic()+2640
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(SCREEN)
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    binding = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    physical = load(EXP / "v2439_a_causal_paired_navigation/dispatch.py")
    api = base.transport_api

    def describe(route, *, value=None):
        if route == f"{base.record.API}/releases":
            value["body"] = "Phase paired earlier checkpoint on the original +2 s observation transfer condition."
        return api(route, value=value)

    base.transport_api = describe
    record = base.record
    record.transport.api = base.transport_api
    inherited, anchors = bind(base, helper, binding)
    source = [HERE / name for name in ("PROTOCOL.md", "run.py", "audit.py", "dispatch.py")]
    source.extend(EXP / name for name in ("v2446_a_phase_noise_transfer/continuation.py",
        "v2439_a_causal_paired_navigation/run.py", "v2439_a_causal_paired_navigation/dispatch.py",
        "v2421_a_active_view_capture/audit.py", "v2352_online_entry_trace_validation/screen.py",
        "v2372_b_allocator_exact_audit/audit.py"))
    source.extend(anchors)
    once = OUT / "QUEUE.once"
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    state = {arm: {"classification": "unexecuted"} for arm in ARMS}
    closures = []
    with base.locks():
        with once.open("x") as stream:
            stream.write(datetime.now(timezone.utc).isoformat()+"\n")
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    try:
        for arm in ARMS:
            if time.monotonic()+1020 > deadline:
                break
            directory = OUT / arm
            directory.mkdir()
            paths = [directory / name for name in ("CANDIDATE_TASKS.json", "PREFLIGHT.json", "REGISTERED_CERTIFICATES.json")]
            for path in paths:
                record.save(path, (PARENT / arm / path.name).read_bytes())
            attachments = [*source, *paths, once]
            proof = directory / "SOURCE_READBACK.json"
            with base.locks():
                record.sync(attachments, f"Freeze the earlier-transfer {arm} arm at native 3750")
                readback = record.readback(attachments)
                files = dict(inherited)
                for name, digest in readback["files"].items():
                    assert files.setdefault(name, digest) == digest
                record.save(proof, record.transport.encoded({"commit": readback["commit"], "files": files}))
            closures.extend(physical.archive_arm(base, helper, binding, arm, directory,
                            [*attachments, proof], state[arm], deadline))
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
        record.save(OUT / "ASSIGNMENTS.json", record.transport.encoded(state))
    summary = OUT / "SUMMARY"
    record.save(summary / "drive/RESULT.json", record.transport.encoded({
        "arms": state, "checkpoint_native": 3750, "new_formal_tasks": 0,
    }))
    child = OUT / "OWNED_CHILD"
    helper.publish(base, "summary", summary,
                   [OUT / "ASSIGNMENTS.json", once, *([child] if child.is_file() else []), *closures])


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
