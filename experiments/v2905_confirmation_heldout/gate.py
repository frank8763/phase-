"""Verify the completed G3 cohort before authorizing any held-out claim."""

from datetime import datetime
import os
from statistics import median

from registration import ROOT, RUNS, OUT, G3, G3_FINAL, inputs, layout_blocks, save
from experiments.v2898_confirmation_g3_development_ledger import ledger

G2 = RUNS / "v2885_confirmation_g2_readout/RESULT.json"
G2_ARCHIVE = RUNS / "phase-v2885-g2-qualification-and-g3-session-20261208-transport/REMOTE_CLOSURE.json"
REPAIR = RUNS / "v2893_confirmation_g3_solver_output_binding/drive/RESULT.json"
REPAIR_ARCHIVE = RUNS / "phase-v2893-confirmation-g3-solver-output-binding-20261208-transport/REMOTE_CLOSURE.json"
REHEARSAL = RUNS / "v2856_confirmation_analysis_dry_run/CHECKPOINT.json"
OLD_CENSOR = "D101_static__RPP"


def digest(path):
    return inputs.digest(path.read_bytes())


def verify_archive(receipt_path, members):
    receipt = inputs.read(receipt_path)
    assert receipt["verified_blocks"] > 0 and receipt["verified_members"] >= len(members)
    files = receipt["git_readback"]["files"]
    for path in members:
        assert files[str(path.relative_to(ROOT))] == digest(path), path
    return receipt


def check_development(final):
    expected = [key for block in layout_blocks("development") for key in block["assignment_ids"]]
    assert [row["assignment_id"] for row in final["rows"]] == expected
    assert final["registered_development"] == final["claimed_development"] == final["independently_closed_development"] == 112
    assert final["held_out_outcomes_read"] == 0 and final["held_out_registered"] == 560
    censors = {row["assignment_id"] for row in final["rows"] if row["classification"] == "technical_censor"}
    assert censors == {OLD_CENSOR}
    for row in final["rows"]:
        assert row["execution"] == "closed" and type(row["release_id"]) is int
        if row["assignment_id"] == OLD_CENSOR:
            assert row["independent_audit_complete"] is False
        else:
            assert row["classification"] in ("strict_arrival", "safety_refusal", "bounded_nonarrival")
            assert row["independent_audit_complete"] is True


def verify_dev_members(final):
    by_id = {}
    for path in RUNS.glob("phase-*-transport/REMOTE_CLOSURE.json"):
        receipt = inputs.read(path)
        if any("confirmation_g3" in member for member in receipt.get("git_readback", {}).get("files", {})):
            by_id[receipt["release_id"]] = path
    wall, shipping = [], []
    for row in final["rows"]:
        result = ROOT / row["result_path"]
        scope = result.parent.parent
        receipt = by_id[row["release_id"]]
        close = scope / "QUEUE_EXIT"
        members = [result, scope / "QUEUE.once", close]
        claim = inputs.read(members[1])
        assert claim["assignment_id"] == row["assignment_id"]
        assert digest(result) == row["outcome_sha256"]
        if row["assignment_id"] == OLD_CENSOR:
            assert inputs.read(close)["return_code"] != 0
        else:
            assert inputs.read(close)["return_code"] == 0
            causal, physical, replay = [result.parent / f"{key}.json" for key in
                                        ("CAUSAL_AUDIT", "INDEPENDENT_AUDIT", "REPLAY")]
            members.extend([causal, physical, replay])
            value = inputs.read(result)
            assert value["stop_ticks"] == 2200 and value["replay_error"] == 0.
            assert value["minimum_clearance_m"] >= .15 and value["bad_contacts"] == 0
            assert all(inputs.read(path)["passed"] is True for path in (causal, physical, replay))
            start = datetime.fromisoformat(claim["wall_start_utc"]).timestamp()
            wall.append(max(0., close.stat().st_mtime - start))
            shipping.append(max(0., receipt.stat().st_mtime - close.stat().st_mtime))
        verify_archive(receipt, members)
    return {"audited_arms_timed": len(wall), "median_capture_wall_s": round(median(wall), 1),
            "median_transport_wall_s": round(median(shipping), 1),
            "basis": "Registered UTC start and local terminal and independent receipt write times"}


def verified():
    inputs.verify_design()
    final = inputs.read(G3_FINAL)
    assert final == ledger.build()
    check_development(final)
    for block in layout_blocks("development"):
        snapshot = G3 / f'{block["layout_id"]}_CHECKPOINT.json'
        indexed = {row["assignment_id"]: row for row in inputs.read(snapshot)["rows"]}
        latest = {row["assignment_id"]: row for row in final["rows"]}
        assert all(indexed[key] == latest[key] for key in block["assignment_ids"])
    timing = verify_dev_members(final)
    verify_archive(G2_ARCHIVE, [G2])
    g2 = inputs.read(G2)
    assert g2["passed"] and g2["g2_count"] == 18
    verify_archive(REPAIR_ARCHIVE, [REPAIR])
    repaired = inputs.read(REPAIR)
    assert repaired["profile_exact"] and repaired["standalone_exact"] and repaired["formal_assignments"] == 0
    rehearsal = inputs.read(REHEARSAL)
    assert rehearsal["status"] == "FROZEN_ANALYSIS_DRY_RUN_PASSED"
    for name, expected in rehearsal["bound_inputs_and_source_sha256"].items():
        assert digest(ROOT / name) == expected, name
    assert digest(ROOT / rehearsal["result"]["path"]) == rehearsal["result"]["sha256"]
    return {
        "status": "G3_VERIFIED_READY_FOR_REGISTERED_HELDOUT",
        "development_closed": 112, "development_layouts_verified": 8,
        "retained_censor": OLD_CENSOR, "g2_closed": 18, "held_out_registered": 560,
        "frozen_snapshot_sha256": digest(G3_FINAL), "development_timing": timing,
    }


if __name__ == "__main__":
    assert os.sched_getaffinity(0) == {6}
    result = verified()
    gate = OUT / "G3_ENTRY_GATE.json"
    if gate.exists():
        assert inputs.read(gate) == result
    else:
        save(gate, result)
