"""Publish the measured pairs across both layouts with their exact endpoints."""
from datetime import datetime, timezone
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import time

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
EXP,RUNS=ROOT/"experiments",ROOT/"runs"
OUT=RUNS/HERE.name
WAVE="phase-v2554-paired-dynamic-evidence-readout"
VERTICAL="phase-v2553-vertical-moving-axis-ablation"
SOUTH="phase-v2545-heldout-live-axis-ablation"
BANK="phase-v2552-far-full-stop-commitment-bank"
SCOPES={
    SOUTH:"v2545_heldout_live_axis_ablation",
    VERTICAL:"v2553_vertical_moving_axis_ablation",
    BANK:"v2552_far_full_stop_commitment_bank",
}


def load(path):
    spec=importlib.util.spec_from_file_location(path.parent.name,path)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def pair(layout,key,state):
    if not state.get("passed") or "pair" not in state:
        return {"layout":layout,"phase":key,"axis_ablation":state["classification"],
                "axis_memory":"paired_outcome_unavailable"}
    saved=state["pair"]
    vertical=layout=="vertical_offset_corridor"
    base_steps=saved["axis_memory_physical_steps" if vertical else "axis_memory_actual_steps"]
    base_stop=saved["axis_memory_terminal_distance_m" if vertical else "axis_memory_goal_distance_m"]
    base_status=saved["axis_memory_outcome" if vertical else "axis_memory"]
    new_steps=state["physical_steps"]
    new_stop=state["terminal_distance_m" if vertical else "goal_distance_m"]
    return {"layout":layout,"phase":key,"axis_memory":base_status,
            "axis_ablation":state["classification"],"memory_actual_steps":base_steps,
            "ablation_actual_steps":new_steps,"exact_common_native":saved["matched_native_states"],
            "first_command_difference_native":saved["first_command_difference_native"],
            "memory_terminal_m":base_stop,"ablation_terminal_m":new_stop,
            "memory_minus_ablation_native":base_steps-new_steps,
            "memory_terminal_advantage_m":new_stop-base_stop,
            "ablation_release_id":state["release_id"]}


def main():
    assert os.sched_getaffinity(0)=={5}
    os.chdir(ROOT)
    vertical=RUNS/SCOPES[VERTICAL]
    deadline=time.monotonic()+3150
    while not (vertical/"QUEUE_EXIT").is_file():
        assert time.monotonic()<deadline
        assert subprocess.run(["systemctl","--user","is-active","--quiet",VERTICAL+".service"]).returncode==0
        time.sleep(4)
    helper=load(EXP/"v2371_b_shifted_phase_pairs/dispatch.py")
    base=load(EXP/"v2323_global_static_pair/dispatch.py")
    binder=load(EXP/"v2397_vertical_source_continuation/dispatch.py")
    verify=load(EXP/"v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    helper.OUT,helper.HERE,helper.WAVE=OUT,HERE,WAVE
    for wave in (SOUTH,VERTICAL,BANK):
        verify(RUNS/SCOPES[wave])
    rows=[]
    sources=[HERE/"summarize.py"]
    for layout,wave in (("south_offset_gate",SOUTH),("vertical_offset_corridor",VERTICAL)):
        p=RUNS/SCOPES[wave]/"SUMMARY/drive/RESULT.json"
        receipt=helper.receipt(wave+"-summary")
        binder.bound_git(base,p,receipt)
        sources.extend((p,receipt))
        rows.extend(pair(layout,key,state) for key,state in base.read(p)["conditions"].items())
    assert len(rows)==4
    bank=RUNS/SCOPES[BANK]/"drive/RESULT.json"
    receipt=helper.receipt(BANK+"-readout")
    binder.bound_git(base,bank,receipt)
    sources.extend((bank,receipt))
    once=OUT/"QUEUE.once"
    with once.open("x") as f:
        f.write(datetime.now(timezone.utc).isoformat()+"\n")
    sources.append(once)

    table=ROOT/"docs/PHASE_MOVING_AXIS_MEMORY_TWO_LAYOUTS_20261206.md"
    names=("strict_arrival","safety_refusal","other_nonarrival","technical_censor","unexecuted","paired_outcome_unavailable")
    counts={mode:{name:sum(row[mode]==name for row in rows) for name in names}
            for mode in ("axis_memory","axis_ablation")}
    bank_rows=base.read(bank)["trials"]
    record=base.record
    (OUT/"drive").mkdir()
    record.save(OUT/"drive/RESULT.json",record.transport.encoded({
        "pairs":rows,"counts":counts,"saved_duration_bank":[
            {"moving_native":r["movement_native"],"qualified":{k:v.get("qualified",False) for k,v in r["tubes"].items()}}
            for r in bank_rows],"new_physical_steps":0,"new_formal_outcomes":0,
    }))
    lines=[
        "# Causal axis-memory ablation in two moving-obstacle layouts",
        "",
        "Each pair shares its compiled map, registered phase, lidar seed, measured departure history,",
        "public route follower, actuator, prediction gate and full 2,200-step retained brake.",
        "The changed element is the axis-history memory used by the same causal forecaster.",
        "The south-offset baseline keeps the original technical-censor records alongside its",
        "supplemental independent evidence. Physical development arms have separate denominators.",
        "",
        "| Layout | Phase | Memory outcome | Ablation outcome | Exact common steps | Additional memory steps | Memory distance (m) | Ablation distance (m) |",
        "| --- | --- | --- | --- | ---: | ---: | ---: | ---: |",
    ]
    for row in rows:
        prefix=f"| {row['layout']} | {row['phase']} | {row['axis_memory']} | {row['axis_ablation']} |"
        if "exact_common_native" not in row:
            lines.append(prefix+" — | — | — | — |")
        else:
            lines.append(prefix+f" {row['exact_common_native']} | {row['memory_minus_ablation_native']} | {row['memory_terminal_m']:.6f} | {row['ablation_terminal_m']:.6f} |")
    lines+=["","## Interpretation","",
        "The primary endpoint is strict pose arrival after the complete stop. Additional moving steps and",
        "final distance describe progress within a pair. The two phases on one map share a layout and",
        "vehicle family. The available comparisons do not establish a cross-layout success-rate ordering.",
        "The saved far stopped root's duration bank did not extend the first five-step commitment",
        "under either actor envelope. No formal assignment was added.",""]
    record.save(table,"\n".join(lines).encode())
    helper.publish(base,"readout",OUT,[*sources,table])


if __name__=="__main__":
    try:
        main()
    except BaseException:
        (OUT/"QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT/"QUEUE_EXIT").write_text("0\n")
