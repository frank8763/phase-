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
WAVE = "phase-v2522-heldout-dynamic-zero-admission"
PRIOR = RUNS / "v2520_heldout_delayed_visibility"
PRIOR_WAVE = "phase-v2520-heldout-delayed-visibility"
GEOMETRY = RUNS / "v2515_heldout_dynamic_registration"
MAP = RUNS / "v2513_heldout_map_native_admission" / "south_offset_gate"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    marker = RUNS / "v2521_combined_heldout_static_readout/QUEUE_EXIT"
    until = time.monotonic() + 19100
    while not marker.is_file():
        assert time.monotonic() < until
        assert subprocess.run(["systemctl","--user","is-active","--quiet",
                               "phase-v2521-combined-heldout-static-readout"]).returncode == 0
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
    source = [once, *(HERE / n for n in ("PROTOCOL.md", "dispatch.py", "run.py"))]

    def bind(path, tag):
        receipt = helper.receipt(tag)
        binder.bound_git(base, path, receipt)
        source.extend((path, receipt))
        return base.read(path)

    delayed = bind(PRIOR / "drive/RESULT.json", PRIOR_WAVE+"-readout")
    gtag = "phase-v2515-heldout-dynamic-registration-readout"
    geometry = bind(GEOMETRY / "drive/RESULT.json", gtag)
    config = bind(EXP / "v2515_heldout_dynamic_registration/REGISTRATION.json", gtag)
    mtag = "phase-v2513-heldout-map-native-admission-south-offset-gate-native-zero"
    public_map = bind(MAP / "PUBLIC_MAP.json", mtag)
    static_task = bind(MAP / "TASK.json", mtag)
    source += [EXP / name for name in ("v2513_heldout_map_native_admission/scene.py",
               "v855_renewal_worker/KNOWN_FIELD.json", "v2299_visible_crossing_reference/scene.py",
               "v858_nav2_verified/vehicle.py", "v2390_dense_causal_prospective/run.py",
               "v2382_shifted_crossing_pairs/run.py", "v2307_causal_crossing/policy.py",
               "v2315_adaptive_crossing/adaptive.py")]
    states = {}
    for row, original in zip(delayed["conditions"], geometry["conditions"], strict=True):
        condition = row["condition"]
        assert condition == original["condition"] and condition in config["registered_conditions"]
        key = condition["id"]
        states[key] = {"qualification": "unexecuted", "new_physical_steps": 0}
        if not row["eligible_for_native_zero_delayed_observer"]:
            continue
        task = {**static_task, "task_id": key, "dynamic": True, "seed": condition["seed"],
                "phase": condition["phase_rad"], "actor": config["actor"],
                "oracle_wait_s": original["first_offline_wait_witness"]["wait_s"],
                "nominal_clearance_lower_m": original["first_offline_wait_witness"]["minimum_m"],
                "actor_static_clearance_lower_m": geometry["actor_sweep_static_lower_m"]}
        folder = OUT / key
        folder.mkdir()
        for name,value in (("TASK.json",task),("PUBLIC_MAP.json",public_map)):
            path = folder / name
            record.save(path,record.transport.encoded(value))
            source.append(path)

    frozen = OUT / "SOURCE_READBACK.json"
    transfer.git_scope(base, record, source, "Freeze actual delayed-visibility scene and public stop check", frozen)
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
            console = helper.invoke(base,label,"measure",180)
            scope = folder / "REFERENCE"
            receipt = helper.publish(base,label+"-native-zero",scope,[*source,frozen,console])
            publications.append(receipt)
            result = scope / "drive/RESULT.json"
            state["release_id"] = base.read(receipt)["release_id"]
            if not result.is_file():
                state["qualification"] = "technical_censor"
                continue
            binder.bound_git(base,result,receipt)
            state["qualification"] = "admitted" if base.read(result)["passed"] else "safety_refusal"
    finally:
        with base.locks():
            assert not review.exists()
            saved.rename(review)

    summary = OUT / "SUMMARY"
    (summary / "drive").mkdir(parents=True)
    record.save(summary/"drive/RESULT.json", record.transport.encoded({
        "conditions": states, "new_formal_outcomes": 0, "new_physical_steps": 0,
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
