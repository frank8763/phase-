"""Freeze the two late observation arms and close each physical record."""
from datetime import datetime, timezone
import importlib.util
import json
import os
from pathlib import Path
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUNS = ROOT / "runs"
EXP = ROOT / "experiments"
OUT = RUNS / "v2426_a_late_paired_observation"
CHECK = RUNS / "v2425_a_certified_progress_frontier"
ACTIVE = RUNS / "v2421_a_active_view_capture"
STATIONARY = RUNS / "v2356_crossing_a_visible_reference"
CASE = "visible_crossing_A"
WAVE = "phase-v2426-a-late-paired"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name,path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


def bind_prefixes(base, helper, wrapper, inherited):
    record=base.record
    token=record.transport.run([str(record.transport.GH),"auth","token"]).stdout.decode().strip()
    refs=[]
    for drive, name in ((STATIONARY/CASE/"REFERENCE/drive","phase-v2356-crossing-a-visible-reference"),
                        (ACTIVE/CASE/"PEEK/drive","phase-v2421-a-active-view-capture-capture")):
        closure=helper.receipt(name)
        proof=base.read(closure)
        assert proof["verified_blocks"] and proof["verified_members"]
        release=base.transport_api(f"{record.API}/releases/{proof['release_id']}")
        asset,=[item for item in release["assets"] if item["name"]=="ROUND.INDEX.json"]
        index=record.get_bytes(asset,token)
        assert record.transport.sha(index)==proof["index_sha256"]
        bound=json.loads(index)
        assert bound["sha256"]==proof["archive_sha256"]
        items={row["name"]:row["sha256"] for row in bound["members"]}
        for name in ("INITIAL_STATE.npz","NATIVE_TRACE.npz","BODY_COMMANDS.json","CONTACTS.json.gz","SENSORS.json.gz","SETUP.json"):
            path=drive/"vehicle"/name
            key=str(path.relative_to(ROOT))
            assert wrapper.digest(record,path)==items[key]
            assert inherited.setdefault(key,items[key])==items[key]
        refs.append(closure)
    return refs


def main():
    assert os.sched_getaffinity(0)=={5}
    os.chdir(ROOT)
    deadline=time.monotonic()+2640
    previous=load(EXP/"v2417_a_uncertainty_attribution/dispatch.py")
    previous.verify_closed(CHECK)
    helper=load(EXP/"v2371_b_shifted_phase_pairs/dispatch.py")
    base=helper.load(EXP/"v2323_global_static_pair/dispatch.py")
    wrapper=helper.load(EXP/"v2397_vertical_source_continuation/dispatch.py")
    wrapper.OUT,wrapper.HERE,wrapper.WAVE=OUT,HERE,WAVE
    wrapper.configure(base,helper)
    record=base.record
    record.transport.api=base.transport_api
    first=helper.receipt("phase-v2425-a-certified-progress-frontier-readout")
    result=CHECK/"drive/RESULT.json"
    old=CHECK/"SOURCE_READBACK.json"
    for p in (result,old):
        wrapper.bound_git(base,p,first)
    inherited=dict(base.read(old)["files"])
    for name,sha in inherited.items():
        assert wrapper.digest(record,ROOT/name)==sha,name
    receipts=bind_prefixes(base,helper,wrapper,inherited)
    cases=base.read(result)["cases"]
    assert [r["viewpoint"] for r in cases]==["stationary","active"]
    old_stationary=RUNS/"v2414_a_observation_first_dense/drive/RESULT.json"
    old_active=ACTIVE/"INITIAL_CERTIFICATE.json"
    wrapper.bound_git(base,old_stationary,helper.receipt("phase-v2414-a-observation-first-readout"))
    wrapper.bound_git(base,old_active,receipts[1])
    initial={"stationary":base.read(old_stationary)["cases"][0]["roots"][0]["hold"]["broad"],
             "active":base.read(old_active)}
    task_file=ACTIVE/"CANDIDATE_TASKS.json"
    preflight=ACTIVE/"PREFLIGHT.json"
    for path in (task_file,preflight):
        wrapper.bound_git(base,path,receipts[1])
    common = [HERE/name for name in ("PROTOCOL.md","run.py","audit.py","dispatch.py")]
    common += [result,old,first,*receipts,old_stationary,old_active]
    common += [EXP/name for name in ("v2421_a_active_view_capture/audit.py",
                                     "v2372_b_allocator_exact_audit/audit.py")]
    with (OUT/"QUEUE.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    state={}
    gate,saved=ROOT/"REVIEW_PENDING",OUT/"PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    closures=[]
    try:
        for item in cases:
            arm=item["viewpoint"]
            assert item["native_tick"]==2750
            candidate=next(row for row in item["checks"] if row["pulse_native"]==750)
            assert candidate["broad"]["admitted"]
            if time.monotonic()+900>deadline:
                break
            scope=OUT/arm
            scope.mkdir()
            tracks,pref,cert=(scope/name for name in ("CANDIDATE_TASKS.json","PREFLIGHT.json","REGISTERED_CERTIFICATES.json"))
            record.save(tracks,task_file.read_bytes())
            record.save(pref,preflight.read_bytes())
            record.save(cert,record.transport.encoded({"initial":initial[arm],"late":candidate["broad"]}))
            source=[*common,tracks,pref,cert]
            proof=scope/"SOURCE_READBACK.json"
            with base.locks():
                record.sync(source,f"Freeze the registered {arm} late sensing maneuver")
                remote=record.readback(source)
                files=dict(inherited)
                for name,sha in remote["files"].items():
                    assert files.setdefault(name,sha)==sha,name
                record.save(proof,record.transport.encoded({"commit":remote["commit"],"files":files}))
            state[arm]={"classification":"technical_censor"}
            console=helper.invoke(base,arm,"capture",720)
            episode=scope/CASE/"PEEK"
            drive=episode/"drive"
            extra=[*source,proof,console]
            for name in ("ACTIVE_OBSERVATION.jsonl","TRAJECTORY_AUDIT.json","PREFIX_AUDIT.json"):
                path=drive/name
                if path.is_file():
                    extra.append(path)
            receipt=helper.publish(base,arm,episode,extra)
            closures.append(receipt)
            if not (drive/"RESULT.json").is_file():
                break
            actual=base.read(drive/"RESULT.json")
            assert all(base.read(drive/f"{name}.json")["passed"] for name in (
                        "REPLAY","INDEPENDENT_AUDIT","TRAJECTORY_AUDIT"))
            classification=("completed_observation" if actual["termination"]=="LATE_OBSERVATION_COMPLETED"
                            else "safety_refusal")
            if classification=="completed_observation":
                assert base.read(drive/"PREFIX_AUDIT.json")["same_measured_prefix_native"]==2750
            state[arm]={"classification":classification,"physical_native":actual["actual_native"],
                         "verified_release":base.read(receipt)["release_id"],"terminal_xy":actual["final_body"][:2]}
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
        for arm in ("stationary","active"):
            state.setdefault(arm,{"classification":"unexecuted"})
        record.save(OUT/"ASSIGNMENTS.json",record.transport.encoded(state))
    summary=OUT/"SUMMARY"
    (summary/"drive").mkdir(parents=True)
    record.save(summary/"drive/RESULT.json",record.transport.encoded({
        "arms":state,"new_formal_tasks":0,"navigation_assignments":0}))
    extras=[OUT/"ASSIGNMENTS.json",OUT/"QUEUE.once",*closures]
    if (OUT/"OWNED_CHILD").is_file():
        extras.append(OUT/"OWNED_CHILD")
    helper.publish(base,"summary",summary,extras)


if __name__=="__main__":
    try:
        main()
    except BaseException:
        (OUT/"QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT/"QUEUE_EXIT").write_text("0\n")
