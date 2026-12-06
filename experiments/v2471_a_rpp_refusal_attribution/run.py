"""Cross controlled forecast and command factors on the recorded refusal state."""
import gzip
import json
import os
import sys

import numpy as np

from dispatch import CASE, EXP, OUT, PREVIOUS, ROOT, load


def analyze(p, predictor, replay, exact):
    scope = PREVIOUS / CASE / "NAVIGATE/drive"
    files = scope / "vehicle"
    setup = p.ref.read(files / "SETUP.json")
    task = p.ref.read(PREVIOUS / "CANDIDATE_TASKS.json")["tasks"]["visible_crossing_B"]
    commands = p.ref.read(files / "BODY_COMMANDS.json")
    refusal, = [row for line in (scope / "RPP_DECISIONS.jsonl").read_text().splitlines()
                if (row := json.loads(line))["type"] == "REFUSE"]
    fixed, = [row for line in (scope / "ACTIVE_OBSERVATION.jsonl").read_text().splitlines()
              if (row := json.loads(line))["action"] == "SHARED_ENVELOPE"]
    first, last = fixed["native"], refusal["native"]
    remaining = 7400 - last
    assert first == 4000 and 0 < last - first < 3400
    with gzip.open(files / "SENSORS.json.gz", "rt") as stream:
        scans = json.load(stream)
    with np.load(files / "NATIVE_TRACE.npz", allow_pickle=False) as data, np.load(
        files / "INITIAL_STATE.npz", allow_pickle=False
    ) as initial:
        trace = {name: data[name] for name in ("qpos", "qvel", "ctrl")}
        v = replay.SavedVehicle(trace, initial["state"], scans, commands, setup)
        actor = exact.actor_at(setup["actor"], data["time"])
        assert float(np.max(abs(actor - data["mocap_pos"][:, 0, :2]))) <= 1e-7
    v.adapter = exact.exact_adapter(p.ref, setup)
    p.dense.entry.OUT = PREVIOUS
    gate = p.dense.Gate(setup)
    envelopes = {}
    history = []
    for tick in range(last + 1):
        if tick % 5 == 0:
            packet = v.scan()
            gate.observe(packet)
            prior = [-5., 5.]
            if gate.estimate is not None:
                cells = np.asarray(gate.estimate["outer_state_cells"])
                prior = [float(cells[:, 0, 1].min()), float(cells[:, 1, 1].max())]
            history.append(({key: packet[key] for key in ("xy", "yaw", "time", "ranges")}, prior))
        if tick in (first, last):
            duration = 3400 if tick == first else remaining
            p.dense.online.branch.PULSE = duration
            origin = p.base.current_origin(v)
            base = p.dense.base_certificate(gate, origin, packet["time"])
            settled = bool(p.dense.online.rules.settled(
                [row["qvel"] for row in v.rows[-p.dense.online.rules.SETTLED_WINDOW:]]))
            proof, _, lower, upper = p.refined_forecast(gate, task, history, packet["time"], base, settled)
            if tick == first:
                assert proof == fixed["certificate"]
                offset = last - first
                envelopes["retained"] = lower[offset:], upper[offset:]
            else:
                assert proof["dense_available"]
                envelopes["fresh"] = lower, upper
        if tick < last:
            command = commands[tick]
            v.step(command[1], command[2], command[5])
    assert v.count == last and v.maximum_ctrl_error == 0.
    truth = exact.actor_at(setup["actor"], packet["time"] + .01 * np.arange(remaining + 2200 + 1))
    for lower, upper in envelopes.values():
        assert len(lower) == len(upper) == len(truth)
        excess = np.min(np.max(np.maximum(lower-truth[:,None,:], truth[:,None,:]-upper),axis=2),axis=1)
        assert float(excess.max()) <= 1e-7
    screen = p.dense.online.branch.screen
    native_speed, native_yaw = refusal["command"]
    macro_speed = p.dense.online.rules.SPEED
    predictions = []
    for envelope, (lower, upper) in envelopes.items():
        for speed_name, speed in (("native", native_speed), ("macro", macro_speed)):
            for curvature_name, curvature in (("native", native_yaw/native_speed), ("straight", 0.)):
                command = [speed, speed * curvature]
                for length in (5, remaining):
                    result = predictor.score(screen, gate, origin, task, length, command, lower, upper)
                    predictions.append({"envelope": envelope, "speed": speed_name,
                        "curvature": curvature_name, "command": command, **result})
    original = predictions[0]
    for name in ("actor_m", "static_m", "rollout_state_sha256", "rollout_ctrl_sha256"):
        assert original[name] == refusal["certificate"][name], name
    assert original["common_safety_prediction_pass"] == refusal["certificate"]["admitted"]
    return {"passed": True, "first_refusal_native": last, "measured_stop_root_eligible": settled,
            "original": refusal, "forecast_grid": predictions, "new_physical_steps": 0, "new_formal_tasks": 0}


def main():
    assert sys.argv[1:] == ["registered", "compute"]
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    p = load(EXP / "v2439_a_causal_paired_navigation/run.py")
    locks = load(EXP / "v2323_global_static_pair/dispatch.py").locks
    predictor = load(EXP / "v2469_dynamic_native_proposal_binding/run.py")
    replay = load(EXP / "v2352_online_entry_trace_validation/screen.py")
    exact = load(EXP / "v2385_shifted_certificates_attribution/screen.py")
    with locks():
        source = p.ref.read(OUT / "SOURCE_READBACK.json")
        assert all(p.dense.online.branch.sha(ROOT / name) == sha for name, sha in source["files"].items())
        result = analyze(p, predictor, replay, exact)
    (OUT / "drive").mkdir()
    p.dense.online.branch.write(OUT / "drive/RESULT.json", result)


if __name__ == "__main__":
    main()
