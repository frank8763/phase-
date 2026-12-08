"""Rebuild the development-only ledger from the frozen order and issued receipts."""

from collections import Counter
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUNS = ROOT / "runs"
sys.path.insert(0, str(ROOT))
from experiments.v2854_confirmation_input_adapter import inputs

VALID = {"strict_arrival", "safety_refusal", "bounded_nonarrival", "technical_censor", "unexecuted"}


def found_claims():
    result = {}
    for claim in sorted(RUNS.glob("v*_confirmation_g3_*/QUEUE.once")):
        data = inputs.read(claim)
        if data.get("formal_assignments_claimed") != 1:
            continue
        key = data["assignment_id"]
        assert data["split"] == "development" and key not in result
        result[key] = claim.parent
    return result


def receipts():
    outputs = {}
    for path in RUNS.glob("phase-*-confirmation-g3-*-transport/REMOTE_CLOSURE.json"):
        report = inputs.read(path)
        assert report["verified_members"] > 0 and report["verified_blocks"] > 0
        for relative, digest in report["git_readback"]["files"].items():
            if relative.endswith(("/drive/RESULT.json", "/drive/FAILURE.json")):
                outputs[(relative, digest)] = report["release_id"]
    return outputs


def build():
    plan = inputs.read(inputs.DESIGN / "CPU_BATCH_PLAN.json")
    assigned = inputs.read(inputs.DESIGN / "ASSIGNMENTS.json")["assignments"]
    order = [key for batch in plan["batches"] if batch["split"] == "development"
             for key in batch["assignment_ids"]]
    sources = {row["assignment_id"]: row for row in assigned if row["split"] == "development"}
    assert len(sources) == len(order) == 112 and set(sources) == set(order)
    claims, published = found_claims(), receipts()
    assert set(claims) <= set(order)
    rows = []
    for key in order:
        arm = {"assignment_id": key, "classification": "unexecuted", "independent_audit_complete": False,
               "execution": "unclaimed", "release_id": None}
        if key in claims:
            scope = claims[key]
            complete = scope / "QUEUE_EXIT"
            arm.update(execution="active" if not complete.exists() else "terminal_pending_readback",
                       claim_path=str((scope / "QUEUE.once").relative_to(ROOT)))
            if complete.exists():
                result = scope / "drive/RESULT.json"
                if not result.exists():
                    result = scope / "drive/FAILURE.json"
                if result.is_file():
                    data = inputs.read(result)
                    assert data["assignment_id"] == key and data["classification"] in VALID
                    relative = str(result.relative_to(ROOT))
                    digest = inputs.digest(result.read_bytes())
                    if (release := published.get((relative, digest))) is not None:
                        if data["classification"] in ("strict_arrival", "safety_refusal", "bounded_nonarrival"):
                            assert data["independent_audit_complete"]
                        arm.update(classification=data["classification"],
                                   independent_audit_complete=data["independent_audit_complete"],
                                   execution="closed", release_id=release, outcome_sha256=digest,
                                   vehicle_steps=data.get("vehicle_steps"), result_path=relative)
        rows.append(arm)
    return {"registered_development": len(rows), "claimed_development": len(claims),
            "independently_closed_development": sum(row["execution"] == "closed" for row in rows),
            "dispositions": dict(Counter(row["classification"] for row in rows)),
            "held_out_outcomes_read": 0, "held_out_registered": len(assigned) - len(rows), "rows": rows}


if __name__ == "__main__":
    assert os.sched_getaffinity(0) == {6}
    data = build()
    if sys.argv[1:] == ["--summary"]:
        print(inputs.encode({key: val for key, val in data.items() if key != "rows"}).decode(), end="")
    else:
        assert len(sys.argv) == 2
        target = Path(sys.argv[1]).resolve()
        assert target.is_relative_to(RUNS)
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(inputs.encode(data))
