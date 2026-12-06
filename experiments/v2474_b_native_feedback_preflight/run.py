"""Rebuild the original B causal prefix, hold proof and native short commands."""
import gzip
import json
import os
import sys

import numpy as np

from dispatch import ARMS, CASE, DENSE, EXP, OUT, REFERENCE, REGISTERED, ROOT, SITE, load


def replay_prefix(dense, fixture, exact, task, output):
    files = DENSE / "vehicle"
    setup = dense.ref.read(files / "SETUP.json")
    commands = dense.ref.read(files / "BODY_COMMANDS.json")
    with gzip.open(files / "SENSORS.json.gz", "rt") as stream:
        scans = json.load(stream)
    with np.load(files / "NATIVE_TRACE.npz", allow_pickle=False) as trace, np.load(
        files / "INITIAL_STATE.npz", allow_pickle=False
    ) as start:
        saved = {name: trace[name] for name in ("qpos", "qvel", "ctrl")}
        vehicle = fixture.SavedVehicle(saved, start["state"], scans, commands, setup)
        truth = exact.actor_at(setup["actor"], trace["time"])
        assert float(np.max(abs(truth - trace["mocap_pos"][:, 0, :2]))) <= 1e-7
    vehicle.adapter = exact.exact_adapter(dense.ref, setup)
    dense.entry.OUT = REGISTERED
    dense.entry.REFERENCE = REFERENCE / SITE / CASE / "REFERENCE/drive"
    gate = dense.Gate(setup)
    retained = {}
    original_write = dense.online.branch.write
    original_certificate = dense.online.branch.certificate

    class ReachedOnMeasuredInputs(Exception):
        pass

    def capture(gate, origin, clock):
        value = dense.certificate(gate, origin, clock)
        if value[0]["admitted"]:
            retained["prediction"] = value
        return value

    def write(path, payload):
        original_write(path, payload)
        if path.name == "LONG_CERTIFICATE.json":
            raise ReachedOnMeasuredInputs

    output.mkdir()
    dense.online.branch.certificate = capture
    dense.online.branch.write = write
    try:
        try:
            dense.execute(vehicle, gate, output, task, "DENSE")
        except ReachedOnMeasuredInputs:
            pass
        else:
            raise RuntimeError("The original B certificate was not recovered from the measured prefix")
    finally:
        dense.online.branch.certificate = original_certificate
        dense.online.branch.write = original_write
    for name in ("BOOTSTRAP.jsonl", "CAUSAL_DECISIONS.jsonl", "LONG_ATTEMPTS.jsonl", "LONG_CERTIFICATE.json"):
        assert (DENSE / name).read_bytes() == (output / name).read_bytes(), name
    long = dense.ref.read(output / "LONG_CERTIFICATE.json")
    assert long["native_tick"] == vehicle.count and vehicle.maximum_ctrl_error == 0.
    for key, value in retained["prediction"][0].items():
        assert long[key] == value
    return vehicle, scans[vehicle.count//5], setup, gate, retained["prediction"], long


def main():
    assert sys.argv[1:] == ["native", "preflight"]
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    locks = load(ROOT / "experiments/v2323_global_static_pair/dispatch.py").locks
    dense = load(ROOT / "experiments/v2390_dense_causal_prospective/run.py")
    fixture = load(ROOT / "experiments/v2352_online_entry_trace_validation/screen.py")
    exact = load(ROOT / "experiments/v2385_shifted_certificates_attribution/screen.py")
    views = load(ROOT / "experiments/v2469_dynamic_native_proposal_binding/run.py")
    driver = load(ROOT / "experiments/v2330_static_terminal_alignment/paired_drive.py")
    with locks():
        manifest = dense.ref.read(OUT / "SOURCE_READBACK.json")["files"]
        assert all(dense.online.branch.sha(ROOT / name) == sha for name, sha in manifest.items())
        task = dense.ref.read(REGISTERED / "CANDIDATE_TASKS.json")["tasks"][CASE]
        vehicle, packet, setup, gate, archive, previous = replay_prefix(dense, fixture, exact, task, OUT / "RECONSTRUCTION")
        _, _, lo, hi = archive
        origin = dense.base.current_origin(vehicle)
        screen = dense.online.branch.screen
        truth = exact.actor_at(setup["actor"], packet["time"] + .01*np.arange(len(lo)))
        excess = np.min(np.max(np.maximum(lo-truth[:,None,:],truth[:,None,:]-hi),axis=2),axis=1)
        assert float(excess.max()) <= 1e-7
        stop = views.score(screen, gate, origin, task, 0, [0., 0.], lo, hi)
        observed = views.score(screen, gate, origin, task, previous["pulse_native"],
                               [dense.online.rules.SPEED, 0.], lo, hi)
        for key in ("actor_m", "static_m", "rollout_state_sha256", "rollout_ctrl_sha256"):
            assert observed[key] == previous[key]
        results = {}
        for method in ARMS:
            folder = OUT / "solvers" / method
            inputs = folder / "inputs"
            inputs.mkdir(parents=True)
            (inputs / "SETUP.json").write_text(json.dumps(gate.setup))
            view = views.ControllerView(vehicle, packet, inputs)
            proposal = views.native_query(driver, views, manifest, method.upper(), task, view, folder)
            if proposal["status"] == "in_domain":
                proposal["five_step_common_gate"] = views.score(screen, gate, origin, task,
                                                                5, proposal["command"], lo, hi)
            results[method] = proposal
    (OUT / "drive").mkdir()
    dense.online.branch.write(OUT / "drive/RESULT.json", {
        "passed": True, "new_physical_steps": 0, "new_formal_tasks": 0, "causal_root_native": vehicle.count,
        "full_stop": stop, "archived_long": previous, "native_queries": results,
    })


if __name__ == "__main__":
    main()
