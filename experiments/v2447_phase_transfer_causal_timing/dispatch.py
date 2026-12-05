"""Bind the measured transfer runs and archive the full fixed timing grid."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP = ROOT / "experiments"
RUNS = ROOT / "runs"
OUT = RUNS / "v2447_phase_transfer_causal_timing"
PARENT = RUNS / "v2446_a_phase_noise_transfer"
CASE = "visible_crossing_A"
ARMS = ("stationary", "active")
WAVE = "phase-v2447-phase-transfer-causal-timing"
PRIOR_WAVE = "phase-v2446-a-phase-noise-transfer"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(PARENT)
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    binding = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    shared = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    shared.OUT, shared.HERE, shared.WAVE = OUT, HERE, WAVE
    api = base.transport_api

    def describe(route, *, value=None):
        if route == f"{base.record.API}/releases":
            value["body"] = "Phase measured A1 phase/seed transfer timing grid with zero new integration."
        return api(route, value=value)

    base.transport_api = describe
    record = base.record
    record.transport.api = base.transport_api
    summary = helper.receipt(PRIOR_WAVE+"-summary")
    ledger, tasks = PARENT / "ASSIGNMENTS.json", PARENT / "TASKS.json"
    for path in (ledger, tasks):
        binding.bound_git(base, path, summary)
    state = base.read(ledger)
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    anchors = [ledger, tasks, summary]
    hashes = {}
    for arm in ARMS:
        assert state[arm]["classification"] == "safety_refusal"
        receipt = helper.receipt(PRIOR_WAVE+f"-{arm}-physical")
        assert base.read(receipt)["release_id"] == state[arm]["release"]
        scope = PARENT / arm
        drive = scope / CASE / "NAVIGATE/drive"
        metadata = [drive / name for name in ("RESULT.json", "REPLAY.json", "INDEPENDENT_AUDIT.json",
                    "TRAJECTORY_AUDIT.json", "PAIR_ENTRY_AUDIT.json", "ACTIVE_OBSERVATION.jsonl")]
        metadata.extend((scope / "PREFLIGHT.json", scope / "SOURCE_READBACK.json"))
        for item in metadata:
            binding.bound_git(base, item, receipt)
        for item in metadata[1:5]:
            assert base.read(item)["passed"]
        assert base.read(drive / "RESULT.json")["stop_native"] == 2200
        for path, digest in base.read(scope / "SOURCE_READBACK.json")["files"].items():
            assert binding.digest(record, ROOT / path) == digest, path
            assert hashes.setdefault(path, digest) == digest, path
        archive = shared.indexed_members(base, receipt, token)
        for name in ("SETUP.json", "SENSORS.json.gz", "BODY_COMMANDS.json", "NATIVE_TRACE.npz"):
            path = drive / "vehicle" / name
            relative = str(path.relative_to(ROOT))
            assert binding.digest(record, path) == archive[relative]
            assert hashes.setdefault(relative, archive[relative]) == archive[relative]
        anchors.extend((receipt, *metadata))
    source = [HERE / name for name in ("PROTOCOL.md", "screen.py", "dispatch.py")]
    source.extend(anchors)
    once, proof = OUT / "QUEUE.once", OUT / "SOURCE_READBACK.json"
    with base.locks():
        with once.open("x") as stream:
            stream.write(datetime.now(timezone.utc).isoformat()+"\n")
        record.sync(source, "Freeze four fixed observed roots of the shifted A1 causal pair")
        returned = record.readback(source)
        for name, digest in returned["files"].items():
            assert hashes.setdefault(name, digest) == digest
        record.save(proof, record.transport.encoded({"commit": returned["commit"], "files": hashes}))
    console = shared.compute(base)
    result = OUT / "drive/RESULT.json"
    passed = False
    if result.is_file():
        data = base.read(result)
        passed = [(row["arm"], [value["native_tick"] for value in row["rows"]]) for row in data["cases"]] == [
            (arm, [3750, 4000, 4250, 4500]) for arm in ARMS]
    helper.publish(base, "readout", OUT, [*source, once, proof, console, OUT / "OWNED_CHILD"])
    assert passed


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
