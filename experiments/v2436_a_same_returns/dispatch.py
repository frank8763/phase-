"""Verify measured A inputs, dispatch the witness search and close the archive."""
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
OUT = RUNS / "v2436_a_same_returns"
PARENT = RUNS / "v2426_a_late_paired_observation"
WAVE = "phase-v2436-a-same-returns"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    previous = RUNS / "v2435_b_heldout_fixed_ablation"
    until = time.monotonic()+340
    while not (previous / "QUEUE_EXIT").is_file():
        assert time.monotonic() < until
        assert subprocess.run(["systemctl", "--user", "is-active", "--quiet",
                               "phase-v2435-b-heldout-fixed-ablation"]).returncode == 0
        time.sleep(5)
    close = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py")
    # A and B are separate experiments. The B gate must be restored before
    # sharing CPU2, while its classification does not determine this A test.
    close.verify_closed(PARENT)
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    binding = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    shared = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    shared.OUT, shared.HERE, shared.WAVE = OUT, HERE, WAVE
    api = base.transport_api

    def describe(route, *, value=None):
        if route == f"{base.record.API}/releases":
            value["body"] = "Phase A same-return geometry witness search. No new physical or formal assignments."
        return api(route, value=value)

    base.transport_api = describe
    record = base.record
    record.transport.api = base.transport_api
    prior = RUNS / "v2427_a_late_measurement_comparison"
    prior_receipt = helper.receipt("phase-v2427-a-late-measurement-comparison-readout")
    result, manifest = prior / "drive/RESULT.json", prior / "SOURCE_READBACK.json"
    for path in (result, manifest):
        binding.bound_git(base, path, prior_receipt)
    inherited = dict(base.read(manifest)["files"])
    measured = [PARENT / arm / "visible_crossing_A/PEEK/drive/vehicle" / file
                for arm in ("stationary", "active") for file in
                ("SETUP.json", "NATIVE_TRACE.npz", "BODY_COMMANDS.json", "SENSORS.json.gz")]
    assert all(binding.digest(record, path) == inherited[str(path.relative_to(ROOT))] for path in measured)
    source = [HERE / name for name in ("PROTOCOL.md", "screen.py", "dispatch.py")]
    source += [result, manifest, prior_receipt, EXP / "v2434_b_factorial_certificate/dispatch.py"]
    once = OUT / "QUEUE.once"
    proof = OUT / "SOURCE_READBACK.json"
    with base.locks():
        with once.open("x") as stream:
            stream.write(datetime.now(timezone.utc).isoformat()+"\n")
        record.sync(source, "Freeze the observed A same-return periodic alternatives screen")
        files = record.readback(source)
        for path, digest in files["files"].items():
            assert inherited.setdefault(path, digest) == digest
        record.save(proof, record.transport.encoded({"commit": files["commit"], "files": inherited}))
    console = shared.compute(base)
    terminal = OUT / "COMPUTE_EXIT"
    passed = (OUT / "drive/RESULT.json").is_file()
    terminal.write_text("0\n" if passed else "1\n")
    helper.publish(base, "readout", OUT, [*source, once, proof, console, terminal, OUT / "OWNED_CHILD"])
    assert passed


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
