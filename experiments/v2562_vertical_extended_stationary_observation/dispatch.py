"""Admit the same additional stationary observation in both phases."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP,RUNS = ROOT/"experiments",ROOT/"runs"
OUT = RUNS/HERE.name
PRIOR = RUNS/"v2549_vertical_full_stop_reference"
SCREEN = RUNS/"v2561_vertical_causal_departure_windows"
STATIC = RUNS/"v2519_heldout_layout_extension_four_methods"
WAVE = "phase-v2562-vertical-extended-stationary-observation"
PHASES = ("horizontal_east_limit","horizontal_west_limit")


def load(path,name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name,path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main(preflight=False):
    assert os.sched_getaffinity(0)=={5}
    os.chdir(ROOT)
    closed = load(EXP/"v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for scope in (PRIOR,SCREEN):
        assert (scope/"QUEUE.once").is_file()
        closed(scope)
    helper = load(EXP/"v2371_b_shifted_phase_pairs/dispatch.py")
    base = load(EXP/"v2323_global_static_pair/dispatch.py")
    binding = load(EXP/"v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP/"v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP/"v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.OUT,helper.HERE,helper.WAVE = OUT,HERE,WAVE
    record = base.record
    token = record.transport.run([str(record.transport.GH),"auth","token"]).stdout.decode().strip()
    screen = SCREEN/"drive/RESULT.json"
    screen_receipt = helper.receipt("phase-v2561-vertical-causal-departure-windows-readout")
    binding.bound_git(base,screen,screen_receipt)
    values = base.read(screen)
    assert values["passed"] and set(values["conditions"])==set(PHASES)
    assert all(not arm.get("causal_candidates_verified_for_coverage")
               for roots in values["conditions"].values() for root in roots for arm in root["methods"].values())
    build = STATIC/"BUILD.json"
    binary = ROOT/base.read(build)["binary_path"]
    assert binding.digest(record,binary)==base.read(build)["binary_sha256"]
    sources = [screen,screen_receipt,build,binary,
               *(HERE/name for name in ("PROTOCOL.md","dispatch.py","run.py","audit.py")),
               *(EXP/name for name in (
                   "v2551_vertical_common_full_stop_departure/run.py",
                   "v2551_vertical_common_full_stop_departure/audit.py",
                   "v2522_heldout_dynamic_zero_admission/run.py",
                   "v2352_online_entry_trace_validation/screen.py",
                   "v2385_shifted_certificates_attribution/screen.py",
                   "v2531_heldout_dynamic_steering_gate/steering_certificate.py",
                   "v2547_vertical_dynamic_native_zero/horizontal_axis.py",
               ))]
    raw = {}
    for key in PHASES:
        folder = PRIOR/key
        drive = folder/"REFERENCE/drive"
        tag = "phase-v2549-vertical-full-stop-reference-"+key.replace("_","-")+"-full-stop"
        receipt = helper.receipt(tag)
        sources.append(receipt)
        proofs = [folder/"TASK.json",folder/"PUBLIC_MAP.json",
                  *(drive/(name+".json") for name in ("RESULT","REPLAY","INDEPENDENT_AUDIT","TRAJECTORY_AUDIT"))]
        for file in proofs:
            binding.bound_git(base,file,receipt)
        for name in ("REPLAY","INDEPENDENT_AUDIT","TRAJECTORY_AUDIT"):
            assert base.read(drive/(name+".json"))["passed"]
        sources.extend(proofs)
        index = indexer.indexed_members(base,receipt,token)
        for name in ("SETUP.json","INITIAL_STATE.npz","NATIVE_TRACE.npz","CONTACTS.json.gz","SENSORS.json.gz"):
            file = drive/"vehicle"/name
            relative = str(file.relative_to(ROOT))
            assert binding.digest(record,file)==index[relative],relative
            raw[relative] = index[relative]
        print(f"{key}: actual stationary source and controls verified for a 6600-step continuation",flush=True)
    assert all(source.is_file() for source in sources)
    if preflight:
        return
    once = OUT/"QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    sources.append(once)
    remote = OUT/"SOURCE_READBACK.json"
    freeze(base,record,sources,"Freeze equal extended vertical stationary observations",remote,raw)
    gate,saved = ROOT/"REVIEW_PENDING",OUT/"PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    states = {phase:{"classification":"unexecuted","physical_steps":0} for phase in PHASES}
    releases = []
    try:
        for key in PHASES:
            log = helper.invoke(base,key.replace("_","-"),"capture",420)
            scope = OUT/key
            drive = scope/"drive"
            extras = [p for name in ("STATIONARY_CERTIFICATES.jsonl","OBSERVATION_AUDIT.json")
                      if (p:=drive/name).is_file()]
            owner = OUT/"OWNED_CHILD"
            receipt = helper.publish(base,key.replace("_","-"),scope,
                                     [*sources,remote,log,*extras,*([owner] if owner.is_file() else [])])
            releases.append(receipt)
            if (drive/"RESULT.json").is_file():
                for name in ("RESULT","REPLAY","INDEPENDENT_AUDIT","TRAJECTORY_AUDIT","OBSERVATION_AUDIT"):
                    file = drive/(name+".json")
                    binding.bound_git(base,file,receipt)
                    assert base.read(file)["passed"]
                states[key] = base.read(drive/"RESULT.json")
            else:
                states[key] = {"classification":"technical_censor",
                               "physical_steps":base.read(drive/"FAILURE.json").get("physical_steps")}
            states[key]["release_id"] = base.read(receipt)["release_id"]
            if states[key]["classification"]=="technical_censor":
                break
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
    summary = OUT/"SUMMARY"
    (summary/"drive").mkdir(parents=True)
    record.save(summary/"drive/RESULT.json",record.transport.encoded({"conditions":states,"new_formal_outcomes":0}))
    receipt = helper.publish(base,"summary",summary,[once,remote,*releases])
    binding.bound_git(base,summary/"drive/RESULT.json",receipt)


if __name__=="__main__":
    if sys.argv[1:]==["--preflight"]:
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
