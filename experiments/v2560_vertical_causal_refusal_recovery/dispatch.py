"""Freeze and dispatch two full-stop restart development references."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT/"experiments", ROOT/"runs"
OUT = RUNS/HERE.name
WAVE = "phase-v2560-vertical-causal-refusal-recovery"
PRIOR = RUNS/"v2549_vertical_full_stop_reference"
REFERENCE = RUNS/"v2551_vertical_common_full_stop_departure"
SCREEN = RUNS/"v2556_vertical_stopped_lane_readback"
CONTRAST = RUNS/"v2558_vertical_restart_refusal_contrast"
STATIC = RUNS/"v2519_heldout_layout_extension_four_methods"
PHASES = ("horizontal_east_limit", "horizontal_west_limit")


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main(preflight=False):
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    closed = load(EXP/"v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for scope in (PRIOR, REFERENCE, SCREEN, CONTRAST):
        assert (scope/"QUEUE.once").is_file()
        closed(scope)
    base = load(EXP/"v2323_global_static_pair/dispatch.py")
    helper = load(EXP/"v2371_b_shifted_phase_pairs/dispatch.py")
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    binding = load(EXP/"v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP/"v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP/"v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    record = base.record
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    screen_report = SCREEN/"drive/RESULT.json"
    screen_receipt = helper.receipt("phase-v2556-vertical-stopped-lane-readback-readout")
    binding.bound_git(base, screen_report, screen_receipt)
    screen = base.read(screen_report)
    assert screen["passed"] and screen["new_physical_steps"] == 0
    contrast_report = CONTRAST/"drive/RESULT.json"
    contrast_receipt = helper.receipt("phase-v2558-vertical-restart-refusal-contrast-readout")
    binding.bound_git(base,contrast_report,contrast_receipt)
    contrast = base.read(contrast_report)
    assert contrast["passed"] and contrast["new_physical_steps"] == 0
    build = STATIC/"BUILD.json"
    binary = ROOT/base.read(build)["binary_path"]
    assert binding.digest(record,binary) == base.read(build)["binary_sha256"]
    sources = [screen_report,screen_receipt,contrast_report,contrast_receipt,build,binary,
               *(HERE/name for name in ("PROTOCOL.md","dispatch.py","run.py","audit.py")),
               EXP/"v2551_vertical_common_full_stop_departure/run.py",
               EXP/"v2551_vertical_common_full_stop_departure/audit.py",
               EXP/"v2531_heldout_dynamic_steering_gate/steering_certificate.py",
               EXP/"v2547_vertical_dynamic_native_zero/horizontal_axis.py",
               EXP/"v2522_heldout_dynamic_zero_admission/run.py",
               EXP/"v2533_heldout_dynamic_reference_audit_recovery/run.py",
               EXP/"v2361_crossing_periodic_constraint_tube/tube.py",
               EXP/"v2558_vertical_restart_refusal_contrast/run.py",
               EXP/"v2352_online_entry_trace_validation/screen.py",
               EXP/"v2385_shifted_certificates_attribution/screen.py"]
    raw = {}
    for key in PHASES:
        label = key.replace("_","-")
        receipts = {
            REFERENCE: helper.receipt("phase-v2551-vertical-common-full-stop-departure-"+label),
            PRIOR: helper.receipt("phase-v2549-vertical-full-stop-reference-"+label+"-full-stop"),
        }
        for scope,receipt in receipts.items():
            directory = scope/key/("drive" if scope == REFERENCE else "REFERENCE/drive")
            sources.append(receipt)
            proofs = [directory/(name+".json") for name in ("RESULT","REPLAY","TRAJECTORY_AUDIT")]
            if scope == REFERENCE:
                proofs.extend((directory/"REFERENCE_CERTIFICATES.jsonl",directory/"INDEPENDENT_AUDIT.json"))
            else:
                proofs.extend((scope/key/"TASK.json",scope/key/"PUBLIC_MAP.json"))
            for file in proofs:
                binding.bound_git(base,file,receipt)
            sources.extend(proofs)
            members = indexer.indexed_members(base,receipt,token)
            names = ("SETUP.json","NATIVE_TRACE.npz","INITIAL_STATE.npz","SENSORS.json.gz","CONTACTS.json.gz") if scope == REFERENCE else ("NATIVE_TRACE.npz","SENSORS.json.gz")
            for name in names:
                path = directory/"vehicle"/name
                relative = str(path.relative_to(ROOT))
                assert binding.digest(record,path) == members[relative],relative
                raw[relative] = members[relative]
        entry = screen["conditions"][key]
        stop = entry["checkpoints"][-1]
        assert stop["elapsed_native"] == 2200 and stop["native"] == entry["full_stop_native"]
        assert stop["original"]["hold_qualified"] and stop["original"]["restart_qualified"]
        assert stop["original"]["restart"]["request"] == entry["fixed_original_request"]
        assert stop["native"] == base.read(REFERENCE/key/"drive/RESULT.json")["physical_steps"]
        event = contrast["conditions"][key]
        assert event["native"] == stop["native"]+5 and not event["qualified"]["refused"]["original"]
        assert event["qualified"]["speed_0.050"]["original"] or event["qualified"]["refused"]["periodic_history"]
        print(f"{key}: measured baseline and prospective refusal recovery verified at {event['native']}",flush=True)
    assert all(source.is_file() for source in sources)
    if preflight:
        return
    once = OUT/"QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    sources.append(once)
    remote = OUT/"SOURCE_READBACK.json"
    freeze(base,record,sources,"Freeze one causal online refusal rule for both registered vertical phases",remote,raw)
    gate,saved = ROOT/"REVIEW_PENDING",OUT/"PRIOR_REVIEW_GATE"
    states = {key:{"classification":"unexecuted","physical_steps":0} for key in PHASES}
    releases = []
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    try:
        for key in PHASES:
            scope = OUT/key
            label = key.replace("_","-")
            log = helper.invoke(base,label,"capture",1500)
            drive = scope/"drive"
            extras = [p for name in ("MATCHED_PREFIX.jsonl","RESTART_CERTIFICATES.jsonl","CAUSAL_AUDIT.json")
                      if (p:=drive/name).is_file()]
            owner = OUT/"OWNED_CHILD"
            receipt = helper.publish(base,label,scope,[*sources,remote,log,*extras,*([owner] if owner.is_file() else [])])
            releases.append(receipt)
            state = {"release_id":base.read(receipt)["release_id"]}
            if (drive/"RESULT.json").is_file():
                for name in ("RESULT","REPLAY","INDEPENDENT_AUDIT","TRAJECTORY_AUDIT","CAUSAL_AUDIT"):
                    file = drive/(name+".json")
                    binding.bound_git(base,file,receipt)
                    assert base.read(file)["passed"]
                state.update(base.read(drive/"RESULT.json"))
            else:
                state.update(classification="technical_censor",physical_steps=base.read(drive/"FAILURE.json").get("physical_steps"))
            states[key] = state
            if state["classification"] == "technical_censor":
                break
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
    summary = OUT/"SUMMARY"
    (summary/"drive").mkdir(parents=True)
    record.save(summary/"drive/RESULT.json",record.transport.encoded({
        "conditions":states,"new_formal_outcomes":0,
    }))
    receipt = helper.publish(base,"summary",summary,[once,remote,*releases])
    binding.bound_git(base,summary/"drive/RESULT.json",receipt)


if __name__ == "__main__":
    if sys.argv[1:] == ["--preflight"]:
        main(preflight=True)
        sys.exit(0)
    assert not sys.argv[1:]
    try:
        main()
    except BaseException:
        (OUT/"QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT/"QUEUE_EXIT").write_text("0\n")
