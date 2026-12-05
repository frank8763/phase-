"""Dispatch a remote-qualified second A sensing capture."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import subprocess
import time


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP = ROOT / "experiments"
RUNS = ROOT / "runs"
OUT = RUNS / "v2441_second_a_active_observation"
REFERENCE = RUNS / "v2362_crossing_a_second_visible_reference"
WAVE = "phase-v2441-second-a-active-observation"
CASE = "visible_crossing_A"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    limit = time.monotonic()+1210
    previous = RUNS / "v2440_a_b_matched_readout"
    while not (previous / "QUEUE_EXIT").is_file():
        assert time.monotonic()+950 < limit
        assert subprocess.run(["systemctl", "--user", "is-active", "--quiet",
            "phase-v2440-a-b-matched-readout"]).returncode == 0
        time.sleep(5)
    assert (previous / "QUEUE_EXIT").read_text().strip() == "0"
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    bind = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    screen = RUNS / "v2420_a_active_observation_admission"
    measured = screen / "drive/RESULT.json"
    manifest = screen / "SOURCE_READBACK.json"
    screen_receipt = helper.receipt("phase-v2420-a-active-observation-admission-readout")
    for path in (measured, manifest):
        bind.bound_git(base, path, screen_receipt)
    immutable = dict(base.read(manifest)["files"])
    record = base.record
    record.transport.api = base.transport_api
    assert all(bind.digest(record, ROOT / name) == digest for name, digest in immutable.items())
    item = next(case for case in base.read(measured)["cases"] if case["source"] == REFERENCE.name)
    assert not item["requests"]["500"]["passed"] and item["requests"]["250"]["passed"]
    params = RUNS / "v2363_crossing_a_second_paired_commitment"
    old = helper.receipt("phase-v2363-second-a-pair-short")
    for name in ("PREFLIGHT.json", "CANDIDATE_TASKS.json"):
        bind.bound_git(base, params / name, old)
        record.save(OUT / name, (params / name).read_bytes())
    reference = helper.receipt("phase-v2362-crossing-a-second-visible-reference")
    source_tasks = REFERENCE / "TASKS.json"
    bind.bound_git(base, source_tasks, reference)
    assert base.read(OUT / "CANDIDATE_TASKS.json")["tasks"]["visible_crossing_B"] == base.read(source_tasks)["tasks"][CASE]
    initial = OUT / "INITIAL_CERTIFICATE.json"
    record.save(initial, record.transport.encoded(item["requests"]["250"]["proof"]))
    code = [HERE / name for name in ("PROTOCOL.md", "run.py", "audit.py", "dispatch.py")]
    source = [*code, initial, screen_receipt, measured, manifest, old, reference,
              OUT / "PREFLIGHT.json", OUT / "CANDIDATE_TASKS.json",
              EXP / "v2421_a_active_view_capture/run.py", EXP / "v2421_a_active_view_capture/audit.py"]
    once = OUT / "QUEUE.once"
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    proof = OUT / "SOURCE_READBACK.json"
    with base.locks():
        with once.open("x") as stream:
            stream.write(datetime.now(timezone.utc).isoformat()+"\n")
        record.sync(source, "Freeze the second A 250-step active observation and retained stop")
        git = record.readback(source)
        for name, digest in git["files"].items():
            assert immutable.setdefault(name, digest) == digest, name
        record.save(proof, record.transport.encoded({"commit": git["commit"], "files": immutable}))
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    try:
        checkout = lambda stage, secs: helper.invoke(base, "second", stage, secs)
        console = checkout("preflight", 75)
        entry = OUT / "ENTRY"
        (entry / "drive").mkdir(parents=True)
        rehearsal = OUT / "REHEARSAL_RESULT.json"
        qualified = rehearsal.is_file() and base.read(rehearsal)["passed"]
        record.save(entry / "drive/RESULT.json", record.transport.encoded({"passed": qualified, "new_physical_steps": 0}))
        payload = [*source, console, proof, once]
        receipts = helper.publish(base, "qualification", entry, [*payload, *([rehearsal] if qualified else [])])
        assert qualified and time.monotonic()+830 < limit
        bind.bound_git(base, rehearsal, receipts)
        admission = OUT / "ADMISSION_READBACK.json"
        record.save(admission, record.transport.encoded({"rehearsal_sha256": bind.digest(record, rehearsal)}))
        console = checkout("capture", 720)
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
    scope = OUT / CASE / "PEEK"
    drive = scope / "drive"
    paths = [drive / name for name in ("ACTIVE_OBSERVATION.jsonl", "SOURCE_MANIFEST.json")]
    helper.publish(base, "capture", scope, [*payload, console, receipts, admission, OUT / "OWNED_CHILD",
                                          *(path for path in paths if path.is_file())])
    assert (drive / "RESULT.json").is_file() and base.read(drive / "TRAJECTORY_AUDIT.json")["passed"]


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
