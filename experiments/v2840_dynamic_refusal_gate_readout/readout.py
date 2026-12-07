"""Identify the limiting gate in the saved dynamic refusal certificates."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
import os
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
PAPER = ROOT / "docs/paper_ras/working_20261126"
FLOOR = .24353421020226934
ORIGINAL = 471773476
RECOVERED = 471776064


def bind(source, common, cases):
    assert os.sched_getaffinity(0) == {5}
    base = common.load(EXP / "v2323_global_static_pair/dispatch.py")
    indexer = common.load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    record = base.record
    common.load(EXP / "v2833_staggered_terminal_unused_screen/git_transport.py").read_small_assets(record)
    token = record.transport.run([str(record.transport.GH), "auth", "token"], timeout=10).stdout.decode().strip()
    by_release = {row.get("release_id", ORIGINAL): (layout, slot) for layout, slot, row in cases}
    assert len(by_release) == 37 and by_release[ORIGINAL] == ("North, staggered", "positive-rp-ccr")
    sought = set(by_release) | {RECOVERED}
    receipts = {}
    for path in RUNS.glob("phase-*-20261206-transport/REMOTE_CLOSURE.json"):
        number = source.read(path)["release_id"]
        if number in sought:
            assert number not in receipts
            receipts[number] = path
    assert receipts.keys() == sought

    def check(number):
        path = receipts[number]
        proof = source.read(path)
        git = proof["git_readback"]["files"]
        if number == RECOVERED:
            scope = "runs/v2825_staggered_positive_audit_recovery/drive"
            files = [f"{scope}/{name}" for name in ("RESULT.json", "TRAJECTORY_AUDIT.json", "RECONSTRUCTED_DECISIONS.jsonl")]
        else:
            _, slot = by_release[number]
            drive, = [Path(name).parent for name in git if name.endswith(f"/{slot}/drive/DECISIONS.jsonl")]
            files = [str(drive / "DECISIONS.jsonl")]
            if number != ORIGINAL:
                files.append(str(drive / "TRAJECTORY_AUDIT.json"))
        index = indexer.indexed_members(base, path, token)
        checked = {}
        for name in files:
            digest = sha256((ROOT / name).read_bytes()).hexdigest()
            assert digest == index[name] == git[name], name
            checked[name] = digest
        return {"release_id": number, "release": proof["release"], "git": proof["git_readback"]["commit"],
                "capture": files[0], "files": checked}

    with ThreadPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(check, sorted(sought)))
    OUT.mkdir(exist_ok=False)
    common.write(OUT / "INPUT_READBACK.json", rows)


def failed(proof):
    checks = (("static", proof["static_lower_m"] >= FLOOR), ("actor", proof["actor_lower_m"] >= FLOOR),
              ("control_legality", proof["legal"]))
    gaps = [label for label, passed in checks if not passed]
    assert proof["admitted"] == (not gaps)
    return gaps


def summarize(source, common, cases):
    assert os.sched_getaffinity(0) == {6}
    bound = {row["release_id"]: row for row in source.read(OUT / "INPUT_READBACK.json")}
    for entry in bound.values():
        for name, digest in entry["files"].items():
            assert sha256((ROOT / name).read_bytes()).hexdigest() == digest, name
    recovery = ROOT / bound[RECOVERED]["capture"]
    assert (ROOT / bound[ORIGINAL]["capture"]).read_bytes() == recovery.with_name("RECONSTRUCTED_DECISIONS.jsonl").read_bytes()
    recovered = source.read(recovery)
    assert recovered["original_classification"] == "technical_censor" and recovered["classification"] == "safety_refusal"

    outcomes = []
    for layout, slot, row in cases:
        release = row.get("release_id", ORIGINAL)
        source_path = ROOT / bound[release]["capture"]
        audit_path = (recovery if release == ORIGINAL else source_path).with_name("TRAJECTORY_AUDIT.json")
        audit = source.read(audit_path)
        assert audit["passed"] and audit["complete_stop_native"] == audit["matched_prefix_native"] == 2200
        assert row["minimum_clearance_m"] >= .15 and row["causal_wait_blocks"] == 0
        decisions = [json.loads(line) for line in source_path.read_bytes().splitlines()]
        assert decisions[-1]["termination"] == row["termination"]
        tick = row["physical_steps"] - 2200
        ending = [decision for decision in decisions if decision.get("native") == tick]
        hold, = [decision["proof"] for decision in ending if decision["kind"] == "hold"]
        assert hold["predicted_steps"] == 2200
        if row["termination"] == "standalone_brake_refused":
            assert not hold["admitted"] and len(ending) == 1
            candidates = [hold]
        else:
            assert hold["admitted"]
            advancing = [d for d in ending if d["kind"] == "candidate" and d["goal_progress_m"] >= .005]
            assert all(d["proof"]["predicted_steps"] == d["motion_native"] + 2200 for d in advancing)
            candidates = [d["proof"] for d in advancing]
        gaps = {tuple(failed(proof)) for proof in candidates}
        assert len(gaps) == 1 and all(len(gap) == 1 for gap in gaps)
        gate, = gaps.pop()
        outcomes.append({"layout": layout, "arm": slot, "termination": row["termination"], "gate": gate,
                         "last_decision_native": tick, "certificates": len(candidates),
                         "best_limiting_bound_m": max(proof[f"{gate}_lower_m"] for proof in candidates),
                         "release_id": release})
    holds = Counter(row["gate"] for row in outcomes if row["termination"] == "standalone_brake_refused")
    motions = [row for row in outcomes if row["termination"] != "standalone_brake_refused"]
    assert holds == {"actor": 7, "static": 1} and len(motions) == 29
    assert all(row["gate"] == "actor" for row in motions) and sum(row["certificates"] for row in motions) == 221
    data = {"evaluated_refusal_arms": len(outcomes), "registered_arms": 60, "standalone_brakes": holds,
            "motion_refusal_arms": len(motions), "motion_certificates_rejected_by_actor_bound": 221,
            "prediction_floor_m": FLOOR, "outcomes": outcomes, "new_vehicle_steps": 0, "new_native_queries": 0,
            "new_physical_replay_steps": 0, "new_formal_assignments": 0}
    (OUT / "drive").mkdir()
    common.write(OUT / "drive/RESULT.json", data)
    table = ["# Predicted clearance at the terminal refusal decisions", "",
             "The 37 audited safety refusals in the 60-slot development comparison each ended with a standalone brake check "
             "or checks of advancing motion followed by a full brake. The recorded legality predicate passed for all of these "
             "certificates. Seven of eight rejected standalone brakes fell below the predicted actor clearance floor. The "
             "remaining brake was limited by static clearance on the west-phase DWA arm of the shifted-west north layout.", "",
             "The other 29 arms passed their standalone brake checks. All 221 advancing terminal motion certificates in those "
             "arms passed their static clearance and legality checks and fell below the actor clearance floor of 0.24353421020226934 m. "
             "Each bound applies over the complete candidate and brake. These predictions describe the recorded forecasts and "
             "proposals under the tested contract. The measured minimum clearance in every reviewed arm met the 0.15 m physical floor.", "",
             "| Layout | Arm | Terminal decision step | Certificates | Limiting gate | Best limiting bound (m) |",
             "|---|---|---:|---:|---|---:|"]
    for row in outcomes:
        table.append(f"| {row['layout']} | {row['arm']} | {row['last_decision_native']:,} | {row['certificates']} | "
                     f"{row['gate']} | {row['best_limiting_bound_m']:.6f} |")
    table.extend(("", "The positive staggered RP-CCR result uses the V2825 audit of V2824's original tape. The original V2824 "
                  "technical censor remains in its historical ledger. The readout reuses the sealed decisions and adds zero "
                  "vehicle steps, proposals or physical replay. [Terminal decision evidence](DYNAMIC_TERMINATION_EVIDENCE_20261207.md)", ""))
    with (PAPER / "DYNAMIC_REFUSAL_GATE_EVIDENCE_20261207.md").open("x") as stream:
        stream.write("\n".join(table))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("bind", "summarize"))
    args = parser.parse_args()
    path = EXP / "v2839_dynamic_termination_readout/readout.py"
    spec = spec_from_file_location("terminal_readout", path)
    common = module_from_spec(spec)
    spec.loader.exec_module(common)
    source = common.load(EXP / "v2830_dynamic_comparison_paper/readout.py")
    cases = [(layout, slot, row) for layout, arms in common.ledgers(source).items() for slot, row in arms.items()
             if row["classification"] == "safety_refusal"]
    stage = bind if args.stage == "bind" else summarize
    stage(source, common, cases)
