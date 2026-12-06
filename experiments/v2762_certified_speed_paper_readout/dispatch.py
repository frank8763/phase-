"""Reconcile the registered speed trials and archive the paper update."""
import argparse
from datetime import datetime, timezone
import hashlib
import importlib.util
import os
from pathlib import Path
import subprocess
import time

from report import METHODS, PHASES, STATUSES, outcome, paired_counts, update_manuscript, write_text


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
WAVE = "phase-v2762-certified-speed-paper-readout"
WORKING = ROOT / "docs/paper_ras/working_20261126"
PAPER = WORKING / "MANUSCRIPT.md"
SUPPLEMENT = WORKING / "CERTIFIED_SPEED_DEVELOPMENT_20261207.md"
PAPER_TAG = "phase-v2750-supplemental-dynamic-paper-integration-readout"
REFRESH = "v2761_north_positive_causal_refresh"
REFRESH_UNIT = "phase-v2761-north-positive-causal-refresh"
LAYOUTS = {
    "North offset": ("v2748_north_offset_dynamic_paired_transfer", "phase-v2748-north-offset-dynamic-paired-transfer",
                     "v2757_certified_speed_selection_pilot", "phase-v2757-certified-speed-selection-pilot"),
    "South": ("v2746_south_dynamic_paired_transfer", "phase-v2746-south-dynamic-paired-transfer",
              "v2759_south_certified_speed_transfer", "phase-v2759-south-certified-speed-transfer"),
    "West": ("v2747_west_dynamic_paired_transfer", "phase-v2747-west-dynamic-paired-transfer",
             "v2760_west_certified_speed_transfer", "phase-v2760-west-certified-speed-transfer"),
}
AUDITS = ("REPLAY.json", "INDEPENDENT_AUDIT.json", "TRAJECTORY_AUDIT.json")


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def active(unit):
    return subprocess.run(["systemctl", "--user", "is-active", "--quiet", unit]).returncode == 0


def reconcile(base, bind, original, adaptive, original_unit, adaptive_unit):
    adaptive_keys = {f"{phase}-{method}" for phase in PHASES for method in METHODS}
    original_keys = {f"{phase}-{method}" for phase in PHASES for method in (*METHODS, "rpp", "dwa", "mppi")}
    ledgers, plans, receipts = [], [], []
    for scope, unit, keys in ((original, original_unit, original_keys), (adaptive, adaptive_unit, adaptive_keys)):
        ledger = scope / "SUMMARY/drive/RESULT.json"
        plan = scope / "ASSIGNMENTS.json"
        source = scope / "SOURCE_READBACK.json"
        receipt = bind(unit + "-summary", ledger, plan, source, scope / "QUEUE.once", scope / "OWNED_CHILD")
        summary = base.read(ledger)
        if scope == adaptive:
            assert summary["new_formal_assignments"] == 0
        rows = summary["arms"]
        registered = base.read(plan)["arms"]
        assert set(rows) == set(registered) == keys
        for label, row in rows.items():
            assert [row["phase"], row["method"]] == registered[label]
            assert row["classification"] in STATUSES
        ledgers.append(rows)
        plans.append(base.read(plan))
        receipts.append(receipt)

    old_rows, speed_rows = ledgers
    assert plans[1]["new_private_certificate_per_admitted_decision"] == 1
    for label, row in speed_rows.items():
        assert [row["phase"], row["method"]] == plans[0]["arms"][label]
        event = row["classification"]
        drive = adaptive / label / "drive"
        if event == "unexecuted":
            assert not drive.exists()
            continue
        result, speed = drive / "RESULT.json", drive / "SPEED_SELECTION.json"
        tag = f"{adaptive_unit}-{label}"
        if not result.is_file():
            assert event == "technical_censor"
            failure = drive / "FAILURE.json"
            receipt = bind(tag, failure)
            assert row["failure"] == base.read(failure) and row["release_id"] == receipt["release_id"]
            continue
        audit_paths = [drive / name for name in AUDITS]
        receipt = bind(tag, result, speed, *audit_paths)
        assert all(base.read(path)["passed"] for path in audit_paths)
        new = base.read(result)
        proof_work = base.read(speed)
        expected = {**new, "release_id": receipt["release_id"], "speed_selection": proof_work, "original": old_rows[label]}
        if proof_work["speed_candidate_errors"]:
            expected.update(observed_classification=new["classification"], classification="technical_censor")
        assert row == expected, label
        assert new["stop_native"] == new["matched_prefix_native"] == 2200
        assert new["passed"] and new["bad_contacts"] == 0 and new["replay_error"] == 0
        assert new["minimum_clearance_m"] >= 0.15 and base.read(audit_paths[0])["replay_native"] == new["physical_steps"]
        assert 0 <= proof_work["speed_candidates_executed"] <= proof_work["additional_certificates_attempted"]
    return {"original": old_rows, "adaptive": speed_rows}, {
        "source": base.read(adaptive / "SOURCE_READBACK.json")["commit"],
        "original": receipts[0]["release"],
        "adaptive": receipts[1]["release"],
    }


def main(preflight=False):
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    assert not SUPPLEMENT.exists() and "### 6.11 " not in PAPER.read_text()
    assert not (OUT / "QUEUE.once").exists()
    units = [value[3] for value in LAYOUTS.values()] + [REFRESH_UNIT]
    if not preflight:
        wait_limit = time.monotonic() + 57600
        while any(active(unit) for unit in units):
            assert time.monotonic() < wait_limit, "preceding services exceeded the readout wait bound"
            time.sleep(8)

    closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    record = base.record
    record.transport.api = base.transport_api
    load(EXP / "v2727_new_layout_native_qualification/transport_recovery.py").retry_asset_upload(record)
    token = None if preflight else record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    sources = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "report.py")]

    def bind(tag, *paths):
        receipt = helper.receipt(tag)
        index = {} if preflight else indexer.indexed_members(base, receipt, token)
        for path in paths:
            proof = binder.bound_git(base, path, receipt)
            name = str(path.relative_to(ROOT))
            if not preflight:
                assert index[name] == proof["git_readback"]["files"][name], name
        sources.extend((receipt, *paths))
        return base.read(receipt)

    prior = bind(PAPER_TAG, PAPER)
    before = PAPER.read_bytes()
    paper_name = str(PAPER.relative_to(ROOT))
    prior_git = prior["git_readback"]
    assert before == subprocess.check_output(["git", "show", f"{prior_git['commit']}:{paper_name}"])

    data, destinations = {}, {}
    for name, (old_folder, old_unit, new_folder, new_unit) in LAYOUTS.items():
        original, adaptive = RUNS / old_folder, RUNS / new_folder
        closed(original)
        if preflight and active(new_unit):
            continue
        closed(adaptive)
        data[name], destinations[name] = reconcile(base, bind, original, adaptive, old_unit, new_unit)

    if preflight:
        print(f"Preflight verified local Git receipts and registered rows for {', '.join(data)}.")
        return
    refresh_exit = int((RUNS / REFRESH / "QUEUE_EXIT").read_text())
    with base.locks():
        pass
    if refresh_exit == 0:
        closed(RUNS / REFRESH)
        bind(REFRESH_UNIT + "-readout", RUNS / REFRESH / "drive/RESULT.json", RUNS / REFRESH / "drive/METHOD_SCREEN.json")

    counts = outcome(data)
    comparisons = paired_counts(data)
    main_text, supplement = write_text(data, destinations)
    revised = update_manuscript(before.decode("utf-8"), main_text).encode("utf-8")
    once = OUT / "QUEUE.once"
    record.save(once, (datetime.now(timezone.utc).isoformat() + "\n").encode())
    assert PAPER.read_bytes() == before
    record.save(SUPPLEMENT, supplement.encode("utf-8"))
    temporary = OUT / "MANUSCRIPT.next"
    record.save(temporary, revised)
    temporary.replace(PAPER)
    proof = OUT / "drive/RESULT.json"
    proof.parent.mkdir()
    record.save(proof, record.transport.encoded({
        "status_counts": counts, "paired_outcomes": comparisons, "sources": destinations, "ledgers": data,
        "prior_archived_manuscript_commit": prior_git["commit"],
        "prior_archived_manuscript_sha256": hashlib.sha256(before).hexdigest(),
        "updated_manuscript_sha256": hashlib.sha256(revised).hexdigest(),
        "refresh_queue_exit": refresh_exit, "new_physical_steps": 0, "new_solver_calls": 0,
        "new_formal_assignments": 0,
    }))
    paths = sorted({*sources, once, proof, PAPER, SUPPLEMENT})
    tag = WAVE + "-readout"

    def release_api(route, *, value=None):
        if route == f"{record.API}/releases":
            value["body"] = "Certified-speed development comparisons with twelve registered slots on three known layouts."
        return base.transport_api(route, value=value)

    with base.locks():
        record.sync(paths, "Report certified-speed paired development in the Phase manuscript")
        record.transport.api = release_api
        try:
            record.archive(OUT, tag + "-20261206", extra=paths)
        finally:
            record.transport.api = base.transport_api
    bind(tag, proof, PAPER, SUPPLEMENT)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preflight", action="store_true")
    args = parser.parse_args()
    if args.preflight:
        main(preflight=True)
    else:
        try:
            main()
        except BaseException:
            (OUT / "QUEUE_EXIT").write_text("1\n")
            raise
        else:
            (OUT / "QUEUE_EXIT").write_text("0\n")
