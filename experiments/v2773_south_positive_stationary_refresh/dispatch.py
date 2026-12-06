"""Freeze the south authority and run one stationary physical observation refresh."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
QUALIFIED = RUNS / "v2772_south_readout_west_screen"
QUALIFIED_WAVE = "phase-v2772-south-readout-west-screen"
PILOT = RUNS / "v2759_south_certified_speed_transfer"
COMPARISON = RUNS / "v2746_south_dynamic_paired_transfer"
ANCHOR = PILOT / "positive-rp-ccr/drive"
AUTHORITY = OUT / "BOUND_ROOT_SCREEN.json"
WAVE = "phase-v2773-south-positive-stationary-refresh"


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(QUALIFIED)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    record = base.record
    record.transport.api = base.transport_api
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    load(EXP / "v2727_new_layout_native_qualification/transport_recovery.py").retry_asset_upload(record)
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    prior = helper.receipt(QUALIFIED_WAVE + "-readout")
    index = indexer.indexed_members(base, prior, token)
    source = QUALIFIED / "SOURCE_READBACK.json"
    result = QUALIFIED / "drive/RESULT.json"
    case = QUALIFIED / "south_positive/RESULT.json"
    for path in (source, result, case):
        proof = binder.bound_git(base, path, prior)
        name = str(path.relative_to(ROOT))
        assert proof["git_readback"]["files"][name] == index[name], name
    roots = base.read(result)["roots"]
    chosen = base.read(case)
    assert chosen == roots["south_positive"] and chosen["root_native"] == 6100
    assert chosen["eligible"] == chosen["technical_censors"] == []
    assert chosen["original"] == base.read(ANCHOR / "RESULT.json")
    after = chosen["screen"]
    methods = after["methods"]
    assert all(row["root_brake_admitted"] and row["actor_coverage_gap_m"] <= 1e-7 for row in methods.values())
    assert all(proof["admitted"] and proof["predicted_steps"] == 2200 for proof in after["standalone_brakes"].values())
    assert roots["west_negative"]["eligible"] == ["MPPI"]

    inherited = dict(base.read(source)["files"])
    for name, digest in inherited.items():
        assert binder.digest(record, ROOT / name) == digest, name
    once, frozen, owner = (OUT / name for name in ("QUEUE.once", "SOURCE_READBACK.json", "OWNED_CHILD"))
    record.save(once, (datetime.now(timezone.utc).isoformat() + "\n").encode())
    record.save(AUTHORITY, record.transport.encoded({"roots": {"positive-rp-ccr": after}, "source_release": base.read(prior)["release_id"]}))
    owner.touch(exist_ok=False)
    sources = [once, AUTHORITY, prior, source, result, case, *(HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py", "audit.py"))]
    freeze(base, record, sources, "Bind the south measured root and exact refresh authority", frozen, inherited)
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(held)
    try:
        console = helper.invoke(base, "stationary", "capture", 1800)
    finally:
        with base.locks():
            assert not gate.exists()
            held.rename(gate)
    output = OUT / "drive"
    extras = [path for path in (output / "REFRESH_AUTHORITY.json", output / "METHOD_SCREEN.json",
                                output / "SOURCE_MANIFEST.json") if path.is_file()]
    extras.extend(sorted(OUT.glob("*/CANDIDATES.jsonl")) + sorted(OUT.glob("*/PROPOSALS.json")))
    receipt = helper.publish(base, "readout", OUT, [*sources, frozen, owner, console, *extras])
    output_index = indexer.indexed_members(base, receipt, token)
    for path in (*extras, *(path for path in (output / "RESULT.json", output / "FAILURE.json") if path.is_file())):
        proof = binder.bound_git(base, path, receipt)
        name = str(path.relative_to(ROOT))
        assert proof["git_readback"]["files"][name] == output_index[name]
    terminal = base.read(output / "RESULT.json")
    screen = base.read(output / "METHOD_SCREEN.json")
    assert terminal["new_stationary_steps"] == 2200 and terminal["new_forward_steps"] == 0
    assert screen["new_vehicle_steps_after_refresh"] == 0 and screen["root"]["root_native"] == 8300


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
