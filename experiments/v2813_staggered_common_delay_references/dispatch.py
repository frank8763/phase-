"""Bind paired moving references to the first common admissible delay after the base stop."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import subprocess
import time


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
PRIOR = RUNS / "v2809_staggered_dynamic_zero"
STOPPED = RUNS / "v2810_staggered_stationary_references"
STOPPED_WAVE = "phase-v2810-staggered-stationary-references"
WAVE = "phase-v2813-staggered-common-delay-references"
RECOVERY = RUNS / "v2812_staggered_moving_audit_recovery"
RECOVERY_WAVE = "phase-v2812-staggered-moving-audit-recovery"
PREDECESSORS = (STOPPED_WAVE, RECOVERY_WAVE)
DEPARTURE = 6800
AUDITS = ("REPLAY.json", "INDEPENDENT_AUDIT.json", "TRAJECTORY_AUDIT.json")
LAYOUTS = (("north_staggered_opening_negative_offset", 11500, (1., 0.)),)
PAIRS = {layout: tuple(f"{layout}_{sign}_axis_limit" for sign in ("positive", "negative")) for layout, _, _ in LAYOUTS}
KEYS = tuple(key for pair in PAIRS.values() for key in pair)
PLANS = RUNS / "v2806_staggered_native_qualification"
ROUTES = {key: (PLANS / layout / "PREDICTION/drive/SIGNED_REQUESTS.json", cap, axis)
          for layout, cap, axis in LAYOUTS for key in PAIRS[layout]}
TRACE = {key: STOPPED / key / "REFERENCE/drive" for key in KEYS}
REQUESTS = ROUTES[KEYS[0]][0]


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    wait_cap = time.monotonic() + 4400
    while any(subprocess.run(["systemctl", "--user", "is-active", "--quiet", unit]).returncode == 0
              for unit in PREDECESSORS):
        assert time.monotonic() < wait_cap
        time.sleep(8)
    deadline = time.monotonic() + 9000
    verify_closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    verify_closed(STOPPED)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    verify = load(EXP / "v2783_south_rpp_terminal_bank/dispatch.py").verify_members
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    record = base.record
    record.transport.api = base.transport_api
    load(EXP / "v2727_new_layout_native_qualification/transport_recovery.py").retry_asset_upload(record)
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()

    def read_verified(path, receipt, index):
        proof = binder.bound_git(base, path, receipt)
        name = str(path.relative_to(ROOT))
        assert index[name] == proof["git_readback"]["files"][name]
        return base.read(path)

    summary = STOPPED / "SUMMARY/drive/RESULT.json"
    source_proof = STOPPED / "SOURCE_READBACK.json"
    summary_receipt = helper.receipt(STOPPED_WAVE + "-summary")
    summary_index = indexer.indexed_members(base, summary_receipt, token)
    ledger = read_verified(summary, summary_receipt, summary_index)["conditions"]
    assert set(ledger) == set(KEYS)
    inherited = dict(read_verified(source_proof, summary_receipt, summary_index)["files"])
    sources = [summary, source_proof, summary_receipt, STOPPED / "QUEUE_EXIT", STOPPED / "OWNED_CHILD",
               *(HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py", "audit.py")),
               *(EXP / name for name in ("v2733_east_dynamic_moving_reference/run.py",
                   "v2710_north_dynamic_moving_reference/audit.py", "v2547_vertical_dynamic_native_zero/horizontal_axis.py",
                   "v2531_heldout_dynamic_steering_gate/steering_certificate.py", "v2706_north_dynamic_native_zero/scene.py",
                   "v2390_dense_causal_prospective/run.py", "v2326_global_static_bound_allocator/run_fixed.py",
                   "v2330_static_terminal_alignment/paired_drive.py"))]
    verify_closed(RECOVERY)
    recovery = RECOVERY / "SUMMARY/drive/RESULT.json"
    recovery_receipt = helper.receipt(RECOVERY_WAVE + "-summary")
    verify(base, indexer, token, recovery_receipt, [recovery])
    recovered = base.read(recovery)["conditions"]
    assert recovered[KEYS[0]]["classification"] == "safety_refusal"
    assert recovered[KEYS[1]]["classification"] in ("strict_arrival", "safety_refusal", "other_nonarrival")
    geometry = RUNS / "v2808_staggered_actor_geometry/drive/RESULT.json"
    geometry_receipt = helper.receipt("phase-v2808-staggered-actor-geometry-readout")
    verify(base, indexer, token, geometry_receipt, [geometry])
    registered = base.read(geometry)["cases"][LAYOUTS[0][0]]
    grids = registered["all_delays"]
    assert registered["status"] == "geometry_admitted" and len(grids) == 2
    for grid in grids.values():
        assert [row["delay_s"] for row in grid] == list(range(97))
    first_common = next(seconds for seconds in range(22, 97)
                        if min(grid[seconds]["lower_m"] for grid in grids.values()) >= .24353421020226934)
    assert DEPARTURE == 100 * first_common
    sources.extend((recovery_receipt, recovery, geometry_receipt, geometry))
    eligible = []
    for layout, cap, axis in LAYOUTS:
        keys = PAIRS[layout]
        if not all(ledger[key]["qualification"] == "admitted" for key in keys):
            continue
        requests = ROUTES[keys[0]][0]
        receipt = helper.receipt("phase-v2806-staggered-native-qualification-prediction")
        index = indexer.indexed_members(base, receipt, token)
        plan = requests.with_name("RESULT.json")
        assert read_verified(plan, receipt, index)["selected"]["moving_native"] == cap
        tape = read_verified(requests, receipt, index)
        assert len(tape) == cap + 2200 and all(row == [0., 0.] for row in tape[-2200:])
        for start in range(0, cap, 5):
            speed, yaw = tape[start]
            assert 0. < speed <= .1 and abs(yaw) <= speed / 1.32 + 1e-12
            assert tape[start:start + 5] == [tape[start]] * 5
        sources.extend((receipt, plan, requests))
        for key in keys:
            label = key.replace("_", "-")
            receipt = helper.receipt(f"{STOPPED_WAVE}-{label}-full-stop")
            index = indexer.indexed_members(base, receipt, token)
            assert ledger[key]["release_id"] == base.read(receipt)["release_id"]
            drive = TRACE[key]
            for path in (drive / "RESULT.json", *(drive / name for name in AUDITS)):
                assert read_verified(path, receipt, index)["passed"]
                sources.append(path)
            assert tuple(base.read(PRIOR / key / "TASK.json")["actor"]["axis_xy"]) == axis
            sources.append(receipt)
            for name in ("SETUP.json", "INITIAL_STATE.npz", "SENSORS.json.gz", "NATIVE_TRACE.npz", "CONTACTS.json.gz", "scene_model.mjb"):
                relative = str((drive / "vehicle" / name).relative_to(ROOT))
                assert inherited.setdefault(relative, index[relative]) == index[relative]
        eligible.extend(keys)
    for name, digest in inherited.items():
        assert binder.digest(record, ROOT / name) == digest, name

    once, frozen, owner = (OUT / name for name in ("QUEUE.once", "SOURCE_READBACK.json", "OWNED_CHILD"))
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    owner.touch(exist_ok=False)
    sources.append(once)
    freeze(base, record, sources, "Freeze both staggered reference phases at the first matched delay after the full initial stop",
           frozen, inherited)
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    states = {key: {"classification": "unexecuted", "stationary_qualification": ledger[key]["qualification"]} for key in KEYS}
    publications = []
    for key in eligible:
        if time.monotonic() + 3800 > deadline:
            break
        label, scope = key.replace("_", "-"), OUT / key
        with base.locks():
            assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
            gate.rename(held)
        try:
            console = helper.invoke(base, label, "capture", 3600)
        finally:
            with base.locks():
                assert not gate.exists()
                held.rename(gate)
        drive = scope / "drive"
        extras = [drive / name for name in ("REFERENCE_CERTIFICATES.jsonl", "RECONSTRUCTED_CERTIFICATES.jsonl", "SOURCE_MANIFEST.json")
                  if (drive / name).is_file()]
        receipt = helper.publish(base, f"{label}-physical", scope, [*sources, frozen, console, owner, *extras])
        publications.append(receipt)
        states[key]["release_id"] = base.read(receipt)["release_id"]
        result = drive / "RESULT.json"
        if not result.is_file():
            failure = drive / "FAILURE.json"
            verify(base, indexer, token, receipt, [failure])
            states[key].update(classification="technical_censor", failure=base.read(failure))
            break
        for path in (result, *(drive / name for name in AUDITS)):
            verify(base, indexer, token, receipt, [path])
            assert base.read(path)["passed"]
        states[key].update(base.read(result))
        if states[key]["classification"] == "technical_censor":
            break

    result = OUT / "SUMMARY/drive/RESULT.json"
    result.parent.mkdir(parents=True)
    record.save(result, record.transport.encoded({"conditions": states, "departure_native": DEPARTURE,
                                                     "new_method_outcomes": 0, "new_formal_outcomes": 0}))
    receipt = helper.publish(base, "summary", result.parent.parent, [*sources, frozen, owner, *publications])
    verify(base, indexer, token, receipt, [result])


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
