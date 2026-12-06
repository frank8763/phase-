"""Bind the audited staggered inputs for native signed-command qualification."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
GRID = RUNS / "v2643_staggered_common_public_grid"
RECOVERY = RUNS / "v2642_staggered_terminal_audit_read_paths"
REFERENCE = RUNS / "v2639_staggered_signed_terminal_physical/drive"
WAVE = "phase-v2644-staggered-signed-native-entry"


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for scope in (GRID, RECOVERY):
        assert (scope / "QUEUE.once").is_file()
        closed(scope)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    record = base.record
    record.transport.api = base.transport_api
    audited = helper.receipt("phase-v2642-staggered-terminal-audit-read-paths-readout")
    compiled = helper.receipt("phase-v2643-staggered-common-public-grid-readout")
    result = RECOVERY / "drive/RESULT.json"
    grid = GRID / "drive/PUBLIC_STATIC_GRID.json"
    parity = GRID / "drive/RESULT.json"
    physical_tape = RECOVERY / "SOURCE_READBACK.json"
    for path, proof in ((result, audited), (physical_tape, audited), (grid, compiled), (parity, compiled)):
        binder.bound_git(base, path, proof)
    assert base.read(result)["classification"] == "strict_arrival"
    assert base.read(parity)["completed"]
    inherited = base.read(physical_tape)["files"]
    for path, sha in inherited.items():
        assert binder.digest(record, ROOT / path) == sha, path

    sources = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py")]
    sources.extend((audited, compiled, result, grid, parity, physical_tape))
    sources.extend(EXP / name for name in ("v1966_rpp_current_interface/current_map.py",
                   "v2032_mppi_first_common_parallel/current_map.py", "v1370_overnight_controller_matrix/rpp_default_params.json",
                   "v1344_causal_night_entry/coherent_mppi_causal_params.json"))
    once, remote = OUT / "QUEUE.once", OUT / "SOURCE_READBACK.json"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    sources.append(once)
    freeze(base, record, sources, "Freeze four-method native signed outputs on the common staggered static inputs", remote, inherited)
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(held)
    try:
        console = helper.invoke(base, "saved", "screen", 600)
    finally:
        with base.locks():
            assert not gate.exists()
            held.rename(gate)
    receipt = helper.publish(base, "readout", OUT, [*sources, remote, console, OUT / "OWNED_CHILD"])
    proof = OUT / "drive/RESULT.json"
    binder.bound_git(base, proof, receipt)
    assert base.read(proof)["completed"]


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
