"""Bind the archived observations and run the causal range comparison once."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP = ROOT / "experiments"
RUNS = ROOT / "runs"
OUT = RUNS / "v2437_a_causal_full_ray_history"
PARENT = RUNS / "v2426_a_late_paired_observation"
WAVE = "phase-v2437-a-causal-full-ray-history"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    close = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py")
    close.verify_closed(RUNS / "v2436_a_same_returns")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    binding = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    shared = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    shared.OUT, shared.HERE, shared.WAVE = OUT, HERE, WAVE
    api = base.transport_api

    def describe(route, *, value=None):
        if route == f"{base.record.API}/releases":
            value["body"] = "Phase A causal full-ray history and previously measured B physical ablation report."
        return api(route, value=value)

    base.transport_api = describe
    record = base.record
    record.transport.api = base.transport_api
    previous = RUNS / "v2427_a_late_measurement_comparison"
    original = previous / "drive/RESULT.json"
    manifest = previous / "SOURCE_READBACK.json"
    input_receipt = helper.receipt("phase-v2427-a-late-measurement-comparison-readout")
    result_a = RUNS / "v2436_a_same_returns/drive/RESULT.json"
    receipt_a = helper.receipt("phase-v2436-a-same-returns-readout")
    result_b = RUNS / "v2435_b_heldout_fixed_ablation/PAIR/drive/RESULT.json"
    receipt_b = helper.receipt("phase-v2435-b-heldout-fixed-ablation-comparison")
    for path, receipt in ((original, input_receipt), (manifest, input_receipt),
                          (result_a, receipt_a), (result_b, receipt_b)):
        binding.bound_git(base, path, receipt)
    assert base.read(result_b)["passed"]
    inherited = dict(base.read(manifest)["files"])
    for path, digest in inherited.items():
        assert binding.digest(record, ROOT / path) == digest, path
    paper = ROOT / "docs/PHASE_B_HELDOUT_DURATION_ABLATION_20261206.md"
    files = [HERE / name for name in ("PROTOCOL.md", "screen.py", "dispatch.py")]
    files.extend((original, manifest, input_receipt, result_a, receipt_a, result_b, receipt_b, paper))
    once = OUT / "QUEUE.once"
    proof = OUT / "SOURCE_READBACK.json"
    with base.locks():
        with once.open("x") as stream:
            stream.write(datetime.now(timezone.utc).isoformat()+"\n")
        record.sync(files, "Freeze the A causal full-ray history comparison and B ablation report")
        readback = record.readback(files)
        for path, digest in readback["files"].items():
            assert inherited.setdefault(path, digest) == digest, path
        record.save(proof, record.transport.encoded({"commit": readback["commit"], "files": inherited}))
    console = shared.compute(base)
    terminal = OUT / "COMPUTE_EXIT"
    passed = (OUT / "drive/RESULT.json").is_file()
    terminal.write_text("0\n" if passed else "1\n")
    helper.publish(base, "readout", OUT, [*files, once, proof, console, terminal, OUT / "OWNED_CHILD"])
    assert passed


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
