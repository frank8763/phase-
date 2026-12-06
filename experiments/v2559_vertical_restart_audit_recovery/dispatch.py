"""Recover existing east evidence, then run the unexecuted west phase."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP,RUNS = ROOT/"experiments",ROOT/"runs"
OUT = RUNS/HERE.name
WAVE = "phase-v2559-vertical-restart-audit-recovery"
PARENT = RUNS/"v2557_vertical_receding_restart"
PRIOR = RUNS/"v2549_vertical_full_stop_reference"
REFERENCE = RUNS/"v2551_vertical_common_full_stop_departure"
SCREEN = RUNS/"v2556_vertical_stopped_lane_readback"
STATIC = RUNS/"v2519_heldout_layout_extension_four_methods"
PHASES = ("horizontal_east_limit","horizontal_west_limit")
EAST,WEST = PHASES


def load(path,name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name,path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main(preflight=False):
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    assert (PARENT/"QUEUE_EXIT").read_text().strip() == "1" and (PARENT/"QUEUE.once").is_file()
    current = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    unit,pid,ticks,boot = (PARENT/"OWNED_CHILD").read_text().split()
    assert unit.endswith("-horizontal-east-limit-capture") and not (PARENT/WEST).exists()
    stat = Path("/proc")/pid/"stat"
    if stat.is_file():
        assert boot != current or stat.read_text().rsplit(")",1)[1].split()[19] != ticks
    base = load(EXP/"v2323_global_static_pair/dispatch.py")
    helper = load(EXP/"v2371_b_shifted_phase_pairs/dispatch.py")
    binding = load(EXP/"v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP/"v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP/"v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.OUT,helper.HERE,helper.WAVE = OUT,HERE,WAVE
    record = base.record
    receipt = helper.receipt("phase-v2557-vertical-receding-restart-horizontal-east-limit")
    parent_source = PARENT/"SOURCE_READBACK.json"
    east = PARENT/EAST/"drive"
    proofs = [east/name for name in ("FAILURE.json","REPLAY.json","MATCHED_PREFIX.jsonl",
                                     "RESTART_CERTIFICATES.jsonl","INDEPENDENT_AUDIT.json","CAPABILITY_SUMMARY.json")]
    console = PARENT/"horizontal-east-limit-capture.console"
    for path in (parent_source,console,*proofs):
        binding.bound_git(base,path,receipt)
    assert "has no attribute 'drive'" in console.read_text()
    assert base.read(east/"REPLAY.json")["passed"] and base.read(east/"INDEPENDENT_AUDIT.json")["passed"]
    assert base.read(east/"FAILURE.json")["physical_steps"] == base.read(east/"REPLAY.json")["replay_native"]
    raw = dict(base.read(parent_source)["files"])
    token = record.transport.run([str(record.transport.GH),"auth","token"]).stdout.decode().strip()
    index = indexer.indexed_members(base,receipt,token)
    for name in ("SETUP.json","BODY_COMMANDS.json","SENSORS.json.gz","NATIVE_TRACE.npz","CONTACTS.json.gz","INITIAL_STATE.npz"):
        path = east/"vehicle"/name
        relative = str(path.relative_to(ROOT))
        assert binding.digest(record,path) == index[relative],relative
        raw[relative] = index[relative]
    for relative,digest in raw.items():
        assert binding.digest(record,ROOT/relative) == digest,relative
    sources = [receipt,parent_source,console,*proofs,PARENT/"QUEUE_EXIT",
               *(HERE/name for name in ("PROTOCOL.md","dispatch.py","run.py","audit.py"))]
    assert all(p.is_file() for p in sources)
    if preflight:
        print("East immutable evidence verified; west remains unattempted")
        return
    once = OUT/"QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    sources.append(once)
    remote = OUT/"SOURCE_READBACK.json"
    freeze(base,record,sources,"Freeze preserved vertical replay and unused west restart with audit entrance fix",remote,raw)
    gate,saved = ROOT/"REVIEW_PENDING",OUT/"PRIOR_REVIEW_GATE"
    states = {EAST:{"original_classification":"technical_censor","supplementary_status":"not_verified",
                    "physical_steps":base.read(east/"REPLAY.json")["replay_native"]},
              WEST:{"classification":"unexecuted","physical_steps":0}}
    releases = []
    owner = OUT/"OWNED_CHILD"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    try:
        log = helper.invoke(base,"horizontal-east-limit","audit",600)
        branch = OUT/EAST
        destination = branch/"drive"
        causal = destination/"CAUSAL_AUDIT.json"
        east_extras = [causal] if causal.is_file() else []
        eastern = helper.publish(base,"east-audit",branch,[*sources,remote,log,owner,*east_extras])
        releases.append(eastern)
        if (destination/"RESULT.json").is_file():
            for name in ("RESULT","TRAJECTORY_AUDIT","CAUSAL_AUDIT"):
                file = destination/(name+".json")
                assert base.read(file)["passed"]
                binding.bound_git(base,file,eastern)
            states[EAST].update(base.read(destination/"RESULT.json"),release_id=base.read(eastern)["release_id"])
        if states[EAST].get("supplementary_classification") in ("strict_arrival","safety_refusal","other_nonarrival"):
            log = helper.invoke(base,"horizontal-west-limit","capture",1500)
            scope = OUT/WEST
            drive = scope/"drive"
            extras = [p for name in ("MATCHED_PREFIX.jsonl","RESTART_CERTIFICATES.jsonl","CAUSAL_AUDIT.json")
                      if (p:=drive/name).is_file()]
            western = helper.publish(base,"west-physical",scope,[*sources,remote,eastern,log,owner,*extras])
            releases.append(western)
            if (drive/"RESULT.json").is_file():
                for name in ("RESULT","REPLAY","INDEPENDENT_AUDIT","TRAJECTORY_AUDIT","CAUSAL_AUDIT"):
                    proof = drive/(name+".json")
                    binding.bound_git(base,proof,western)
                    assert base.read(proof)["passed"]
                states[WEST] = {**base.read(drive/"RESULT.json"),"release_id":base.read(western)["release_id"]}
            else:
                states[WEST] = {"classification":"technical_censor",
                                "physical_steps":base.read(drive/"FAILURE.json").get("physical_steps"),
                                "release_id":base.read(western)["release_id"]}
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
    scope = OUT/"SUMMARY"
    (scope/"drive").mkdir(parents=True)
    record.save(scope/"drive/RESULT.json",record.transport.encoded({"conditions":states,"new_formal_outcomes":0}))
    remote_summary = helper.publish(base,"summary",scope,[once,remote,*releases])
    binding.bound_git(base,scope/"drive/RESULT.json",remote_summary)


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
