"""Run four matched static arms on the new staggered north map."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import importlib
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
QUALIFICATION = RUNS / "v2806_staggered_native_qualification"
REFERENCE = RUNS / "v2807_staggered_static_reference"
REGISTRATION = EXP / "v2805_staggered_opening_geometry/REGISTRATION.json"
DURATIONS = (1600, 800, 400, 160, 80, 5)
WAIT_WAVE = "phase-v2813-staggered-common-delay-references"
WAVE = "phase-v2814-staggered-static-four-methods"
LAYOUTS = ("north_staggered_opening_negative_offset",)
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
    static = importlib.import_module("static_policy")
    static.DURATIONS = DURATIONS

    def capture():
        frozen = EXP / "v2671_vertical_equal_long_four_methods"
        selector = static.scoped(frozen, "block_policy.py", "staggered_static_shorter_selection")
        selector.DURATIONS = DURATIONS
        return selector.capture_policy()

    static.capture_policy = capture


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
    assert "Verified " in console.read_text(), console
    return [console, *(SCOPE / case / "grid/drive/PUBLIC_STATIC_GRID.json" for case in LAYOUTS)]


def bind_inputs(base, helper, indexer, token):
    verify = load(EXP / "v2783_south_rpp_terminal_bank/dispatch.py").verify_members
    record = base.record
    inherited, sources = {}, []

    def bind(tag, paths, raw=()):
        receipt = helper.receipt(tag)
        for name, digest in verify(base, indexer, token, receipt, paths, release_only=raw).items():
            assert inherited.setdefault(name, digest) == digest, name
        sources.extend((receipt, *(path for path in paths if path not in raw)))

    for scope, tag in ((RUNS / ORIGINAL.name, "phase-v2678-prospective-static-four-methods-summary"),
                       (QUALIFICATION, "phase-v2806-staggered-native-qualification-summary"),
                       (REFERENCE, "phase-v2807-staggered-static-reference-summary")):
        manifest = scope / "SOURCE_READBACK.json"
        bind(tag, [manifest, scope / "SUMMARY/drive/RESULT.json"])
        for name, digest in base.read(manifest)["files"].items():
            assert inherited.setdefault(name, digest) == digest, name
    method_bank = RUNS / "v2790_static_shorter_entry_recovery/SUMMARY/drive/RESULT.json"
    bind("phase-v2790-static-shorter-entry-recovery-summary", [method_bank])
    assert tuple(base.read(method_bank)["motion_durations"]) == DURATIONS
    bind("phase-v2805-staggered-opening-geometry-readout", [REGISTRATION])
    assert tuple(base.read(REGISTRATION)["methods"]) == METHODS

    case, = LAYOUTS
    row = base.read(REFERENCE / "SUMMARY/drive/RESULT.json")["layouts"][case]
    assert row["classification"] == "strict_arrival" and row["replay_error"] == row["bad_contacts"] == 0
    assert row["minimum_clearance_m"] >= .15 and row["stop_native"] == 2200
    motion = REFERENCE / case / "drive"
    audits = [motion / (name + ".json") for name in ("RESULT", *AUDITS)]
    bind("phase-v2807-staggered-static-reference-physical", audits)
    assert all(base.read(path)["passed"] for path in audits)
    qualified = QUALIFICATION / case
    native = qualified / "REFERENCE/drive"
    tape = [native / "vehicle" / name for name in ("SETUP.json", "INITIAL_STATE.npz", "SENSORS.json.gz", "scene_model.mjb")]
    bind("phase-v2806-staggered-native-qualification-native-zero",
         [qualified / "TASK.json", qualified / "PUBLIC_MAP.json", native / "RESULT.json", *tape], tape)
    task = base.read(qualified / "TASK.json")
    assert base.read(native / "RESULT.json")["passed"] and not task["dynamic"]
    assert task["signed_path"] and all(row[3] == 1 for row in task["signed_path"])
    assert base.read(tape[0])["known"] == base.read(qualified / "PUBLIC_MAP.json")
    for name, digest in inherited.items():
        assert record.transport.sha((ROOT / name).read_bytes()) == digest, name
    return inherited, sources, verify


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    wait_end = time.monotonic() + 13600
    while subprocess.run(["systemctl", "--user", "is-active", "--quiet", WAIT_WAVE]).returncode == 0:
        if time.monotonic() >= wait_end:
            raise TimeoutError("The dynamic reference wave has not released CPU2")
        time.sleep(8)
    deadline = time.monotonic() + 12200
    closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for scope in (RUNS / ORIGINAL.name, QUALIFICATION, REFERENCE):
        closed(scope)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    record = base.record
    record.transport.api = base.transport_api
    load(EXP / "v2727_new_layout_native_qualification/transport_recovery.py").retry_asset_upload(record)
    helper.OUT, helper.HERE, helper.WAVE = SCOPE, HERE, WAVE
    once, plan, owner, frozen = (SCOPE / n for n in ("QUEUE.once", "ASSIGNMENTS.json", "OWNED_CHILD", "SOURCE_READBACK.json"))
    assert not once.exists(), once
    recovery = SCOPE / "PRECLAIM_FAILURE_01"
    if sys.argv[1:] == ["--resume-preclaim"]:
        prior = base.read(recovery / "RESULT.json")
        assert (recovery / "QUEUE_EXIT").read_text().strip() == "1"
        assert prior["once_claimed"] is False and prior["physical_steps"] == prior["methods_started"] == 0
        assert owner.is_file() and not plan.exists() and not frozen.exists()
        remaining = (datetime.fromisoformat(prior["post_dependency_deadline"]) - datetime.now(timezone.utc)).total_seconds()
        deadline = time.monotonic() + remaining
        grid_sources = [SCOPE / name for name in prior["grid_sha256"]]
        for path in grid_sources:
            assert record.transport.sha(path.read_bytes()) == prior["grid_sha256"][str(path.relative_to(SCOPE))]
        token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
        for attempt in range(1, 6):
            if time.monotonic() + 2800 > deadline:
                raise TimeoutError("The original V2814 window cannot fit another arm")
            try:
                inherited, sources, verify = bind_inputs(base, helper, indexer, token)
                break
            except (RuntimeError, subprocess.TimeoutExpired) as error:
                if isinstance(error, RuntimeError) and not any(message in str(error) for message in (
                    "TLS handshake timeout", "Connection timed out", "connection timed out",
                    "connection reset", "Failed to connect", "HTTP 502", "HTTP 503", "HTTP 504",
                )):
                    raise
                if attempt == 5:
                    raise
                print(f"Preclaim remote input retry {attempt}/5", flush=True)
                time.sleep(30)
        sources.extend(sorted(recovery.iterdir()))
        second_failure = SCOPE / "PRECLAIM_FAILURE_02"
        if second_failure.is_dir():
            sources.extend(sorted(second_failure.iterdir()))
    else:
        assert not sys.argv[1:]
        owner.touch(exist_ok=False)
        with ThreadPoolExecutor(max_workers=1) as pool:
            grid = pool.submit(grids, owner)
            token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
            inherited, sources, verify = bind_inputs(base, helper, indexer, token)
            grid_sources = grid.result()
    for path in grid_sources:
        assert path.is_file(), path
    assert time.monotonic() + 2800 <= deadline
    with once.open("x") as marker:
        marker.write(datetime.now(timezone.utc).isoformat() + "\n")
    record.save(plan, record.transport.encoded({"layouts": LAYOUTS, "methods": METHODS,
                                                "assignments": list(SLOTS.items()), "static_development_slots": 4, "motion_durations": DURATIONS}))
    sources += [once, plan, *(HERE / n for n in ("PROTOCOL.md", "dispatch.py", "run.py", "audit.py", "grid.py")), *grid_sources]
    freeze(base, record, sources, "Freeze the four static methods with the common 1,600-step bank on the new staggered north map", frozen, inherited)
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
    record.save(summary, record.transport.encoded({"layouts": states, "static_development_slots": 4, "motion_durations": DURATIONS,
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
