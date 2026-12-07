"""Integrate the audited east terminal continuation and verify its archive."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import stat


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
WAVE = "phase-v2804-east-dynamic-terminal-paper"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    paper_scope = load(EXP / "v2800_east_refreshed_paper_radius/dispatch.py")
    paper, inventory, figure = paper_scope.PAPER, paper_scope.INVENTORY, paper_scope.FIGURE
    screen = RUNS / "v2802_east_dynamic_terminal_bank"
    physical = RUNS / "v2803_east_dynamic_forward_correction"
    closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for path in (paper_scope.PARENT, RUNS / "v2801_east_ledger_copyedit", screen, physical):
        closed(path)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    verifier = load(EXP / "v2783_south_rpp_terminal_bank/dispatch.py").verify_members
    record = base.record
    record.transport.api = base.transport_api
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    load(EXP / "v2727_new_layout_native_qualification/transport_recovery.py").retry_asset_upload(record)
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    archived = {}

    def bind(label, tag, files):
        receipt = helper.receipt(tag)
        verifier(base, indexer, token, receipt, files)
        archived[label] = receipt
        return base.read(receipt)

    old = bind("Original paper readout", "phase-v2801-east-ledger-copyedit-readout", [paper, inventory, figure])
    ledger = paper_scope.PARENT / "SUMMARY/drive/RESULT.json"
    bind("Original five-arm ledger", "phase-v2798-east-refreshed-five-arm-summary", [ledger])
    scan = screen / "drive/RESULT.json"
    scan_receipt = bind("Forward candidate screen", "phase-v2802-east-dynamic-terminal-bank-readout", [scan])
    files = [physical / "drive" / name for name in ("RESULT.json", "REPLAY.json", "INDEPENDENT_AUDIT.json",
             "TRAJECTORY_AUDIT.json", "CORRECTION_AUTHORITY.json", "PREFLIGHT.json")]
    measured_receipt = bind("Measured conditional continuation", "phase-v2803-east-dynamic-forward-correction-readout", files)
    row, replay, independent, causal, authority, preflight = map(base.read, files)
    arms = base.read(ledger)["arms"]
    assert row["original_classification"] == arms["rp-ccr"]["classification"] == "other_nonarrival"
    assert [arm["method"] for arm in arms.values() if arm["classification"] == "strict_arrival"] == ["RPP"]
    assert all(x["passed"] for x in (row, replay, independent, causal, preflight))
    assert row["matched_prefix_native"] == arms["rp-ccr"]["physical_steps"] == 17795
    assert row["new_motion_native"] == 320 and row["stop_native"] == 2200
    assert row["physical_steps"] == replay["replay_native"] == 20315
    assert row["replay_error"] == row["bad_contacts"] == causal["maximum_actor_coverage_gap_m"] == 0
    assert row["classification"] == "strict_arrival" and row["terminal_distance_m"] <= .45
    assert row["terminal_heading_error_rad"] <= .15 and row["terminal_speed_m_s"] <= .03
    entries = base.read(scan)["entries"]
    assert [key for key, entry in entries.items() if entry["eligibility"] == "eligible"] == ["rp-ccr"]
    chosen = entries["rp-ccr"]["screen"]
    assert chosen["selected"] == authority["selected"] and preflight["prediction"] == authority
    assert len(chosen["attempts"]) == 8 and sum(c["strict_endpoint"] for c in chosen["attempts"]) == 7

    before, previous_inventory = paper.read_text(), inventory.read_text()
    marker = "## 7. Discussion"
    assert before.count(marker) == 1 and "### 6.16" in before
    note = (
        "A separate terminal follow-up applied the original 0.50 m screening band to all five outcomes. "
        "The full RP-CCR stop was the only eligible nonarrival. Seven of eight original forward arcs met the "
        "predicted strict pose gate with a complete brake. The selected 320-step arc at 0.06 m/s was tested once "
        f"after exact reproduction of the 17,795-step prefix. It produced a conditional strict arrival at "
        f"{row['terminal_distance_m']:.3f} m and {row['terminal_heading_error_rad']:.4f} rad after the full 2,200-step brake. "
        "All 20,315 steps replayed exactly and both independent audits passed. The original V2798 comparison retains "
        "RPP as the only strict arrival. The correction identifies a recoverable terminal-pose failure in this "
        "recorded run. [East terminal correction and audit](EAST_DYNAMIC_REFRESH_REPRODUCIBILITY_20261207.md#conditional-terminal-correction)\n\n"
    )
    supplement = [
        "", "## Conditional terminal correction", "",
        "The shared analysis band admitted only the original full RP-CCR nonarrival at step 17,795. Its measured "
        "position met the original strict distance gate and its heading missed the strict heading gate. The saved "
        "screen tested eight arcs, each with the original 2,200-step brake. It selected 0.06 m/s and "
        "0.04545454545454545 rad/s for 320 steps.", "",
        "| Component | Predicted | Measured |", "|---|---:|---:|",
        f"| Stopped distance (m) | {chosen['selected']['terminal_distance_m']:.6f} | {row['terminal_distance_m']:.6f} |",
        f"| Stopped heading error (rad) | {chosen['selected']['terminal_heading_rad']:.6f} | {row['terminal_heading_error_rad']:.6f} |",
        "", f"The correction interval had {causal['minimum_new_clearance_m']:.6f} m minimum measured clearance "
        f"and {causal['minimum_physical_reserve_m']:.6f} m minimum causal reserve. Both independent audits and "
        "20,315-step exact replay passed, with actor coverage and actuator errors of zero. The original five-arm "
        "ledger and conditional continuation have separate denominators.", "",
        f"[Saved candidate screen]({scan_receipt['release']}) · [Measured continuation and audits]({measured_receipt['release']})",
        "",
    ]
    once, owner = OUT / "QUEUE.once", OUT / "OWNED_CHILD"
    with once.open("x") as stamp:
        stamp.write(datetime.now(timezone.utc).isoformat() + "\n")
    owner.touch(exist_ok=False)
    assert paper.read_text() == before and inventory.read_text() == previous_inventory
    for destination, text in ((paper, before.replace(marker, note + marker, 1)),
                              (inventory, previous_inventory + "\n".join(supplement))):
        temporary = OUT / (destination.name + ".next")
        record.save(temporary, text.encode())
        temporary.chmod(stat.S_IMODE(destination.stat().st_mode))
        temporary.replace(destination)
    result = OUT / "drive/RESULT.json"
    result.parent.mkdir()
    record.save(result, record.transport.encoded({"passed": True, "original_classification": row["original_classification"],
        "conditional_classification": row["classification"], "replay_native": replay["replay_native"],
        "prior_manuscript_commit": old["git_readback"]["commit"], "new_vehicle_steps": 0, "new_formal_assignments": 0}))
    receipt = helper.publish(base, "readout", OUT, [once, owner, paper, inventory, figure, *archived.values(),
                                                     HERE / "PROTOCOL.md", HERE / "dispatch.py"])
    verifier(base, indexer, token, receipt, [result, paper, inventory, figure])


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
