"""Verify and close the existing RPP transport from unmodified recorded bytes."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUNS = ROOT / "runs"
OUT = RUNS / "v2402_vertical_transport_recovery"
ACTIVE = RUNS / "v2400_vertical_common_grid"
REPORT = RUNS / "v2401_static_dynamic_readout"
WAVE = "phase-v2400-vertical-common-grid"
FAILED_BASE = "e5ab5a6f3ea526787b455104a12c43621f75ffd6"
RPP_COMMIT = "a40628cec18b7bb78941e0edbf074bd8dcbe52e0"
REPORT_COMMIT = "850579a1123d9ec9802640055275f8c9488d6e7e"
NORTH = "north_south_full_pose"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def failure_log(unit, path):
    with path.open("x") as stream:
        subprocess.run(["journalctl", "--user", "-u", unit, "--no-pager", "-o", "cat", "-n", "32"],
                       stdout=stream, check=True)


def names(record, commit):
    output = record.transport.run(["git", "diff-tree", "--no-commit-id", "--name-only", "-r", commit]).stdout
    return [ROOT / name for name in output.decode().splitlines()]


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    assert all((scope / "QUEUE_EXIT").read_text().strip() == "1" for scope in (ACTIVE, REPORT))
    boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    for line in (ACTIVE / "OWNED_CHILD").read_text().splitlines():
        unit, pid, ticks, old_boot = line.split()
        path = Path("/proc") / pid / "stat"
        if path.is_file():
            assert boot != old_boot or path.read_text().rsplit(")", 1)[1].split()[19] != ticks, unit
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    helper = load(ROOT / "experiments/v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(ROOT / "experiments/v2323_global_static_pair/dispatch.py")
    wrapper = helper.load(ROOT / "experiments/v2397_vertical_source_continuation/dispatch.py")
    record = base.record
    record.transport.api = base.transport_api
    run = record.transport.run
    rpp = ACTIVE / NORTH / "RPP"
    drive = rpp / "drive"
    audits = ("REPLAY", "INDEPENDENT_AUDIT", "TRACE_AUDIT", "PAIR_AUDIT",
              "COMMON_GUARD_AUDIT", "CURVATURE_BANK_AUDIT")
    assert all(base.read(drive / f"{name}.json")["passed"] for name in audits)
    result = base.read(drive / "RESULT.json")
    assert result["actual_native"] == 7375 and result["final_stop_complete"]
    assert result["termination"] == "COMMON_STATIC_PREDICTION_AND_BRAKE_REFUSED"
    with base.locks():
        assert run(["git", "rev-parse", "HEAD"]).stdout.decode().strip() == REPORT_COMMIT
        remote, reference = run(["git", "-c", "http.version=HTTP/1.1", "ls-remote", "--heads",
                                 "origin", record.REF], timeout=15).stdout.decode().split()
        assert reference == record.REF and remote in (FAILED_BASE, RPP_COMMIT, REPORT_COMMIT)
        if remote != REPORT_COMMIT:
            run(["git", "merge-base", "--is-ancestor", remote, REPORT_COMMIT])
            run(["git", "-c", "http.version=HTTP/1.1", "push", "origin", f"{REPORT_COMMIT}:{record.REF}"], timeout=60)
        exact = record.readback([*names(record, RPP_COMMIT), *names(record, REPORT_COMMIT)])
        tag = WAVE + "-north-south-full-pose-rpp-20261206"
        assert not (RUNS / f"{tag}-transport").exists()
        record.archive(rpp, tag, extra=names(record, RPP_COMMIT))
    recovered = helper.receipt(WAVE + "-north-south-full-pose-rpp")
    wrapper.bound_git(base, drive / "RESULT.json", recovered)
    corrected = base.read(ACTIVE / "ASSIGNMENTS.json")
    assert corrected[NORTH]["RPP"] == "technical_censor"
    corrected[NORTH]["RPP"] = "safety_refusal"
    failure_log(WAVE, OUT / "V2400_FAILURE.console")
    failure_log("phase-v2401-static-dynamic-readout", OUT / "V2401_FAILURE.console")
    result = OUT / "drive/RESULT.json"
    record.save(result, record.transport.encoded({
        "corrected_assignments": corrected, "original_queue_exits": {"V2400": 1, "V2401": 1},
        "rpp_release_id": base.read(recovered)["release_id"], "verified_existing_git": exact,
        "v2401_report_preliminary": True, "new_physical_steps": 0, "new_formal_tasks": 0,
    }))
    wrapper.OUT, wrapper.HERE, wrapper.WAVE = OUT, HERE, "phase-v2402-vertical-transport-recovery"
    wrapper.configure(base, helper)
    helper.publish(base, "closure", OUT, [HERE / "PROTOCOL.md", HERE / "recover.py",
        ACTIVE / "ASSIGNMENTS.json", ACTIVE / "QUEUE_EXIT", REPORT / "QUEUE_EXIT", recovered])


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
