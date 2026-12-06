"""Score identical recorded native commands under old and fresh actor tubes."""
import json
import os
import sys

import numpy as np

from dispatch import ARMS, CASE, EXP, OUT, PHYSICAL, REGISTERED, ROOT, SITE, load


def evaluate(arm, prefix, dense, fixture, exact, views):
    drive = PHYSICAL / SITE / CASE / arm / "drive"
    rows = [json.loads(line) for line in (drive / "NATIVE_DECISIONS.jsonl").read_text().splitlines()]
    refused = [row for row in rows if row["type"] == "REFUSE"]
    if not refused:
        return {"tested": False, "terminal": rows[-1]}
    assert len(refused) == 1
    rejected = refused[0]
    task = dense.ref.read(REGISTERED / "CANDIDATE_TASKS.json")["tasks"][CASE]
    prefix.DENSE = drive
    vehicle, packet, setup, gate, archive, original = prefix.replay_prefix(dense, fixture, exact, task,
                                                                           OUT / arm)
    start, end = original["native_tick"], rejected["native"]
    for tick in range(start, end + 1):
        if tick % 5 == 0:
            packet = vehicle.scan()
            gate.observe(packet)
        if tick < end:
            applied = vehicle.commands[tick]
            vehicle.step(applied[1], applied[2], applied[5])
    assert vehicle.maximum_ctrl_error == 0.
    origin = dense.base.current_origin(vehicle)
    screen = dense.online.branch.screen
    _, _, lo, hi = archive
    shift = end-start
    length = original["pulse_native"] - shift
    retained = lo[shift:], hi[shift:]
    saved_pulses = dense.PULSES
    dense.PULSES = (length,)
    try:
        fresh, _, new_lo, new_hi = dense.certificate(gate, origin, packet["time"])
    finally:
        dense.PULSES = saved_pulses
    assert fresh["dense_available"] and len(new_lo) == len(retained[0])
    evaluations = {}
    for name, (lower, upper) in (("retained", retained), ("fresh", (new_lo, new_hi))):
        actor = exact.actor_at(setup["actor"], packet["time"] + .01*np.arange(len(lower)))
        outside = np.min(np.max(np.maximum(lower-actor[:,None,:],actor[:,None,:]-upper),axis=2),axis=1)
        assert float(outside.max()) <= 1e-7
        evaluations[name] = views.score(screen, gate, origin, task, 5, rejected["command"], lower, upper)
    old = evaluations["retained"]
    for key in ("actor_m", "static_m", "rollout_state_sha256", "rollout_ctrl_sha256"):
        assert old[key] == rejected["certificate"][key], (arm, key)
        if key != "actor_m":
            assert old[key] == evaluations["fresh"][key]
    assert old["common_safety_prediction_pass"] == rejected["certificate"]["admitted"] == False
    return {"tested": True, "refusal_native": end, "additional_measured_packets": shift//5,
            "frozen_command": rejected["command"], "analytic_comparison": evaluations}


def main():
    assert sys.argv[1:] == ["saved", "compare"]
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    locks = load(EXP / "v2323_global_static_pair/dispatch.py").locks
    prefix = load(EXP / "v2476_b_native_preflight_binding/run.py")
    dense = load(EXP / "v2390_dense_causal_prospective/run.py")
    fixture = load(EXP / "v2352_online_entry_trace_validation/screen.py")
    exact = load(EXP / "v2385_shifted_certificates_attribution/screen.py")
    views = load(EXP / "v2469_dynamic_native_proposal_binding/run.py")
    with locks():
        proof = dense.ref.read(OUT / "SOURCE_READBACK.json")
        assert all(dense.online.branch.sha(ROOT / name) == sha for name, sha in proof["files"].items())
        outcome = {arm: evaluate(arm, prefix, dense, fixture, exact, views) for arm in ARMS}
    (OUT / "drive").mkdir()
    dense.online.branch.write(OUT / "drive/RESULT.json", {
        "passed": True, "arms": outcome, "new_physical_steps": 0, "new_formal_tasks": 0,
    })


if __name__ == "__main__":
    main()
