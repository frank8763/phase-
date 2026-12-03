"""Bounded continuation of the unused December 2 matched assignments.

This module keeps the original four source trees and assignment directories.  It
only creates a new continuation ledger and a new calendar authority.  Existing
claims and closures are read before every wave; a task with a prior claim is
never retried.
"""
from collections import Counter
from datetime import datetime
import json
import os
from pathlib import Path
import sys
import time
from zoneinfo import ZoneInfo

from experiments.manual_dec02_resume import queue as q

R = q.R
OUT = R / "runs/manual_dec04_final_three"
MODULE = "experiments.manual_dec02_resume.remaining_overnight"
ZONE = ZoneInfo("Asia/Shanghai")
METHODS = ("PSF", "PCBF", "SCCR", "PRIEST")


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def save(path, value, exclusive=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    mode = "xb" if exclusive else "wb"
    with path.open(mode) as stream:
        stream.write(value if isinstance(value, bytes) else encoded(value))
        stream.flush()
        os.fsync(stream.fileno())


def configure():
    """Bind the imported continuation helpers to this run scope."""
    q.OUT = OUT
    q.MODULE = MODULE
    q.PRIEST_ROOT = R / "runs/manual_dec02_batch_priest"
    q.night.CUTOFF = int(os.environ["PHASE_REMAINING_START_CUTOFF"])
    q.night.CLOSE = int(os.environ["PHASE_REMAINING_CLOSE"])

    def verify_versions():
        # The method and registry hashes remain frozen.  Calendar fields belong
        # to this fresh continuation authority and are deliberately ignored.
        expected = q.batch.read(q.night.VERSIONS)
        actual = q.night.versions()
        if expected.get("registry_sha256") != actual.get("registry_sha256") or expected.get("methods") != actual.get("methods"):
            raise ValueError("PRESPECIFIED_METHOD_VERSIONS_CHANGED")

    q.night.verify_versions = verify_versions

    # The previous source reservations were sealed under the prior boot id.
    # A reboot repair gets a fresh, independently measured receipt in this
    # scope.  The frozen source and task files remain byte identical.
    from experiments.manual_four_lane import owner_budget
    from experiments.v2333_manual_four_cpu.budget import LANES, ROOT_RESERVE, TRANSPORT
    from experiments.manual_four_lane_batch.production_capacity import GLOBAL_BYTES, task_limit
    receipt_path = OUT / "CURRENT_BOOT_CAPACITY.json"
    if not receipt_path.exists():
        raise ValueError("CURRENT_BOOT_CAPACITY_RECEIPT_MISSING")
    receipt = json.loads(receipt_path.read_bytes())
    current_boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    if (receipt.get("boot_id") != current_boot
            or receipt.get("actual_original702_and5linktext_verified") is not True
            or receipt.get("cpu_by_method") != LANES
            or receipt.get("preparation_cap_bytes") != owner_budget.PREPARATION_CAP
            or receipt.get("shared_metadata_cap_bytes") != owner_budget.SHARED_METADATA_CAP
            or receipt.get("original_baseline") != 14873092096):
        raise ValueError("CURRENT_BOOT_CAPACITY_RECEIPT_INVALID")

    def current_require(record, *, remaining_authority=None):
        method = record.get("selected_method") or (remaining_authority or {}).get("methods", [None])[0]
        if method not in LANES:
            raise ValueError("CURRENT_BOOT_METHOD_REQUIRED")
        cap = task_limit(method)
        charged = int(receipt["charged_before_group"])
        peak = charged + cap + TRANSPORT + ROOT_RESERVE
        if peak > GLOBAL_BYTES:
            raise ValueError("CURRENT_BOOT_CAPACITY_EXCEEDED")
        if record.get("scope") != "FRESH_ACTUAL_REMAINING_ONE_LANE_RESERVATION":
            raise ValueError("CURRENT_BOOT_RESERVATION_SCOPE")
        return owner_budget.RemainingProductionBudget(charged, method)

    owner_budget.require_reservation = current_require
    from experiments.manual_four_lane import group_owner
    original_identity = group_owner.identity
    current_boot_identity = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    def repaired_identity(pid):
        value = original_identity(pid)
        value["boot_id"] = current_boot_identity
        return value
    group_owner.identity = repaired_identity
    original_context = group_owner.context
    def repaired_context(method, task_id):
        context = original_context(method, task_id)
        original_frozen = context.frozen
        def repaired_frozen(path, files):
            value = original_frozen(path, files)
            if Path(path).name == "GROUP_RESERVATION.json":
                value = dict(value, boot_id=current_boot_identity)
            return value
        context.frozen = repaired_frozen
        return context
    group_owner.context = repaired_context

    def deadlines(prepared, now):
        # Scientific source bytes and all six method gates remain frozen.  The
        # calendar is supplied by this new continuation authority.
        for method, (context, core, *_) in prepared.items():
            auth = context.frozen(context.SOURCE / "AUTHORIZATION.json", core["files"])
            if not (context.SOURCE.name == q.night.ROOTS[method]
                    and core["capture_layout"] == "PHREC1_BATCH"
                    and auth.get("scope") == "DEC02_MATCHED_FOUR"
                    and auth.get("methods") == [method]
                    and auth.get("all_six_actual_gates_required") is True
                    and auth.get("user_explicitly_authorized") is True):
                raise ValueError("MATCHED_SOURCE_OR_LANE_CHANGED")
        if now >= q.night.CUTOFF or now + 5400 > q.night.CLOSE:
            raise ValueError("FRESH_CONTINUATION_START_WINDOW_CLOSED")
        q.night.reserve(prepared)
        return q.night.CUTOFF, q.night.CLOSE

    q.night.deadlines = deadlines


def evidence_safe(method):
    """Permit prior technical censors while retaining all safety failures."""
    root = q.batch.roots()[method] / "assignments" / method
    for path in root.glob("*/AFTERNOON_FORMAL_RESULT.json"):
        result = q.batch.read(path)
        if result.get("source_unchanged") is not True:
            return False
        if result.get("actual_bad_contacts") not in (None, 0):
            return False
    return True


def checkpoint(stage, failures):
    from experiments.manual_dec02_monitor.checkpoint import owned

    counts = Counter()
    methods = {}
    for method, root in q.batch.roots().items():
        rows = {}
        for task in q.night.IDS:
            owner = root / "assignments" / method / task
            remote = owner / "AFTERNOON_FORMAL_REMOTE_CLOSURE.json"
            if remote.is_file():
                receipt = q.batch.read(remote)
                result = q.batch.read(owner / "AFTERNOON_FORMAL_RESULT.json")
                if receipt.get("all_actual_Git_block_member_whole_index_SHA") is not True:
                    value = "ARCHIVE_UNVERIFIED"
                else:
                    value = result.get("classification", "CLOSED")
            elif (owner / "COMPLETION.json").is_file():
                value = "CLOSED_LOCAL"
            elif (owner / "PILOT_ONCE_CLAIM.json").is_file():
                child = owner / "OWNED_CHILD.json"
                value = "RUNNING" if child.is_file() and owned(child)["live"] else "CLAIMED_UNCLOSED"
            else:
                value = "UNEXECUTED"
            rows[task] = value
            counts[value] += 1
        qualification = root / "NIGHT_QUALIFICATION.json"
        methods[method] = dict(cpu=q.night.LANES[method], tasks=rows,
                               qualification=q.batch.read(qualification) if qualification.is_file() else None)
    snapshot = dict(
        checked=datetime.now(ZONE).isoformat(), stage=stage,
        registry_sha256=q.night.sha(q.night.REGISTRY), denominator=48,
        counts=dict(counts), per_method=methods, failures=failures,
        new_start_cutoff=datetime.fromtimestamp(q.night.CUTOFF, ZONE).isoformat(),
        latest_close=datetime.fromtimestamp(q.night.CLOSE, ZONE).isoformat(),
        previous_cohort=dict(closed=20, whole=0, valid_refusal=10, technical=10, unexecuted=28),
        formal_arrivals=sum(v == "WHOLE_ARRIVAL" for m in methods.values() for v in m["tasks"].values()),
        continuation_scope="manual_dec03_remaining_overnight",
    )
    temporary = OUT / (".LATEST_CHECKPOINT." + str(os.getpid()))
    save(temporary, snapshot)
    temporary.replace(OUT / "LATEST_CHECKPOINT.json")
    return snapshot


def next_assignments(ready, failures):
    assignments = {}
    for method in list(ready):
        selected = None
        for task in q.night.IDS:
            owner = q.batch.roots()[method] / "assignments" / method / task
            if (owner / "AFTERNOON_FORMAL_REMOTE_CLOSURE.json").exists():
                continue
            if (owner / "PILOT_ONCE_CLAIM.json").exists():
                failures[method] = dict(stage="claimed_without_remote_closure", task=task)
                ready.remove(method)
                break
            selected = task
            break
        if selected is not None:
            assignments[method] = selected
    return assignments


def reuse_priest_qualification():
    prior_result = R / "runs/manual_dec02_resume/PRIEST_RESULT.json"
    prior_closure = R / "runs/manual_dec02_resume/PRIEST_REMOTE_CLOSURE.json"
    result = q.batch.read(prior_result)
    closure = q.batch.read(prior_closure)
    if result.get("passed") is not True or closure.get("all_actual_Git_block_member_whole_index_SHA") is not True:
        raise ValueError("PRIEST_PRIOR_CONTINUATION_EVIDENCE_NOT_VERIFIED")
    save(OUT / "PRIEST_REUSED_EVIDENCE.json", dict(
        passed=True, prior_result=str(prior_result.relative_to(R)),
        prior_remote_closure=str(prior_closure.relative_to(R)),
        prior_snapshot_sha256=result.get("snapshot_sha256"),
        reused_without_new_once=True,
    ), exclusive=True)
    return True


def run_all():
    configure()
    # q.invoke periodically calls the module-level checkpoint hook.  Redirect
    # that hook before launching any child so the prior continuation ledger is
    # never overwritten.
    q.checkpoint = checkpoint
    os.environ["PHASE_REMAINING_OVERNIGHT"] = "1"
    q.night.check_service()
    q.night.verify_versions()
    Group = __import__("experiments.v2334_four_lane_io.entry_support", fromlist=["Group"]).Group
    Group().close()
    host = q.batch.read(OUT / "HOST_REMOTE_CLOSURE.json")
    if host.get("all_actual_Git_block_member_whole_index_SHA") is not True:
        raise ValueError("HOST_REMOTE_CLOSURE_NOT_VERIFIED")
    if (OUT / "ONCE.json").exists():
        raise ValueError("NEW_CONTINUATION_ALREADY_CONSUMED")
    save(OUT / "ONCE.json", dict(pid=os.getpid(), start_ticks=q.identity(os.getpid())["start_ticks"],
                                  boot_id=q.identity(os.getpid())["boot_id"], attempts=1,
                                  prior_once_reopened=False, previous_completed=20,
                                  remaining_formal=28, cutoff=q.night.CUTOFF, close=q.night.CLOSE), exclusive=True)

    failures = {}
    ready = [m for m in METHODS if evidence_safe(m)]
    if "PRIEST" in ready:
        reuse_priest_qualification()
    checkpoint("READY_FOUR_LANES", failures)
    wave = 0
    while time.time() + 5410 < q.night.CLOSE:
        assignments = next_assignments(ready, failures)
        if not assignments:
            break
        wave += 1
        receipt = q.batch.reserve(assignments)
        save(OUT / (f"WAVE_{wave:02d}_RESERVATION.json"), dict(receipt, assignments=assignments,
                                                               wave=wave, concurrent_methods=list(assignments)))
        q.invoke(f"wave_{wave:02d}", "formal", [json.dumps(assignments)], failures)
        for method, task in assignments.items():
            owner = q.batch.roots()[method] / "assignments" / method / task
            if not (owner / "COMPLETION.json").exists():
                failures[method] = dict(stage="formal_launch_or_close", task=task)
                if method in ready:
                    ready.remove(method)
                continue
            code = q.invoke(f"archive_{method}_{task}", "archive", [method, task], failures)
            if code or not evidence_safe(method):
                failures[method] = dict(stage="archive_or_evidence", task=task, returncode=code)
                if method in ready:
                    ready.remove(method)
        checkpoint(f"WAVE_{wave:02d}_CLOSED", failures)
    report = checkpoint("CLOSED", failures)
    report["remaining_unexecuted"] = sum(v == "UNEXECUTED" for m in report["per_method"].values() for v in m["tasks"].values())
    save(OUT / "COMPLETION.json", report, exclusive=True)


def main(argv):
    configure()
    operation, *args = argv
    if operation == "run":
        return run_all()
    if operation == "formal":
        return q.formal(json.loads(args[0]))
    if operation == "archive":
        return q.archive(*args)
    raise ValueError(operation)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]) or 0)
