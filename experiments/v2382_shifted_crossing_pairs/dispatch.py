"""Execute the two unused prospective shifted-location pairs to verified closure."""
from datetime import datetime, timezone
import importlib.util
import json
import os
from pathlib import Path
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUNS = ROOT / "runs"
OUT = RUNS / "v2382_shifted_crossing_pairs"
PARENT = RUNS / "v2381_shifted_crossing_references"
KEY = "visible_crossing_B"
CASES = ("minus30", "plus30")
ARMS = ("SHORT", "LONG")
TAG = "phase-v2382-shifted-crossing-pair"


def verify_parent(base, driver, case):
    record = base.record
    parent = PARENT / case
    reference = driver.receipt(f"phase-v2381-shifted-crossing-{case}-reference")
    observer = driver.receipt(f"phase-v2381-shifted-crossing-{case}-observation")
    observation = parent / "OBSERVATION/drive/RESULT.json"
    assert base.read(observation)["first_checked_common_short_certificate"] is not None
    for receipt, local in ((reference, parent / "TASKS.json"), (observer, observation)):
        proof = base.read(receipt)
        assert proof["verified_members"] > 0
        assert record.transport.sha(local.read_bytes()) == proof["git_readback"]["files"][str(local.relative_to(ROOT))]
    receipt = base.read(reference)
    release = base.transport_api(f"{record.API}/releases/{receipt['release_id']}")
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    asset, = [item for item in release["assets"] if item["name"] == "ROUND.INDEX.json"]
    raw = record.get_bytes(asset, token)
    assert record.transport.sha(raw) == receipt["index_sha256"]
    index = json.loads(raw)
    assert index["sha256"] == receipt["archive_sha256"]
    prefix = parent / KEY / "REFERENCE/drive/vehicle"
    inputs = [str((prefix / name).relative_to(ROOT)) for name in (
        "SETUP.json", "INITIAL_STATE.npz", "NATIVE_TRACE.npz", "BODY_COMMANDS.json", "SENSORS.json.gz")]
    members = {row["name"]: row for row in index["members"]}
    bound = {name: members[name]["sha256"] for name in inputs}
    assert all(record.transport.sha((ROOT / name).read_bytes()) == value for name, value in bound.items())
    actual = OUT / case / "ACTUAL_REFERENCE_INPUTS.json"
    record.save(actual, record.transport.encoded(bound))
    return [reference, observer, observation, actual]


def run_case(case, state, source, base, driver, deadline):
    record = base.record
    out = OUT / case
    out.mkdir(exist_ok=False)
    task = out / "CANDIDATE_TASKS.json"
    record.save(task, (PARENT / case / "TASKS.json").read_bytes())
    source = [*source, task, *verify_parent(base, driver, case)]
    proof = out / "SOURCE_READBACK.json"
    with base.locks():
        record.sync(source, f"Freeze the {case} matched crossing batch from its actual reference")
        record.save(proof, record.transport.encoded(record.readback(source)))
    log = driver.invoke(base, case, "preflight", 90)
    preflight = out / "PREFLIGHT.json"
    entrance = [*source, proof, log, *([preflight] if preflight.is_file() else [])]
    if not preflight.is_file() or not base.read(preflight)["passed"]:
        driver.publish(base, f"{case}-initial", out / "ENTRY", entrance)
        return False
    admission = out / "ADMISSION_READBACK.json"
    with base.locks():
        record.sync([preflight], f"Verify the archived {case} stationary observation and online departure rehearsal")
        record.save(admission, record.transport.encoded(record.readback([*source, preflight])))
    witnessed = []
    classify = driver.load(ROOT / "experiments/v2357_crossing_a_paired_commitment/dispatch.py").classify
    for arm in ARMS:
        if time.monotonic()+900 > deadline:
            return False
        state[arm] = "technical_censor"
        log = driver.invoke(base, case, arm, 720)
        path = out / KEY / arm
        drive = path / "drive"
        registers = [drive / name for name in ("BOOTSTRAP.jsonl", "SOURCE_MANIFEST.json") if (drive / name).is_file()]
        closure = driver.publish(base, f"{case}-{arm}", path, [*entrance, admission, *registers, log])
        state[arm] = classify(base, path)
        if state[arm] == "technical_censor":
            return False
        witnessed.extend((closure, drive / "RESULT.json"))
    paired = out / "PAIR"
    (paired / "drive").mkdir(parents=True)
    report = driver.invoke(base, case, "compare", 90)
    driver.publish(base, f"{case}-pair", paired, [*witnessed, report])
    state["pair_verified"] = (paired / "drive/RESULT.json").is_file()
    return state["pair_verified"]


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    deadline = time.monotonic()+3900
    spec = importlib.util.spec_from_file_location("phase_v2382_service", ROOT / "experiments/v2371_b_shifted_phase_pairs/dispatch.py")
    driver = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(driver)
    driver.OUT, driver.HERE, driver.WAVE = OUT, HERE, TAG
    base = driver.load(ROOT / "experiments/v2323_global_static_pair/dispatch.py")
    record = base.record
    record.transport.api = base.transport_api
    assert (PARENT / "QUEUE_EXIT").read_text().strip() == "0"
    previous = driver.receipt("phase-v2381-shifted-crossing-summary")
    status = PARENT / "ASSIGNMENTS.json"
    files = base.read(previous)["git_readback"]["files"]
    assert record.transport.sha(status.read_bytes()) == files[str(status.relative_to(ROOT))]
    assert all(row["reference"] == "arrival" and row["first_track"] is not None for row in base.read(status).values())
    source = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py", "audit.py", "compare.py")]
    source += [ROOT / "experiments" / name for name in ("v2357_crossing_a_paired_commitment/run.py",
        "v2373_b_shifted_phase_execution/compare.py", "v2372_b_allocator_exact_audit/audit.py",
        "v2352_online_entry_trace_validation/screen.py", "v855_renewal_worker/actuator_commands.py")]
    source += [previous, status]
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    states = {case: {"SHORT": "unexecuted", "LONG": "unexecuted", "pair_verified": False} for case in CASES}
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    try:
        for case in CASES:
            if not run_case(case, states[case], source, base, driver, deadline):
                break
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
        record.save(OUT / "ASSIGNMENTS.json", record.transport.encoded(states))
    summary = OUT / "SUMMARY"
    (summary / "drive").mkdir(parents=True)
    record.save(summary / "drive/RESULT.json", record.transport.encoded({"candidates": states, "new_formal_tasks": 0}))
    comparisons = [OUT / case / "PAIR/drive/RESULT.json" for case in CASES]
    driver.publish(base, "summary", summary, [OUT / "ASSIGNMENTS.json", *(path for path in comparisons if path.is_file())])


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
