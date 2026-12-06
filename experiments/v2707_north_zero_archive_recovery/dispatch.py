"""Recover the north zero-state archive from the already committed measurements."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import subprocess
import time


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
WAVE = "phase-v2707-north-zero-archive-recovery"
PRIOR_WAVE = "phase-v2706-north-dynamic-native-zero"
PRIOR = RUNS / "v2706_north_dynamic_native_zero"
OLD_CODE = EXP / PRIOR.name
KEYS = ("horizontal_east_limit", "horizontal_west_limit")
WEST_COMMIT = "af32d258c"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def prior_closed():
    assert (PRIOR / "QUEUE.once").is_file()
    assert (PRIOR / "QUEUE_EXIT").read_text().strip() == "1"
    ctl = ["systemctl", "--user", "is-active", "--quiet"]
    assert subprocess.run([*ctl, PRIOR_WAVE]).returncode != 0
    boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    owners = (PRIOR / "OWNED_CHILD").read_text().splitlines()
    assert len(owners) == len(KEYS)
    for key, line in zip(KEYS, owners, strict=True):
        unit, pid, ticks, old_boot = line.split()
        assert unit == f"{PRIOR_WAVE}-{key.replace('_', '-')}-measure"
        assert subprocess.run([*ctl, unit]).returncode != 0
        stat = Path(f"/proc/{pid}/stat")
        if stat.is_file():
            assert old_boot != boot or stat.read_text().rsplit(")", 1)[1].split()[19] != ticks


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    prior_closed()
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    binder = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    record = base.record
    journal = subprocess.check_output(["journalctl", "--user", "-u", PRIOR_WAVE, "--no-pager", "-o", "cat"])
    assert b"subprocess.TimeoutExpired" in journal and b"/git/blobs/" in journal
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    failure = OUT / "ORIGINAL_TRANSPORT_FAILURE.console"
    record.save(failure, journal)
    original_api = base.transport_api

    def retry_blob_read(route, *, value=None):
        for attempt in range(3):
            try:
                return original_api(route, value=value)
            except subprocess.TimeoutExpired:
                if value is not None or "/git/blobs/" not in route or attempt == 2:
                    raise
                time.sleep(2 * (attempt + 1))

    base.transport_api = retry_blob_read
    record.transport.api = retry_blob_read
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    east, west = KEYS
    tags = {key: f"{PRIOR_WAVE}-{key.replace('_', '-')}-native-zero" for key in KEYS}
    results = {key: PRIOR / key / "REFERENCE/drive/RESULT.json" for key in KEYS}
    receipts = {key: helper.receipt(tags[key]) for key in KEYS}
    east_proof = binder.bound_git(base, results[east], receipts[east])
    indexer = helper.load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    index = indexer.indexed_members(base, receipts[east], token)
    relative = str(results[east].relative_to(ROOT))
    assert index[relative] == east_proof["git_readback"]["files"][relative]

    source = [PRIOR / "QUEUE.once", PRIOR / "SOURCE_READBACK.json"]
    source += [OLD_CODE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py", "scene.py")]
    source += [PRIOR / key / name for key in KEYS for name in ("TASK.json", "PUBLIC_MAP.json")]
    source.append(PRIOR / f"{west.replace('_', '-')}-measure.console")
    with base.locks():
        assert record.transport.run(["git", "rev-parse", "--short=9", "HEAD"]).stdout.decode().strip() == WEST_COMMIT
        record.archive(results[west].parents[1], tags[west] + "-20261206", extra=[*source, results[west]])
    states = {}
    for key in KEYS:
        proof = binder.bound_git(base, results[key], receipts[key])
        terminal = base.read(results[key])
        assert not terminal["new_physical_steps"] and terminal["full_stop"]["stop_native"] == 2200
        states[key] = {
            "qualification": "admitted" if terminal["passed"] else "safety_refusal",
            "release_id": proof["release_id"],
            "initial_actual_clearance_m": terminal["initial_actual_clearance_m"],
            "predicted_actor_stop_clearance_m": terminal["full_stop"]["actor_stop_m"],
        }
    summary = OUT / "SUMMARY"
    (summary / "drive").mkdir(parents=True)
    result = summary / "drive/RESULT.json"
    record.save(result, record.transport.encoded({
        "conditions": states, "v2706_exit": 1, "original_failure": "git_blob_read_timeout",
        "new_physical_steps": 0, "new_formal_outcomes": 0,
    }))
    proof = helper.publish(base, "summary", summary, [
        HERE / "PROTOCOL.md", HERE / "dispatch.py", once, failure,
        OUT / "PRECLAIM_LAUNCH_FAILURE.console",
        PRIOR / "QUEUE_EXIT", PRIOR / "OWNED_CHILD", *receipts.values(), *results.values(),
    ])
    binder.bound_git(base, result, proof)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
