"""Check the tighter measurement support without changing the trajectory."""
import fcntl
import gzip
import hashlib
import importlib.util
import json
import os
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUNS = ROOT / "runs"
EXP = ROOT / "experiments"
OUT = RUNS / "v2423_periodic_strip_support"
ACTIVE = RUNS / "v2421_a_active_view_capture"
OLD = RUNS / "v2356_crossing_a_visible_reference"
PARENT = RUNS / "v2422_a_measured_view_comparison"
TICKS = tuple(range(2250,3001,250))
CASE = "visible_crossing_A"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def analytical(tube, reference):
    past = np.linspace(0., 28., 57)
    future = np.arange(28., 92.001, .05)
    rows = []
    for frequency in (.055,.06125,.068,.075):
        for phase in (-2.3,.3,1.4):
            amplitude = .90 * min(.08/frequency,.005/frequency**2)
            data = 1.4+amplitude*np.sin(frequency*past+phase)
            truth = 1.4+amplitude*np.sin(frequency*future+phase)
            intervals = np.column_stack((past,data-.015,data+.023))
            result = tube.bounds(reference,intervals,future)
            assert result is not None
            low, high, cells = result
            assert max(float((low-truth).max()),float((truth-high).max())) <= 0.
            rows.append({"frequency":frequency,"phase":phase,**cells})
    return rows


def test(run, exact, previous, support, parent, scope, is_active):
    read = run.ref.read
    drive = scope / CASE / ("PEEK/drive" if is_active else "REFERENCE/drive")
    vehicle = drive / "vehicle"
    setup = read(vehicle / "SETUP.json")
    task = read(ACTIVE / "CANDIDATE_TASKS.json")["tasks"]["visible_crossing_B"]
    run.entry.OUT = ACTIVE if is_active else RUNS / previous.SOURCES[OLD.name]
    gate = run.Gate(setup)
    adapter = exact.exact_adapter(run.ref,setup)
    commands = read(vehicle / "BODY_COMMANDS.json")
    with gzip.open(vehicle / "SENSORS.json.gz","rt") as stream:
        scans = json.load(stream)
    choice = {x["native"]:x["active" if is_active else "before"] for x in parent["matched_roots"]}
    index, reports = 0, []
    with np.load(vehicle / "NATIVE_TRACE.npz",allow_pickle=False) as trace:
        q, v, ctrl = trace["qpos"], trace["qvel"], trace["ctrl"][:,setup["actuator_ids"]]
        actor = setup["actor"]
        assert np.max(abs(exact.actor_at(actor,trace["time"])-trace["mocap_pos"][:,0,:2])) <= 1e-7
        for packet in scans:
            tick = packet["native_tick"]
            if tick > TICKS[-1]:
                break
            gate.observe(packet)
            if tick not in TICKS:
                continue
            while index < tick:
                assert np.array_equal(adapter.compute(*commands[index][1:]),ctrl[index]),index
                index += 1
            origin = run.ref.origin_module.physical_origin(q[tick-1],v[tick-1],adapter)
            stamp = packet["time"]
            history = [item for item in gate.history if item[0] >= stamp-40.]
            timeline = stamp+.01*np.arange(max(previous.PULSES)+run.STOP+1)
            bounds = support.bounds(run.refined,history,timeline)
            old = run.refined.bounds(history,timeline)
            assert old is not None
            checks = []
            for pulse, baseline in zip(previous.PULSES,choice[tick],strict=True):
                run.online.branch.PULSE = pulse
                proof, poses, lo, hi = run.base_certificate(gate,origin,stamp)
                assert proof == baseline["broad"] and len(poses)==pulse+run.STOP+1
                length = len(poses)
                before_low, before_high = (array[:length] for array in old)
                causal_low, causal_high = lo.min(axis=1), hi.max(axis=1)
                causal_low[:,1] = np.maximum(causal_low[:,1],before_low)
                causal_high[:,1] = np.minimum(causal_high[:,1],before_high)
                geometry = run.online.branch.screen

                def actor_margin(low,high):
                    return float(geometry.GEOMETRY.dynamic_lower(geometry.motion_tracker,
                        gate.footprint,poses[:,:3],low[:,None,:],high[:,None,:]).min()-.002)

                assert abs(actor_margin(causal_low,causal_high)-baseline["dense"]["actor_lower_m"]) <= 1e-12
                if bounds is not None:
                    low,high = causal_low.copy(),causal_high.copy()
                    low[:,1] = np.maximum(low[:,1],bounds[0][:length])
                    high[:,1] = np.minimum(high[:,1],bounds[1][:length])
                    if np.any(low>high):
                        low,high = causal_low,causal_high
                else:
                    low,high = causal_low,causal_high
                margin = actor_margin(low,high)
                truth = exact.actor_at(actor,timeline[:length])
                excess = previous.actor_coverage(low[:,None,:],high[:,None,:],truth)
                assert excess<=1e-7
                admitted = proof["legal_and_settled"] and baseline["predicted_endpoint"] and min(margin,proof["static_m"])>=proof["floor_m"]
                checks.append({"pulse_native":pulse,"old_actor_lower_m":baseline["dense"]["actor_lower_m"],
                    "new_actor_lower_m":margin,"static_lower_m":proof["static_m"],
                    "terminal_distance_m":baseline["terminal_distance_m"],
                    "predicted_endpoint":baseline["predicted_endpoint"],
                    "unchanged_rollout_state_sha256":proof["rollout_state_sha256"],
                    "unchanged_rollout_ctrl_sha256":proof["rollout_ctrl_sha256"],
                    "offline_coverage_excess_m":excess,"new_goal_admitted":bool(admitted)})
            reports.append({"native_tick":tick,"checks":checks,"support_cells":bounds[2] if bounds else None})
    assert tuple(r["native_tick"] for r in reports)==TICKS
    return {"viewpoint":"active" if is_active else "stationary","roots":reports}


def main():
    assert os.sched_getaffinity(0)=={2} and os.environ["PHASE_REPO"]==str(ROOT)
    assert Path("/proc/self/ns/net").stat().st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    source=json.loads((OUT/"SOURCE_READBACK.json").read_text())["files"]
    assert all(hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==sha for name,sha in source.items())
    run=load(EXP/"v2390_dense_causal_prospective/run.py")
    previous=load(EXP/"v2414_a_observation_first_dense/screen.py")
    exact=load(EXP/"v2385_shifted_certificates_attribution/screen.py")
    support=load(HERE/"tube.py")
    parent=run.ref.read(PARENT/"drive/RESULT.json")
    with (RUNS/"v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        RUNS/"v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner,plant):
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        tests=analytical(support,run.refined)
        cases=[test(run,exact,previous,support,parent,scope,active) for scope,active in ((OLD,False),(ACTIVE,True))]
    with (OUT/"drive/RESULT.json").open("x") as stream:
        json.dump({"analytic_tests":tests,"cases":cases,"new_physical_steps":0,
                   "new_formal_tasks":0},stream,indent=2,allow_nan=False)
        stream.write("\n")


if __name__=="__main__":
    main()
