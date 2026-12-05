"""Bind the measured second A archives and publish scoped audit recovery."""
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
OUT = RUNS / "v2444_a_two_start_results"
PARENT = RUNS / "v2443_second_a_paired_navigation"
PRIOR_ACTIVE = RUNS / "v2441_second_a_active_observation"
REFERENCE = RUNS / "v2362_crossing_a_second_visible_reference"
WAVE = "phase-v2444-a-two-start-results"
OLD_WAVE = "phase-v2443-second-a-paired-navigation"
CASE = "visible_crossing_A"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    deadline = time.monotonic()+1240
    while not (PARENT / "QUEUE_EXIT").is_file():
        assert time.monotonic()+340 < deadline
        assert subprocess.run(["systemctl", "--user", "is-active", "--quiet", OLD_WAVE]).returncode == 0
        time.sleep(5)
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(PARENT)
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    verify = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    shared = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    shared.OUT, shared.HERE, shared.WAVE = OUT, HERE, WAVE
    api = base.transport_api

    def describe(route, *, value=None):
        if route == f"{base.record.API}/releases":
            value["body"] = "Phase second-A stored-record prefix recovery and two-start outcomes. Original censors retained."
        return api(route, value=value)

    base.transport_api = describe
    record = base.record
    record.transport.api = base.transport_api
    summary = helper.receipt(OLD_WAVE+"-summary")
    ledger = PARENT / "ASSIGNMENTS.json"
    verify.bound_git(base, ledger, summary)
    state = base.read(ledger)
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    anchors = [ledger, summary]
    hashes = {}
    for arm in ("stationary", "active"):
        assert state[arm]["classification"] != "unexecuted"
        drive = PARENT / arm / CASE / "NAVIGATE/drive"
        receipt = helper.receipt(OLD_WAVE+f"-{arm}-physical")
        assert base.read(receipt)["release_id"] == state[arm]["physical_release"]
        manifest = PARENT / arm / "SOURCE_READBACK.json"
        verify.bound_git(base, manifest, receipt)
        for path, digest in base.read(manifest)["files"].items():
            assert verify.digest(record, ROOT / path) == digest
            assert hashes.setdefault(path, digest) == digest
        names = ["CAPABILITY_SUMMARY", "REPLAY", "INDEPENDENT_AUDIT", "TRAJECTORY_AUDIT"]
        names.append("FAILURE" if state[arm]["classification"] == "technical_censor" else "RESULT")
        local = [drive / f"{name}.json" for name in names]
        local.extend((drive / "ACTIVE_OBSERVATION.jsonl", PARENT / f"{arm}-capture.console"))
        for path in local:
            verify.bound_git(base, path, receipt)
        if state[arm]["classification"] == "technical_censor":
            assert 'assert run.ref.read(new / "BODY_COMMANDS.json")' in local[-1].read_text()
        remote_members = shared.indexed_members(base, receipt, token)
        for name in ("INITIAL_STATE.npz", "NATIVE_TRACE.npz", "BODY_COMMANDS.json", "SENSORS.json.gz", "CONTACTS.json.gz"):
            path = drive / "vehicle" / name
            relative = str(path.relative_to(ROOT))
            assert verify.digest(record, path) == remote_members[relative]
            assert hashes.setdefault(relative, remote_members[relative]) == remote_members[relative]
        anchors.extend((receipt, manifest, *local))
    first = RUNS / "v2440_a_b_matched_readout/drive/RESULT.json"
    first_receipt = helper.receipt("phase-v2440-a-b-matched-readout-summary")
    verify.bound_git(base, first, first_receipt)
    local = [HERE / path for path in ("PROTOCOL.md", "screen.py", "dispatch.py")]
    local.extend((*anchors, first, first_receipt))
    once = OUT / "QUEUE.once"
    proof = OUT / "SOURCE_READBACK.json"
    with base.locks():
        with once.open("x") as stream:
            stream.write(datetime.now(timezone.utc).isoformat()+"\n")
        record.sync(local, "Bind the measured second A prefix and original audit failure")
        checked = record.readback(local)
        for path, digest in checked["files"].items():
            assert hashes.setdefault(path, digest) == digest, path
        record.save(proof, record.transport.encoded({"commit": checked["commit"], "files": hashes}))
    console = shared.compute(base)
    report = OUT / "drive/RESULT.json"
    paper = ROOT / "docs/PHASE_A_TWO_START_PHYSICAL_RESULTS_20261206.md"
    extras = [*local, proof, once, console, OUT / "OWNED_CHILD"]
    if report.is_file():
        recovered = base.read(report)
        assert recovered["same_initial_state_and_first_packet"] and len(recovered["cases"]) == 2
        first_a = base.read(first)["A"]
        with paper.open("x") as stream:
            print("# Active observation across two A development starts\n", file=stream)
            print("Each row uses the same full reset and measured first packet within its start. "
                  "The two policies use the same causal forecast, decision schedule and complete braking rule "
                  "within that start. The sampled commitment schedule was selected using saved measurements. "
                  "The starts use the same declared actor realization and sensing seed.\n", file=stream)
            print("| Start | Initial observation | Measured endpoint classification | Physical steps | "
                  "Terminal distance (m) | Minimum measured clearance (m) | Original status |", file=stream)
            print("| --- | --- | --- | ---: | ---: | ---: | --- |", file=stream)
            for arm in ("stationary", "active"):
                row = first_a[arm]
                verdict = row["classification"].replace("_", " ")
                print(f"| First | {arm} | {verdict} | {row['physical_native']:,} | {row['terminal_distance_m']:.3f} | "
                      f"{row['clearance_m']:.3f} | {verdict} |", file=stream)
            for row in recovered["cases"]:
                original = state[row["arm"]]["classification"].replace("_", " ")
                verdict = row["recovered_physical_outcome"].replace("_", " ")
                print(f"| Second | {row['arm']} | {verdict} | {row['physical_native']:,} | {row['terminal_distance_m']:.3f} | "
                      f"{row['minimum_actual_clearance_m']:.3f} | {original} |", file=stream)
            print("\nEvery recorded trajectory included full 2,200-step braking, exact replay and independent physical "
                  "and causal checks. The second-start supplementary prefix comparator originally "
                  "included recorder wall-clock timestamps. The original technical classifications remain "
                  "in the run ledger. The supplemental audit recovers its measured endpoints by verifying simulation "
                  "time and all command inputs, states, controls, contacts and lidar over the full archived prefix. "
                  "Development evidence and formal comparison counts remain separate.", file=stream)
        extras.append(paper)
    helper.publish(base, "readout", OUT, extras)
    assert report.is_file()


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
