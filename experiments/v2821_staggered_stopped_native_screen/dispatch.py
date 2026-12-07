"""Freeze the measured stops and archive the two native screens."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
SOURCE = RUNS / "v2813_staggered_common_delay_references"
ZERO = RUNS / "v2809_staggered_dynamic_zero"
STATIC = RUNS / "v2814_staggered_static_four_methods"
LAYOUT = "north_staggered_opening_negative_offset"
GRID = STATIC / LAYOUT / "grid"
ROOTS = {"positive": (f"{LAYOUT}_positive_axis_limit", 10520),
         "negative": (f"{LAYOUT}_negative_axis_limit", 10490)}
WAVE = "phase-v2821-staggered-stopped-native-screen"


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    verify = load(EXP / "v2783_south_rpp_terminal_bank/dispatch.py").verify_members
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    record = base.record
    record.transport.api = base.transport_api
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    inherited, sources = {}, [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py")]

    def merge(entries):
        for name, digest in entries.items():
            assert inherited.setdefault(name, digest) == digest, name

    grid_path = GRID / "drive/PUBLIC_STATIC_GRID.json"
    upstream = (
        (SOURCE, "phase-v2813-staggered-common-delay-references-summary", []),
        (STATIC, "phase-v2814-staggered-static-four-methods-summary", [grid_path]),
        (RUNS / "v2797_east_refreshed_native_screen", "phase-v2797-east-refreshed-native-screen-readout", []),
    )
    for scope, tag, extra in upstream:
        source = scope / "SOURCE_READBACK.json"
        receipt = helper.receipt(tag)
        merge(verify(base, indexer, token, receipt, [source, *extra]))
        merge(base.read(source)["files"])
        sources.extend((source, receipt, *extra))

    grid = base.read(grid_path)
    map_path = ROOT / grid["source"]
    assert inherited[grid["source"]] == grid["source_sha256"]
    public = base.read(map_path)
    for key, tick in ROOTS.values():
        drive = SOURCE / key / "drive"
        receipt = helper.receipt(f"phase-v2813-staggered-common-delay-references-{key.replace('_', '-')}-physical")
        reports = [drive / (name + ".json") for name in ("RESULT", "REPLAY", "INDEPENDENT_AUDIT", "TRAJECTORY_AUDIT")]
        tape = [drive / "vehicle" / name for name in ("SETUP.json", "NATIVE_TRACE.npz", "INITIAL_STATE.npz",
                 "BODY_COMMANDS.json", "CONTACTS.json.gz", "SENSORS.json.gz")]
        merge(verify(base, indexer, token, receipt, reports + tape, release_only=tape))
        sources.extend((receipt, *reports))
        outcome = base.read(reports[0])
        assert outcome["classification"] == "safety_refusal" and outcome["physical_steps"] == tick
        assert outcome["stop_native"] == 2200 and outcome["bad_contacts"] == outcome["replay_error"] == 0
        assert all(base.read(path)["passed"] for path in reports)
        assert base.read(reports[1])["replay_native"] == tick
        assert base.read(tape[0])["known"] == base.read(ZERO / key / "PUBLIC_MAP.json") == public
        assert base.read(ZERO / key / "PUBLIC_STRIP.json") == {"lo_xy": [-5., 1.63], "hi_xy": [5., 2.27]}
        task = base.read(ZERO / key / "TASK.json")
        assert task["actor"]["axis_xy"] == [1., 0.]
        assert all(point[3] == 1. for point in task["signed_path"])
    for name, digest in inherited.items():
        assert record.transport.sha((ROOT / name).read_bytes()) == digest, name

    once, owner, source = (OUT / name for name in ("QUEUE.once", "OWNED_CHILD", "SOURCE_READBACK.json"))
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    owner.touch(exist_ok=False)
    sources.append(once)
    freeze(base, record, sources, "Freeze both staggered reference stops for matched native entry screening",
           source, inherited)

    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    outcomes = {phase: {"classification": "unexecuted"} for phase in ROOTS}
    receipts = []
    for phase in ROOTS:
        with base.locks():
            assert "V2821" in gate.read_text() and not held.exists()
            gate.rename(held)
        try:
            console = helper.invoke(base, phase, "capture", 900)
        finally:
            with base.locks():
                assert not gate.exists()
                held.rename(gate)
        scope = OUT / phase
        drive = scope / "drive"
        extras = sorted(drive.glob("*/*/PROPOSALS.json")) + sorted(drive.glob("*/*/CANDIDATES.jsonl"))
        receipt = helper.publish(base, phase, scope, [once, source, owner, console, *extras])
        receipts.append(receipt)
        result = drive / "RESULT.json"
        terminal = result if result.is_file() else result.with_name("FAILURE.json")
        verify(base, indexer, token, receipt, [terminal, *extras])
        proof = base.read(terminal)
        technical = not result.is_file() or any(row["candidate_classification"] == "technical_censor"
                                               for row in proof["root"]["methods"].values())
        outcomes[phase] = {**proof, "classification": "technical_censor" if technical else "screened",
                           "release_id": base.read(receipt)["release_id"]}
        if technical:
            break
    summary = OUT / "SUMMARY/drive/RESULT.json"
    summary.parent.mkdir(parents=True)
    record.save(summary, record.transport.encoded({
        "phases": outcomes, "registered_screening_slots": 10, "new_vehicle_steps": 0,
        "new_physical_replay_steps": 0, "new_navigation_assignments": 0, "new_formal_assignments": 0,
    }))
    receipt = helper.publish(base, "summary", summary.parent.parent, [*sources, source, owner, *receipts])
    verify(base, indexer, token, receipt, [summary])


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
