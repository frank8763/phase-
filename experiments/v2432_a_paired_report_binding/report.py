"""Publish the exact scope of the static and dynamic observations."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import subprocess
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP = ROOT / "experiments"
RUNS = ROOT / "runs"
OUT = RUNS / "v2432_a_paired_report_binding"
WAVE = "phase-v2432-a-paired-report-binding"
FRONTIER = RUNS / "v2430_a_near_frontier_binding"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name,path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


def main():
    assert os.sched_getaffinity(0)=={5}
    os.chdir(ROOT)
    deadline=time.monotonic()+600
    while not (FRONTIER/"QUEUE_EXIT").is_file():
        assert time.monotonic()<deadline
        assert subprocess.run(["systemctl","--user","is-active","--quiet",
                               "phase-v2430-a-near-frontier-binding"]).returncode==0
        time.sleep(8)
    close=load(EXP/"v2417_a_uncertainty_attribution/dispatch.py")
    close.verify_closed(FRONTIER)
    helper=load(EXP/"v2371_b_shifted_phase_pairs/dispatch.py")
    base=helper.load(EXP/"v2323_global_static_pair/dispatch.py")
    publisher=helper.load(EXP/"v2397_vertical_source_continuation/dispatch.py")
    publisher.OUT,publisher.HERE,publisher.WAVE=OUT,HERE,WAVE
    publisher.configure(base,helper)
    record=base.record
    record.transport.api=base.transport_api
    with (OUT/"QUEUE.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    evidence_failure = OUT / "V2431_REPORT_FAILURE.console"
    with evidence_failure.open("x") as stream:
        subprocess.run(["journalctl", "--user", "-u", "phase-v2431-a-paired-evidence", "-o", "cat",
                        "--no-pager", "-n", "24"], stdout=stream, check=True)
    old = RUNS / "v2431_a_paired_evidence_readout"
    assert (old / "QUEUE_EXIT").read_text().strip() == "1"
    paths = [OUT / "QUEUE.once", HERE / "report.py", evidence_failure, old / "QUEUE_EXIT",
             EXP / "v2431_a_paired_evidence_readout/report.py", EXP / "v2429_a_paired_evidence_readout/report.py"]

    def check(path,tag):
        receipt=helper.receipt(tag)
        result=publisher.bound_git(base,path,receipt)
        paths.extend((path,receipt))
        return base.read(path),result["release"]

    root=RUNS/"v2426_a_late_paired_observation"
    scopes=["stationary","active"]
    actual={}
    for arm in scopes:
        scope=root/arm/"visible_crossing_A/PEEK/drive"
        tag=f"phase-v2426-a-late-paired-{arm}"
        result,url=check(scope/"RESULT.json",tag)
        assert result["termination"]=="LATE_OBSERVATION_COMPLETED" and result["stop_native"]==2200
        assert check(scope/"TRAJECTORY_AUDIT.json",tag)[0]["passed"]
        assert check(scope/"REPLAY.json",tag)[0]["passed"]
        prefix=check(scope/"PREFIX_AUDIT.json",tag)[0]["same_measured_prefix_native"]
        actual[arm]={"physical_native":result["actual_native"],"prefix_native":prefix,
            "minimum_actual_clearance_m":result["minimum_actual_clearance_m"],
            "terminal_distance_m":result["goal_distance_m"],"archive":url}
    measured,url=check(RUNS/"v2427_a_late_measurement_comparison/drive/RESULT.json",
                       "phase-v2427-a-late-measurement-comparison-readout")
    frontier,frontier_url=check(FRONTIER/"drive/RESULT.json","phase-v2430-a-near-frontier-binding-readout")
    for row in measured["cases"]:
        assert not row["causal_dense_admissions"]
        t=next(root for root in row["rows"] if root["native_tick"]==3750)
        a=next(x for x in t["actions"] if x["pulse_native"]==3400)
        assert a["predicted_endpoint"]
        actual[row["arm"]].update({"dense_lower_m":a["dense"]["actor_lower_m"],
                  "static_lower_m":a["broad"]["static_m"],"actor_evaluation_lower_m":a["evaluator_actor_floor_m"],
                  "required_m":a["broad"]["floor_m"]})
    core=OUT/"drive/RESULT.json"
    record.save(core,record.transport.encoded({"paired_observation":actual,"readout":url,
                       "followup":frontier,"new_formal_tasks":0}))
    paper=ROOT/"docs/PHASE_A_PAIRED_SENSING_LIMITS_20261206.md"
    with paper.open("x") as stream:
        print("# A paired sensing and the remaining navigation gap\n",file=stream)
        print("Both arms used the same initial state, actor scenario, measured first packet and unchanged broad admission. The initial active arm moved 250 steps. At step 2,750 both arms applied the same 750-step request and completed their original 2,200-step stop. Each arm independently reproduced its own prior measured prefix through step 2,750. The intervention is the initial observation position.\n",file=stream)
        print("| Initial observation | Physical steps | Measured minimum clearance (m) | Distance to line goal (m) |",file=stream)
        print("| --- | ---: | ---: | ---: |",file=stream)
        for arm,row in actual.items():
            print(f'| {arm} | {row["physical_native"]} | {row["minimum_actual_clearance_m"]:.3f} | {row["terminal_distance_m"]:.3f} |',file=stream)
        print("\nAt the same observed step 3,750 and fixed 3,400-step forward request, both original geometry and actual-actor offline evaluation could pass, while the causal actor envelope still refused. The full 2,200-step expected stop was included in every quantity.\n",file=stream)
        print("| Initial observation | Predicted static lower bound (m) | Actor evaluator lower bound (m) | Causal actor lower bound (m) | Required (m) |",file=stream)
        print("| --- | ---: | ---: | ---: | ---: |",file=stream)
        for arm,row in actual.items():
            print(f'| {arm} | {row["static_lower_m"]:.3f} | {row["actor_evaluation_lower_m"]:.3f} | {row["dense_lower_m"]:.3f} | {row["required_m"]:.3f} |',file=stream)
        print(f"\nThe later causally admissible navigation count is zero in both arms. The original static comparison and four B development pairs answer distinct questions. The evidence supports a visibility benefit at the fixed A condition while identifying the remaining forecast margin for whole navigation. [Measured certificates]({url}) · [Short-progress frontier]({frontier_url})",file=stream)
        assert frontier["registered_shared_pulse"] is None
        for case in frontier["cases"]:
            result=case["dense_frontier"]
            print(f"The furthest certified {case['viewpoint']} advance from the nearer view was "
                  f"{result['predicted_forward_displacement_m']:.3f} m under the fixed pulse grid.",
                  file=stream)
    helper.publish(base,"summary",OUT,[paper,*paths])


if __name__=="__main__":
    try:
        main()
    except BaseException:
        (OUT/"QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT/"QUEUE_EXIT").write_text("0\n")
