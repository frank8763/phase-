"""Admit each delayed-observation actor on the unchanged verified held-out map."""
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
WAVE = "phase-v2549-vertical-full-stop-reference"
PRIOR = RUNS/"v2546_vertical_phase_departure_windows"
PRIOR_WAVE = "phase-v2546-vertical-phase-departure-windows"
MAP = RUNS/"v2518_heldout_layout_native_admission/vertical_offset_corridor"
MEASURED = RUNS/"v2526_heldout_dynamic_reference_departure/near_wall_at_start/drive"
STATIC = RUNS/"v2519_heldout_layout_extension_four_methods"


def load(path,name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    marker = RUNS/"v2548_vertical_causal_live_reference/QUEUE_EXIT"
    until = time.monotonic() + 1100
    while not marker.is_file():
        assert time.monotonic() < until
        assert subprocess.run(["systemctl","--user","is-active","--quiet",
                               "phase-v2548-vertical-causal-live-reference.service"]).returncode == 0
        time.sleep(8)
    assert marker.read_text().strip() == "0"
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(PRIOR)
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    binder = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    transfer = helper.load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py")
    record = base.record
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE

    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    source = [once, *(HERE / n for n in ("PROTOCOL.md", "dispatch.py", "run.py", "audit_stop.py"))]
    previous=RUNS/"v2547_vertical_dynamic_native_zero"
    old_summary=helper.receipt("phase-v2547-vertical-dynamic-native-zero-summary")
    old_result=previous/"SUMMARY/drive/RESULT.json"
    binder.bound_git(base,old_result,old_summary)
    assert all(value["qualification"]=="technical_censor" for value in base.read(old_result)["conditions"].values())
    source.extend((old_summary,old_result,previous/"QUEUE_EXIT"))

    def bind(path, tag):
        receipt = helper.receipt(tag)
        binder.bound_git(base, path, receipt)
        source.extend((path, receipt))
        return base.read(path)

    timing = bind(PRIOR/"drive/RESULT.json",PRIOR_WAVE+"-readout")
    original_tag = "phase-v2544-heldout-vertical-actor-geometry-readout"
    config = bind(EXP/"v2544_heldout_vertical_actor_geometry/REGISTRATION.json",original_tag)
    geometry = bind(RUNS/"v2544_heldout_vertical_actor_geometry/drive/RESULT.json",original_tag)
    assert geometry["geometry_pass"]
    mtag="phase-v2518-heldout-layout-native-admission-vertical-offset-corridor-native-zero"
    public_map=bind(MAP/"PUBLIC_MAP.json",mtag)
    static_task=bind(MAP/"TASK.json",mtag)
    measured_receipt=helper.receipt("phase-v2526-heldout-dynamic-reference-departure-near-wall-at-start")
    source.append(measured_receipt)
    indexer=helper.load(EXP/"v2434_b_factorial_certificate/dispatch.py")
    token=record.transport.run([str(record.transport.GH),"auth","token"]).stdout.decode().strip()
    members=indexer.indexed_members(base,measured_receipt,token)
    inherited={}
    for name in ("SETUP.json","SENSORS.json.gz"):
        file=MEASURED/"vehicle"/name
        relative=str(file.relative_to(ROOT))
        assert binder.digest(record,file)==members[relative]
        inherited[relative]=members[relative]
    build=STATIC/"BUILD.json"
    binary=ROOT/base.read(build)["binary_path"]
    assert binder.digest(record,binary)==base.read(build)["binary_sha256"]
    source.extend((build,binary,EXP/"v2547_vertical_dynamic_native_zero/horizontal_axis.py"))
    source += [EXP/name for name in ("v2513_heldout_map_native_admission/scene.py",
                "v2522_heldout_dynamic_zero_admission/run.py",
                "v2299_visible_crossing_reference/scene.py","v858_nav2_verified/vehicle.py",
                "v2531_heldout_dynamic_steering_gate/steering_certificate.py")]
    states={}
    for condition in config["phases"]:
        key=condition["key"]
        entry=timing["individual_windows"][key]["first"]
        states[key]={"qualification":"unexecuted","new_physical_steps":0}
        if entry is None:
            continue
        task={**static_task,"task_id":key,"dynamic":True,"seed":condition["seed"],"phase":condition["phase_rad"],
              "actor":config["actor"],"oracle_wait_s":entry["seconds"],"nominal_clearance_lower_m":entry["lower_m"],
              "actor_static_clearance_lower_m":geometry["actor_sweep_static_lower_m"]}
        folder=OUT/key
        folder.mkdir()
        for name,value in (("TASK.json",task),("PUBLIC_MAP.json",public_map)):
            path=folder/name
            record.save(path,record.transport.encoded(value))
            source.append(path)

    frozen = OUT / "SOURCE_READBACK.json"
    transfer.git_scope(base,record,source,"Freeze vertical phases for full physical public-strip stationary brake",frozen,inherited)
    review, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert review.read_text().startswith("V2332 alternate dynamic phase closed")
        review.rename(saved)
    publications = []
    try:
        for key, state in states.items():
            folder = OUT / key
            if not folder.is_dir():
                continue
            label = key.replace("_","-")
            console = helper.invoke(base,label,"measure",360)
            scope = folder / "REFERENCE"
            receipt = helper.publish(base,label+"-full-stop",scope,[*source,frozen,console])
            publications.append(receipt)
            result = scope / "drive/RESULT.json"
            state["release_id"] = base.read(receipt)["release_id"]
            if not result.is_file():
                state["qualification"] = "technical_censor"
                continue
            binder.bound_git(base,result,receipt)
            terminal=base.read(result)
            state["qualification"]="admitted" if terminal["passed"] else "safety_refusal"
            state["new_physical_steps"]=terminal["new_physical_steps"]
            for name in ("REPLAY","INDEPENDENT_AUDIT","TRAJECTORY_AUDIT"):
                artifact=scope/"drive"/(name+".json")
                binder.bound_git(base,artifact,receipt)
                assert base.read(artifact)["passed"]
    finally:
        with base.locks():
            assert not review.exists()
            saved.rename(review)

    summary = OUT / "SUMMARY"
    (summary / "drive").mkdir(parents=True)
    record.save(summary/"drive/RESULT.json", record.transport.encoded({
        "conditions":states, "new_formal_outcomes":0,
        "new_physical_steps":sum(x["new_physical_steps"] for x in states.values()),
    }))
    owner = OUT / "OWNED_CHILD"
    helper.publish(base,"summary",summary,[*source,frozen,*publications,*([owner] if owner.is_file() else [])])


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT/"QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT/"QUEUE_EXIT").write_text("0\n")
