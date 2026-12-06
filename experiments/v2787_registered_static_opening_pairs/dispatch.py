"""Run the registered static pairs and preserve every assignment."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import time


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
SCOPE = RUNS / HERE.name
ORIGINAL = EXP / "v2678_prospective_static_four_methods"
QUALIFICATION = RUNS / "v2727_new_layout_native_qualification"
REFERENCE = RUNS / "v2729_new_layout_audit_continuation"
REGISTRATION = EXP / "v2726_phase_new_layout_geometry/REGISTRATION.json"
WAVE = "phase-v2787-registered-static-opening-pairs"
LAYOUTS = ("south_opening_positive_offset", "west_opening_negative_offset",
           "north_opening_positive_offset", "east_opening_negative_offset")
METHODS = ("RP-CCR", "RPP", "DWA", "MPPI")
AUDITS = ("REPLAY", "INDEPENDENT_AUDIT", "CAUSAL_AUDIT", "TRAJECTORY_AUDIT")
SLOTS = {f"{layout.split('_', 1)[0]}-{method.lower()}": (layout, method)
         for layout in LAYOUTS for method in METHODS}


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def slot(label):
    return SLOTS[label]


def bind_case(layout):
    assert layout in LAYOUTS
    global KEY, OUT, GRID
    KEY, OUT = layout, SCOPE / layout
    GRID = OUT / "grid"
    if str(ORIGINAL) not in sys.path:
        sys.path.insert(1, str(ORIGINAL))


def grids(owner):
    unit = WAVE + "-grids"
    python = "/home/linghu/miniconda3/envs/mk_mujoco/bin/python"
    ctl = ["systemctl", "--user"]
    launch = EXP / "phase_cpu_partition/launch.sh"
    subprocess.run([str(launch), "4", unit, "600s", python, "-B", str(HERE / "grid.py")], check=True)
    pid = subprocess.check_output([*ctl, "show", unit, "-p", "MainPID", "--value"], text=True).strip()
    stat = Path(f"/proc/{pid}/stat")
    if pid.isdecimal() and stat.is_file():
        ticks = stat.read_text().rsplit(")", 1)[1].split()[19]
        boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        with owner.open("a") as stream:
            stream.write(f"{unit} {pid} {ticks} {boot}\n")
    while subprocess.run([*ctl, "is-active", "--quiet", unit]).returncode == 0:
        time.sleep(2)
    console = SCOPE / "grid.console"
    with console.open("x") as stream:
        subprocess.run(["journalctl", "--user", "-u", unit, "--no-pager", "-o", "cat"], stdout=stream, check=True)
    return [console, *(SCOPE / case / "grid/drive/PUBLIC_STATIC_GRID.json" for case in LAYOUTS)]


def bind_inputs(base, helper, indexer, token):
    verify = load(EXP / "v2783_south_rpp_terminal_bank/dispatch.py", "static_input_readback").verify_members
    dependencies = [
        (RUNS / ORIGINAL.name, "phase-v2678-prospective-static-four-methods-summary"),
        (QUALIFICATION, "phase-v2727-new-layout-native-qualification-summary"),
        (REFERENCE, "phase-v2729-new-layout-audit-continuation-summary"),
    ]
    record = base.record
    inherited, sources = {}, []

    def bind(tag, paths, readback_only=()):
        receipt = helper.receipt(tag)
        for name, digest in verify(base, indexer, token, receipt, paths, release_only=readback_only).items():
            assert inherited.setdefault(name, digest) == digest, name
        sources.append(receipt)

    for scope, tag in dependencies:
        manifest = scope / "SOURCE_READBACK.json"
        bind(tag, [manifest, scope / "SUMMARY/drive/RESULT.json"])
        for name, digest in base.read(manifest)["files"].items():
            assert inherited.setdefault(name, digest) == digest, name

    bind("phase-v2726-phase-new-layout-geometry-readout", [REGISTRATION])
    registration = base.read(REGISTRATION)
    assert tuple(case["id"] for case in registration["cases"]) == LAYOUTS
    assert tuple(registration["methods"]) == METHODS
    references = base.read(REFERENCE / "SUMMARY/drive/RESULT.json")["layouts"]
    assert set(references) == set(LAYOUTS)
    for case in LAYOUTS:
        original = references[case]
        assert original["classification"] == "strict_arrival" and original["replay_error"] == 0.
        assert original["minimum_clearance_m"] >= .15 and original["stop_native"] == 2200 and original["bad_contacts"] == 0
        qualified = QUALIFICATION / case
        native = qualified / "REFERENCE/drive"
        tag = case.replace("_", "-")
        tape = [native / "vehicle" / name for name in ("SETUP.json", "INITIAL_STATE.npz", "SENSORS.json.gz", "scene_model.mjb")]
        bind(f"phase-v2727-new-layout-native-qualification-{tag}-native-zero",
             [qualified / "TASK.json", qualified / "PUBLIC_MAP.json", native / "RESULT.json", *tape], tape)
        task = base.read(qualified / "TASK.json")
        assert base.read(native / "RESULT.json")["passed"] and not task["dynamic"]
        assert task["signed_path"] and all(row[3] == 1 for row in task["signed_path"])
        assert base.read(tape[0])["known"] == base.read(qualified / "PUBLIC_MAP.json")
        if original["original_classification"] == "technical_censor":
            recovered = REFERENCE / case / "drive"
            bind(f"phase-v2729-new-layout-audit-continuation-{tag}-saved-audit",
                 [recovered / "RESULT.json", recovered / "TRAJECTORY_AUDIT.json"])
        else:
            drive = REFERENCE / case / "drive"
            bind(f"phase-v2729-new-layout-audit-continuation-{tag}-physical",
                 [drive / n for n in ("RESULT.json", "REPLAY.json", "INDEPENDENT_AUDIT.json", "TRAJECTORY_AUDIT.json")])
        assert base.read(REFERENCE / case / "drive/TRAJECTORY_AUDIT.json")["passed"]
    for name, digest in inherited.items():
        assert record.transport.sha((ROOT / name).read_bytes()) == digest, name
    return inherited, sources, verify


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    deadline = time.monotonic() + 46770
    closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for scope in (RUNS / ORIGINAL.name, QUALIFICATION, REFERENCE, RUNS / "v2785_west_mppi_sealed_causal_audit"):
        closed(scope)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    record = base.record
    record.transport.api = base.transport_api
    load(EXP / "v2727_new_layout_native_qualification/transport_recovery.py").retry_asset_upload(record)
    helper.OUT, helper.HERE, helper.WAVE = SCOPE, HERE, WAVE
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    inherited, sources, verify = bind_inputs(base, helper, indexer, token)
    once, plan, owner, frozen = (SCOPE / n for n in ("QUEUE.once", "ASSIGNMENTS.json", "OWNED_CHILD", "SOURCE_READBACK.json"))
    with once.open("x") as marker:
        marker.write(datetime.now(timezone.utc).isoformat() + "\n")
    owner.touch(exist_ok=False)
    record.save(plan, record.transport.encoded({"layouts": LAYOUTS, "methods": METHODS,
                                                "assignments": list(SLOTS.items()), "static_development_slots": 16}))
    sources += [once, plan, *(HERE / n for n in ("PROTOCOL.md", "dispatch.py", "run.py", "audit.py", "grid.py")), *grids(owner)]
    freeze(base, record, sources, "Freeze the registered offset-opening static four-method pairs", frozen, inherited)
    for case in LAYOUTS:
        record.save(SCOPE / case / "SOURCE_READBACK.json", frozen.read_bytes())

    gate, held = ROOT / "REVIEW_PENDING", SCOPE / "PRIOR_REVIEW_GATE"
    states = {case: {method: {"classification": "unexecuted"} for method in METHODS} for case in LAYOUTS}
    publications = []
    for label, (layout, method) in SLOTS.items():
        if time.monotonic() + 2800 > deadline:
            break
        with base.locks():
            assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
            gate.rename(held)
        try:
            console = helper.invoke(base, label, "capture", 2400)
        finally:
            with base.locks():
                assert not gate.exists()
                held.rename(gate)
        scope = SCOPE / layout / method.lower()
        drive = scope / "drive"
        logs = [p for p in (drive / n for n in ("SIGNED_BLOCKS.jsonl", "RECONSTRUCTED_SIGNED_BLOCKS.jsonl", "CAUSAL_AUDIT.json",
                                               "NATIVE_REPLIES.jsonl", "SOURCE_MANIFEST.json")) if p.is_file()]
        receipt = helper.publish(base, label, scope, [once, plan, frozen, owner, console, *logs])
        publications.append(receipt)
        result = drive / "RESULT.json"
        if not result.is_file():
            failure = drive / "FAILURE.json"
            verify(base, indexer, token, receipt, [failure])
            states[layout][method] = {"classification": "technical_censor", "failure": base.read(failure),
                                      "release_id": base.read(receipt)["release_id"]}
            break
        audits = [drive / (name + ".json") for name in AUDITS]
        verify(base, indexer, token, receipt, [result, *audits])
        assert all(base.read(path)["passed"] for path in audits)
        outcome = base.read(result)
        assert outcome["layout"] == layout and outcome["method"] == method and outcome["stop_native"] == 2200
        states[layout][method] = {**outcome, "release_id": base.read(receipt)["release_id"]}
        if outcome["classification"] == "technical_censor":
            break
    summary = SCOPE / "SUMMARY/drive/RESULT.json"
    summary.parent.mkdir(parents=True)
    record.save(summary, record.transport.encoded({"layouts": states, "static_development_slots": 16,
                                                   "new_formal_assignments": 0}))
    receipt = helper.publish(base, "summary", summary.parent.parent, [*sources, frozen, owner, *publications])
    verify(base, indexer, token, receipt, [summary])


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (SCOPE / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (SCOPE / "QUEUE_EXIT").write_text("0\n")
