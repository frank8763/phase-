"""Verify input archives, attribute tracking differences, then publish."""
from datetime import datetime, timezone
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP = ROOT / "experiments"
RUNS = ROOT / "runs"
OUT = RUNS / "v2415_static_tracking_attribution"
PARENT = RUNS / "v2411_static_tracking_reserve_trial"
REPORT = RUNS / "v2413_static_reserve_readout"
A_DIAGNOSTIC = RUNS / "v2414_a_observation_first_dense"
TAG = "phase-v2411-static-tracking-reserve"
WAVE = "phase-v2415-static-tracking-attribution"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


def wait(folder, unit, end):
    terminal = folder / "QUEUE_EXIT"
    while not terminal.is_file():
        assert time.monotonic() < end
        assert subprocess.run(["systemctl", "--user", "is-active", "--quiet", unit]).returncode == 0
        time.sleep(10)
    return terminal.read_text().strip()


def bind_cases(base, helper, transport):
    record = base.record
    terminal = PARENT / "ASSIGNMENTS.json"
    summary = helper.receipt(TAG+"-summary")
    transport.bound_git(base, terminal, summary)
    files = {str(terminal.relative_to(ROOT)): transport.digest(record, terminal)}
    sources = [summary, terminal]
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    for key, state in base.read(terminal).items():
        methods = {"REFERENCE": state["reference"], **state["candidates"]}
        for method, outcome in methods.items():
            if outcome not in {"arrival", "safety_refusal", "other_nonarrival"}:
                continue
            label = key.replace("_", "-")
            receipt = helper.receipt(f"{TAG}-{label}-{method.lower()}")
            checked = base.read(receipt)
            assert checked["verified_members"] and checked["verified_blocks"]
            release = base.transport_api(f"{record.API}/releases/{checked['release_id']}")
            asset, = [row for row in release["assets"] if row["name"] == "ROUND.INDEX.json"]
            raw = record.get_bytes(asset, token)
            assert record.transport.sha(raw) == checked["index_sha256"]
            index = json.loads(raw)
            assert index["sha256"] == checked["archive_sha256"]
            digests = {row["name"]: row["sha256"] for row in index["members"]}
            folder = PARENT / key / method / "drive"
            inputs = [PARENT / "TASKS.json", folder / "RESULT.json"]
            if method in ("REFERENCE", "RP-CCR-GUIDED"):
                inputs += [folder / "vehicle" / name for name in ("SETUP.json", "NATIVE_TRACE.npz",
                          "INITIAL_STATE.npz", "BODY_COMMANDS.json", "SENSORS.json.gz", "CONTACTS.json.gz")]
            if (folder / "COMMON_GUARD.jsonl").is_file():
                inputs.append(folder / "COMMON_GUARD.jsonl")
            for path in inputs:
                name = str(path.relative_to(ROOT))
                assert transport.digest(record, path) == digests[name], name
                assert files.setdefault(name, digests[name]) == digests[name], name
            sources.append(receipt)
    return sources, files


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    time_limit = time.monotonic()+11100
    assert wait(REPORT, "phase-v2413-static-reserve-readout", time_limit) == "0"
    assert (PARENT / "QUEUE_EXIT").read_text().strip() == "0"
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    transport = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    transport.OUT, transport.HERE, transport.WAVE = OUT, HERE, WAVE
    transport.configure(base, helper)
    record = base.record
    record.transport.api = base.transport_api
    sources, hashes = bind_cases(base, helper, transport)
    dependency = EXP / "v2398_vertical_refusal_diagnostic/screen.py"
    transport.bound_git(base, dependency, helper.receipt("phase-v2398-vertical-refusal-readout"))
    sources += [dependency, *[HERE / name for name in ("PROTOCOL.md", "screen.py", "dispatch.py")]]
    for path in sources:
        hashes.setdefault(str(path.relative_to(ROOT)), transport.digest(record, path))
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    bound = OUT / "INPUTS.json"
    record.save(bound, record.transport.encoded(hashes))
    unit = WAVE+"-geometry"
    conda = Path("/home/linghu/miniconda3/envs/mk_mujoco/bin/python")
    subprocess.run([str(EXP / "phase_cpu_partition/launch.sh"), "4", unit, "180s",
                    str(conda), "-B", str(HERE / "screen.py")], check=True)
    ctl = ["systemctl", "--user"]
    pid = subprocess.check_output([*ctl, "show", unit, "-p", "MainPID", "--value"], text=True).strip()
    status = Path("/proc") / pid / "stat"
    if pid.isdecimal() and status.is_file():
        tick = status.read_text().rsplit(")", 1)[1].split()[19]
        boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        (OUT / "OWNED_CHILD").write_text(f"{unit} {pid} {tick} {boot}\n")
    while subprocess.run([*ctl, "is-active", "--quiet", unit]).returncode == 0:
        time.sleep(2)
    log = OUT / "geometry.console"
    with log.open("x") as stream:
        subprocess.run(["journalctl", "--user", "-u", unit, "-o", "cat", "--no-pager"], stdout=stream, check=True)
    wait(A_DIAGNOSTIC, "phase-v2414-a-observation-first", time_limit)
    extras = [*sources, bound, log, OUT / "QUEUE.once"]
    if (OUT / "OWNED_CHILD").is_file():
        extras.append(OUT / "OWNED_CHILD")
    helper.publish(base, "readout", OUT, extras)
    assert (OUT / "drive/RESULT.json").is_file()


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
