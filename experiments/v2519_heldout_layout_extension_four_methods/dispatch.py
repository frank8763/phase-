"""Dispatch the frozen static ledger and archive every executed outcome."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import subprocess
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUNS = ROOT / "runs"
EXP = ROOT / "experiments"
OUT = RUNS / HERE.name
GEOMETRY = RUNS / "v2517_heldout_layout_extension"
ADMISSION = RUNS / "v2518_heldout_layout_native_admission"
ADMISSION_WAVE = "phase-v2518-heldout-layout-native-admission"
WAVE = "phase-v2519-heldout-layout-extension-four-methods"
METHODS = ("RP-CCR", "RPP", "DWA", "MPPI")
REFERENCE_AUDITS = ("REPLAY", "INDEPENDENT_AUDIT", "TRACE_AUDIT")
MATCHED_AUDITS = (*REFERENCE_AUDITS, "PAIR_AUDIT", "COMMON_GUARD_AUDIT", "CURVATURE_BANK_AUDIT")


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def ready(base, directory, audits):
    return all((directory / f"{name}.json").is_file() and base.read(directory / f"{name}.json")["passed"]
               for name in audits)


def physical_label(actual):
    assert actual["stop_native"] == 2200 and actual["final_stop_complete"]
    assert actual["bad_contacts"] == 0 and actual["minimum_actual_clearance_m"] >= .15-1.e-8
    if actual["development_pose_arrival"]:
        return "strict_arrival"
    ending = actual["termination"]
    if ending.startswith(("COMMON_STATIC_PREDICTION_AND_BRAKE_REFUSED",
                          "COMMON_COMMAND_DOMAIN_REFUSAL", "PREDICTED_COLLISION_RECOVERY_LIMIT")):
        return "safety_refusal"
    if ending in {"NORMAL_HORIZON", "POSE_STOP_TRIGGER"} or ending.startswith("RPCCR_LIVE_PROFILE_REJECTED:"):
        return "timeout_or_other_nonarrival"
    return "technical_censor"


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    marker = ADMISSION / "QUEUE_EXIT"
    until = time.monotonic()+8600
    while not marker.is_file():
        assert time.monotonic() < until
        assert subprocess.run(["systemctl", "--user", "is-active", "--quiet", ADMISSION_WAVE]).returncode == 0
        time.sleep(8)
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(ADMISSION)
    deadline = time.monotonic()+8900
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    binding = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    transfer = helper.load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py")
    indexer = helper.load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    original = helper.load(EXP / "v2395_vertical_static_comparison/dispatch.py")
    reference_binding = helper.load(EXP / "v2411_static_tracking_reserve_trial/dispatch.py")
    original.OUT = OUT
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    record = base.record
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    source = [once, HERE / "PROTOCOL.md", HERE / "run.py", HERE / "dispatch.py"]

    def bind(path, tag, *, read=True):
        receipt = helper.receipt(tag)
        binding.bound_git(base, path, receipt)
        source.extend((path, receipt))
        return base.read(path) if read else None

    prereg = EXP / "v2517_heldout_layout_extension/REGISTRATION.json"
    register = bind(prereg, "phase-v2517-heldout-layout-extension-readout")
    assert register["candidate_methods"] == list(METHODS) and register["static_assignments_registered"] == 8
    status = bind(ADMISSION / "SUMMARY/drive/RESULT.json", ADMISSION_WAVE + "-summary")
    admitted = [key for key, row in status["layouts"].items() if row["native_zero_status"] == "admitted"]
    assert set(admitted) <= {"staggered_partition", "vertical_offset_corridor"}
    tasks = {}
    inherited = {}
    zero_source = bind(ADMISSION / "SOURCE_READBACK.json", ADMISSION_WAVE + "-summary")
    inherited.update(zero_source["files"])
    build = RUNS / "v2411_static_tracking_reserve_trial/BUILD.json"
    cert_tag = "phase-v2411-static-tracking-reserve-north-south-full-pose-certificate"
    template = bind(RUNS / "v2411_static_tracking_reserve_trial/SOURCE_READBACK.json", cert_tag)
    for name, sha in template["files"].items():
        assert inherited.setdefault(name, sha) == sha, name
    source.extend((EXP / "v2408_vertical_reference_certificate/screen.py",
                   EXP / "v2398_vertical_refusal_diagnostic/screen.py",
                   EXP / "v2385_shifted_certificates_attribution/screen.py",
                   EXP / "v2400_vertical_common_grid/run.py",
                   EXP / "v2303_narrow_four_methods/run.py",
                   EXP / "v2281_strong_common_comparison/rpccr_bridge.py",
                   EXP / "v2296_rpccr_pose_goal/rpccr_pose.py"))
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    for key in admitted:
        tag = f"{ADMISSION_WAVE}-{key.replace('_','-')}-native-zero"
        scope = ADMISSION / key
        absolute = OUT / key
        absolute.mkdir()
        tasks[key] = bind(scope / "TASK.json", tag)
        public_map = scope / "PUBLIC_MAP.json"
        bind(public_map, tag)
        target = absolute / "PUBLIC_MAP.json"
        record.save(target, public_map.read_bytes())
        source.append(target)
        drive = scope / "REFERENCE/drive"
        assert bind(drive / "RESULT.json", tag)["passed"]
        archive = indexer.indexed_members(base, helper.receipt(tag), token)
        for filename in ("SETUP.json", "INITIAL_STATE.npz", "SENSORS.json.gz", "scene_model.mjb"):
            path = drive / "vehicle" / filename
            rel = str(path.relative_to(ROOT))
            assert binding.digest(record, path) == archive[rel]
            inherited[rel] = archive[rel]
    for name, sha in inherited.items():
        assert binding.digest(record, ROOT / name) == sha, name
    build_copy = OUT / "BUILD.json"
    record.save(build_copy, build.read_bytes())
    assert binding.digest(record, ROOT / base.read(build_copy)["binary_path"]) == base.read(build_copy)["binary_sha256"]
    task_file = OUT / "TASKS.json"
    record.save(task_file, record.transport.encoded({"tasks": tasks}))
    frozen = OUT / "SOURCE_READBACK.json"
    transfer.git_scope(base, record, [*source, build_copy, task_file],
                       "Freeze the second held-out static group and original controller budgets", frozen, inherited)
    shared = [*source, build_copy, task_file, frozen]
    states = {row["id"]: {"geometry": status["layouts"][row["id"]]["geometry"],
                          "reference": "unexecuted", "reference_certificate": "unexecuted",
                          "candidates": {method: {"classification": "unexecuted"} for method in METHODS}}
              for row in register["cases"]}
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    publications = []
    try:
        for key in admitted:
            if time.monotonic()+1300 > deadline:
                break
            row = states[key]
            label = key.replace("_","-")
            scope = OUT / key
            log = helper.invoke(base, label, "REFERENCE-drive", 660)
            reference = scope / "REFERENCE"
            drive = reference / "drive"
            reference_receipt = helper.publish(base, label+"-reference", reference, [*shared, log])
            publications.append(reference_receipt)
            row["reference"] = "technical_censor"
            if not (drive / "RESULT.json").is_file() or not ready(base, drive, REFERENCE_AUDITS):
                continue
            actual = base.read(drive / "RESULT.json")
            row["reference"] = physical_label(actual)
            if row["reference"] != "strict_arrival":
                continue
            assert original.bind_reference(base, helper, key, reference, reference_receipt)
            inputs = reference_binding.bind_certificate(base, scope, reference_receipt)
            cert = scope / "CERTIFICATE"
            (cert / "drive").mkdir(parents=True)
            log = helper.invoke(base, label, "certificate", 360)
            certificate = helper.publish(base, label+"-certificate", cert, [*shared, inputs, reference_receipt, log])
            publications.append(certificate)
            cert_path = cert / "drive/RESULT.json"
            if not cert_path.is_file():
                row["reference_certificate"] = "technical_censor"
                continue
            binding.bound_git(base, cert_path, certificate)
            row["reference_certificate"] = "admitted" if base.read(cert_path)["reference_gate_passed"] else "rejected"
            if row["reference_certificate"] != "admitted":
                continue
            for method in METHODS:
                disk = int(subprocess.check_output(["du","-s","--block-size=1",str(OUT)], text=True).split()[0])
                if time.monotonic()+960 > deadline or disk+384*1024**2 > 2*1024**3:
                    break
                candidate = scope / method
                drive = candidate / "drive"
                log = helper.invoke(base, label, method+"-drive", 660)
                extra = [*shared, certificate, scope/"PAIR_READBACK.json", log]
                terminal = drive / "RESULT.json"
                if terminal.is_file():
                    extra.append(helper.invoke(base, label, method+"-audit", 120))
                    extra.extend(file for name in MATCHED_AUDITS if (file := drive/f"{name}.json").is_file())
                for name in ("DECISIONS.jsonl", "COMMON_GUARD.jsonl", "profile/RPCCR_LIVE_PROFILE_PROOF.json",
                             "profile/RPCCR_LIVE_PROFILE_REJECTION.json"):
                    path = drive / name
                    if path.is_file():
                        extra.append(path)
                receipt = helper.publish(base, label+"-"+method.lower(), candidate, extra)
                publications.append(receipt)
                evidence = {"classification": "technical_censor", "release_id": base.read(receipt)["release_id"]}
                row["candidates"][method] = evidence
                if not terminal.is_file() or not ready(base, drive, MATCHED_AUDITS):
                    break
                binding.bound_git(base, terminal, receipt)
                actual = base.read(terminal)
                evidence.update(classification=physical_label(actual), normal_native=actual["normal_native"],
                                actual_native=actual["actual_native"], terminal_distance_m=actual["goal_distance_m"],
                                minimum_clearance_m=actual["minimum_actual_clearance_m"],
                                termination=actual["termination"])
                if evidence["classification"] == "technical_censor":
                    break
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
        record.save(OUT / "ASSIGNMENTS.json", record.transport.encoded(states))
    summary = OUT / "SUMMARY"
    (summary / "drive").mkdir(parents=True)
    record.save(summary / "drive/RESULT.json", record.transport.encoded({
        "layouts": states, "registered_static_assignments": 8, "registered_dynamic_assignments": 0,
    }))
    owner = OUT / "OWNED_CHILD"
    helper.publish(base, "summary", summary, [OUT/"ASSIGNMENTS.json", *shared, *publications,
                                             *([owner] if owner.is_file() else [])])


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
