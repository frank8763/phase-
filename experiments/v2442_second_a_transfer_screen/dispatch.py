"""Bind the second A live capture and original stationary reference."""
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
OUT = RUNS / "v2442_second_a_transfer_screen"
REFERENCE = RUNS / "v2362_crossing_a_second_visible_reference"
PARENT = RUNS / "v2441_second_a_active_observation"
CASE = "visible_crossing_A"
ARMS = ("stationary", "active")
WAVE = "phase-v2442-second-a-transfer-screen"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    latest = time.monotonic()+360
    while not (PARENT / "QUEUE_EXIT").is_file():
        assert time.monotonic() < latest
        assert subprocess.run(["systemctl", "--user", "is-active", "--quiet",
                               "phase-v2441-second-a-active-observation"]).returncode == 0
        time.sleep(5)
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(PARENT)
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    bind = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    shared = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    shared.OUT, shared.HERE, shared.WAVE = OUT, HERE, WAVE
    api = base.transport_api

    def describe(route, *, value=None):
        if route == f"{base.record.API}/releases":
            value["body"] = "Phase second A saved-root transfer screen. New physical assignments are zero."
        return api(route, value=value)

    base.transport_api = describe
    record = base.record
    record.transport.api = base.transport_api
    active = helper.receipt("phase-v2441-second-a-active-observation-capture")
    stationary = helper.receipt("phase-v2362-crossing-a-second-visible-reference")
    proof = PARENT / "SOURCE_READBACK.json"
    bind.bound_git(base, proof, active)
    files = dict(base.read(proof)["files"])
    assert all(bind.digest(record, ROOT / name) == digest for name, digest in files.items())
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    code = [HERE / name for name in ("PROTOCOL.md", "screen.py", "dispatch.py", "plot.py")]
    code.extend(EXP / name for name in ("v2439_a_causal_paired_navigation/run.py",
                "v2437_a_causal_full_ray_history/screen.py"))
    code.extend((active, stationary, proof))
    for scope, kind, receipt in ((REFERENCE, "REFERENCE", stationary), (PARENT, "PEEK", active)):
        drive = scope / CASE / kind / "drive"
        for name in ("RESULT", "REPLAY", "INDEPENDENT_AUDIT",
                     "TRAJECTORY_AUDIT" if kind == "PEEK" else "ACTOR_AUDIT"):
            path = drive / (name+".json")
            bind.bound_git(base, path, receipt)
            code.append(path)
            if name != "RESULT":
                assert base.read(path)["passed"]
        raw = shared.indexed_members(base, receipt, token)
        for name in ("SETUP.json", "BODY_COMMANDS.json", "SENSORS.json.gz", "NATIVE_TRACE.npz"):
            path = drive / "vehicle" / name
            relative = str(path.relative_to(ROOT))
            assert bind.digest(record, path) == raw[relative]
            assert files.setdefault(relative, raw[relative]) == raw[relative]
    first = RUNS / "v2440_a_b_matched_readout/drive/RESULT.json"
    latest_receipt = helper.receipt("phase-v2440-a-b-matched-readout-summary")
    bind.bound_git(base, first, latest_receipt)
    code.extend((first, latest_receipt))
    once, frozen = OUT / "QUEUE.once", OUT / "SOURCE_READBACK.json"
    with base.locks():
        with once.open("x") as stream:
            stream.write(datetime.now(timezone.utc).isoformat()+"\n")
        record.sync(code, "Freeze the actual second A points and the readable first-case ablation figure")
        observed = record.readback(code)
        for name, digest in observed["files"].items():
            assert files.setdefault(name, digest) == digest, name
        record.save(frozen, record.transport.encoded({"commit": observed["commit"], "files": files}))
    console = shared.compute(base)
    result = OUT / "drive/RESULT.json"
    passed = False
    try:
        actual = base.read(result)["cases"]
        passed = [(item["arm"], [row["native_tick"] for row in item["rows"]]) for item in actual] == [
            ("stationary", [3000]), ("active", [3000, 4000])]
    except (OSError, KeyError, json.JSONDecodeError):
        pass
    terminal = OUT / "COMPUTE_EXIT"
    terminal.write_text("0\n" if passed else "1\n")
    outputs = [*code, once, frozen, console, terminal, OUT / "OWNED_CHILD"]
    if passed:
        outputs.append(load(HERE / "plot.py").render(ROOT, OUT, base.read(first)))
    helper.publish(base, "readout", OUT, outputs)
    assert passed


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
