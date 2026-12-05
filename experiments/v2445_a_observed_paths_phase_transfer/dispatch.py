"""Bind the actual A paths and publish the preregistered geometry screen."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import time


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP = ROOT / "experiments"
RUNS = ROOT / "runs"
OUT = RUNS / "v2445_a_observed_paths_phase_transfer"
WAVE = "phase-v2445-a-observed-paths-phase-transfer"
CASES = {"first": "runs/v2439_a_causal_paired_navigation/active/visible_crossing_A/NAVIGATE/drive",
         "second": "runs/v2443_second_a_paired_navigation/active/visible_crossing_A/NAVIGATE/drive"}


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    close = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py")
    close.verify_closed(RUNS / "v2444_a_two_start_results")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    bind = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    lookup = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    api = base.transport_api

    def describe(route, *, value=None):
        if route == f"{base.record.API}/releases":
            value["body"] = "Phase seven fixed actor-phase geometry checks on two archived A trajectories."
        return api(route, value=value)

    base.transport_api = describe
    record = base.record
    record.transport.api = base.transport_api
    paired = RUNS / "v2444_a_two_start_results/drive/RESULT.json"
    paired_receipt = helper.receipt("phase-v2444-a-two-start-results-readout")
    bind.bound_git(base, paired, paired_receipt)
    assert any(row["arm"] == "active" and row["recovered_physical_outcome"] == "arrival"
               for row in base.read(paired)["cases"])
    code = [HERE / name for name in ("PROTOCOL.md", "screen.py", "dispatch.py")]
    code.extend((paired, paired_receipt))
    receipts = ("phase-v2439-a-causal-paired-navigation-active-physical",
                "phase-v2443-second-a-paired-navigation-active-physical")
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    hashes = {}
    for drive, tag in zip(CASES.values(), receipts, strict=True):
        receipt = helper.receipt(tag)
        entries = lookup.indexed_members(base, receipt, token)
        for name in ("SETUP.json", "NATIVE_TRACE.npz"):
            path = (ROOT / drive / "vehicle" / name)
            relative = str(path.relative_to(ROOT))
            assert bind.digest(record, path) == entries[relative]
            hashes[relative] = entries[relative]
        code.append(receipt)
    once, proof = OUT / "QUEUE.once", OUT / "SOURCE_READBACK.json"
    with base.locks():
        with once.open("x") as stream:
            stream.write(datetime.now(timezone.utc).isoformat()+"\n")
        record.sync(code, "Freeze seven perturbations before screening both observed A arrival trajectories")
        readback = record.readback(code)
        hashes.update(readback["files"])
        record.save(proof, record.transport.encoded({"commit": readback["commit"], "files": hashes}))
    unit = WAVE+"-geometry"
    subprocess.run([str(EXP / "phase_cpu_partition/launch.sh"), "4", unit, "90s", sys.executable, "-B",
                    str(HERE / "screen.py")], check=True)
    ctl = ["systemctl", "--user"]
    while subprocess.run([*ctl, "is-active", "--quiet", unit]).returncode == 0:
        time.sleep(1)
    log = OUT / "geometry.console"
    with log.open("x") as stream:
        subprocess.run(["journalctl", "--user-unit="+unit, "-o", "cat", "--no-pager"], stdout=stream, check=True)
    result = OUT / "drive/RESULT.json"
    ok = result.is_file()
    if ok:
        assert [case["physical_states_read"] for case in base.read(result)["cases"]] == [9600, 8600]
    child = OUT / "OWNED_CHILD"
    helper.publish(base, "readout", OUT, [*code, once, proof, log, *([child] if child.is_file() else [])])
    assert ok


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
