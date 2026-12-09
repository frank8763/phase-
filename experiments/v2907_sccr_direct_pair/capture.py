"""Capture one already claimed V2907 arm under Phase's two execution locks."""

from contextlib import ExitStack
from datetime import datetime, timezone
import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys
from time import monotonic_ns


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from experiments.v2854_confirmation_input_adapter import inputs
from experiments.v2907_sccr_direct_pair.actor_binding import hash_file
from experiments.v2907_sccr_direct_pair.metrics import METHODS
from experiments.v2907_sccr_direct_pair.registered_inputs import QUALIFICATION_TASKS, RegisteredInputs


HERE = Path(__file__).resolve().parent
RUNS = ROOT / "runs"
PAIR = RUNS / HERE.name
HELDOUT = RUNS / "v2905_confirmation_heldout"
LOCKS = (RUNS / "v1643_formal_parent_metadata/OWNER.lock", RUNS / "v648_static_unknown/execution.lock")
MESA = RUNS / "v1063_entry_preparation_20261111/mesa_runtime/usr/lib/x86_64-linux-gnu"
RENDERER_RECEIPT = PAIR / "CPU_RENDERER_READINESS_CHECK.json"
ARM_SECONDS = 2400
ACTIVE_CACHE_BYTES = 2 * 1024**3


def save(path, row):
    with path.open("xb") as stream:
        stream.write(inputs.encode(row))


def admit(scope, source):
    if scope.parent != RUNS or not scope.name.startswith(HERE.name + "_arm_"):
        raise ValueError("V2907 arm scope differs from its registered archive namespace")
    settings = inputs.read(scope / "ARM.json")
    claim = inputs.read(scope / "QUEUE.once")
    if (settings["assignment_id"] != claim["assignment_id"] or settings["split"] != claim["split"]
            or settings["ordinal"] != claim["ordinal"] or (scope / "QUEUE_EXIT").exists()
            or not (scope / "PRIOR_REVIEW_GATE").is_file() or claim["cpu2_cap_seconds"] != ARM_SECONDS
            or datetime.now(timezone.utc) >= datetime.fromisoformat(claim["layout_cutoff_utc"])):
        raise ValueError("V2907 arm claim, review gate or original deadline differs")
    if (inputs.read(HELDOUT / "STATUS.json")["status"] != "FINAL_RESULT_READY"
            or hash_file(HELDOUT / "FINAL/RESULT.json") != settings["heldout_result_sha256"]):
        raise ValueError("V2907 requires the completed and verified held-out handoff")
    registration = RegisteredInputs()
    qualification = [(task, method) for task in QUALIFICATION_TASKS for method in METHODS]
    order = [*qualification, *registration.formal_order]
    ordinal = claim["ordinal"]
    if type(ordinal) is not int or not 1 <= ordinal <= len(order) or not scope.name.endswith(f"_arm_{ordinal:04d}"):
        raise ValueError("V2907 ordinal outside the registered scope")
    task_id, method = order[ordinal - 1]
    expected_split = "qualification" if ordinal <= len(qualification) else "sccr_pair"
    if claim["split"] != expected_split or claim["assignment_id"] != f"{task_id}__{method}":
        raise ValueError("V2907 arm differs from its locked order or qualification gate")
    if expected_split == "sccr_pair":
        accepted = PAIR / "QUALIFICATION_PASS.json"
        result = inputs.read(accepted)
        if (not result["passed"] or hash_file(accepted) != settings["qualification_sha256"]
                or result["qualification_capture_sha256"] != hash_file(PAIR / "QUALIFICATION_CAPTURE_CLOSED.json")
                or result["mechanism_audit_sha256"] != hash_file(PAIR / "QUALIFICATION_MECHANISM_AUDIT.json")):
            raise ValueError("V2907 formal arm lacks its verified qualification evidence")
    fields = source["files"]
    for name, digest in fields.items():
        if hash_file(ROOT / name) != digest:
            raise ValueError(f"V2907 source bytes changed: {name}")
    if fields[str((scope / "ARM.json").relative_to(ROOT))] != hash_file(scope / "ARM.json"):
        raise ValueError("V2907 settings differ from the source receipt")
    return settings, registration.bind(task_id, method)


def observed_native(vehicle, terminal, audit=None):
    import numpy as np

    from experiments.v2907_sccr_direct_pair.native_readout import read_native

    trace = {name: np.asarray([row[name] for row in vehicle.rows]) for name in ("time", "qvel", "clearance")}
    if not vehicle.rows:
        trace["qvel"] = np.empty((0, 2))
    extra = vehicle.count if vehicle.count == len(vehicle.commands) + 1 else None
    measured_failure = None
    if extra is not None and (vehicle.out / "FAILED_NATIVE_STATE.npz").exists():
        earlier_minimum = min(trace["clearance"], default=float("inf"))
        if vehicle.min_clear < earlier_minimum:
            measured_failure = vehicle.min_clear
    return read_native(trace, vehicle.commands, vehicle.contacts, terminal, causal_audit=audit,
                       failed_native_tick=extra, failed_clearance_m=measured_failure)


def capture(scope, drive, source, settings, registered):
    # The qualified camera component renders through the CPU OSMesa backend.
    camera = inputs.read(RENDERER_RECEIPT)
    library = MESA / "libOSMesa.so.8.0.0"
    if (camera["status"] != "PHASE_CPU_RENDERER_IMPORT_VERIFIED_OFFLINE"
            or hash_file(library) != camera["osmesa_sha256"]
            or any((MESA / name).resolve(strict=True) != library for name in ("libOSMesa.so", "libOSMesa.so.8"))):
        raise ValueError("The common CPU-renderer library differs from its source receipt")
    os.environ.update(MUJOCO_GL="osmesa", PYOPENGL_PLATFORM="osmesa", LIBGL_ALWAYS_SOFTWARE="1",
                      GALLIUM_DRIVER="llvmpipe", LP_NUM_THREADS="1", MESA_GLTHREAD="false",
                      MESA_SHADER_CACHE_DISABLE="true")
    import mujoco as mj
    from mujoco.rendering.classic.gl_context import GLContext

    mapped = Path("/proc/self/maps").read_text().splitlines()
    if (GLContext.__module__ != camera["gl_context"] or mj.__version__ != camera["mujoco_version"]
            or not any(line.endswith(str(library)) for line in mapped)):
        raise ValueError("The common camera backend differs from its qualified import")

    from experiments.v2860_confirmation_g2_first_probe import plant as static_plant
    from experiments.v2870_confirmation_g2_dynamic_inputs import plant as dynamic_plant
    from experiments.v2893_confirmation_g3_solver_output_binding.backend import entry
    from experiments.v2855_confirmation_offline_runtime_adapters.budget import DecisionBudget, STOP_TICKS
    from experiments.v2907_sccr_direct_pair.actor_peer import ActorPeer, RemoteActor
    from experiments.v2907_sccr_direct_pair.controller_binding import CONTROLLER, bind_controller
    from experiments.v2907_sccr_direct_pair.decision_timing import DecisionTiming
    from experiments.v2907_sccr_direct_pair.observation import ORIGINAL
    from experiments.v2907_sccr_direct_pair.paired_backend import PairedBackend
    from experiments.v2907_sccr_direct_pair.policy_input import SCCRPolicyInput
    from experiments.v2907_sccr_direct_pair.sccr_memory import SCCRCommandMemory
    from experiments.v2907_sccr_direct_pair.sensor_archive import SensorArchive
    from experiments.v2907_sccr_direct_pair.sensor_source import CAMERA, CAMERA_SHAPE, DEPTH, SharedSensorSource
    from experiments.v2907_sccr_direct_pair.timed_drive import DECISIONS, execute

    layout, task, body_path, path_sha256 = registered
    binding = inputs.evaluator_inputs(layout, task, path_sha256)
    known, sensor, actor = layout["known"], binding["sensor"], binding["actor"]
    method, assignment = task["method"], settings["assignment_id"]
    files = source["files"]
    runner, driver, fixed, _ = entry.contracts()
    save(drive / "PUBLIC_TASK.json", {key: task[key] for key in
         ("layout_id", "task_id", "goal_xy", "goal_yaw", "path", "method")})
    save(drive / "PUBLIC_MAP.json", known)
    save(drive / "SOURCE_MANIFEST.json", {"remote_source_barrier": True, "commit": source["git"]["commit"],
                                        "public_reference_sha256": path_sha256})
    plant = static_plant.create(driver, drive, task, known, sensor) if actor is None else (
        dynamic_plant.create(driver, drive, task, known, sensor, actor)
    )
    timing = DecisionTiming()
    try:
        setup = inputs.read(plant.out / "SETUP.json")
        public = runner.worker.public_setup(setup)
        actor_ids = None
        if actor is not None:
            actor_ids = {"mocap_id": setup["actor"]["mocap_id"], "geom_id": setup["actor"]["actor_geom_id"],
                         "radius_m": setup["actor"]["radius_m"], "cylinder_type": int(mj.mjtGeom.mjGEOM_CYLINDER)}
        with ExitStack() as stack:
            archive = stack.enter_context(SensorArchive(drive / "SHARED_SENSORS.zip"))
            journal = stack.enter_context((drive / "DECISIONS.jsonl").open("xb"))

            def emit(row):
                journal.write(inputs.encode(row))
                journal.flush()

            renderer = mj.Renderer(plant.m, height=CAMERA_SHAPE[0], width=CAMERA_SHAPE[1])
            stack.callback(renderer.close)
            sensors = SharedSensorSource(plant, renderer, known, sensor, actor_ids,
                                         depth_sha256=files[str(DEPTH.relative_to(ROOT))])
            save(drive / "CAMERA_BINDING.json", {"camera_name": CAMERA, "camera_id": int(plant.m.camera(CAMERA).id),
                                                "shape": list(CAMERA_SHAPE), "renderer": os.environ["MUJOCO_GL"],
                                                "runtime_receipt_sha256": hash_file(RENDERER_RECEIPT)})
            policy = memory = peer = None
            if method == "SCCR-CP":
                actor_log = stack.enter_context((drive / "ACTORS.console").open("xb"))
                command = [sys.executable, "-B", str(HERE / "actor_peer.py"), str(scope),
                           hash_file(scope / "QUEUE.once"), str(DECISIONS)]
                before = monotonic_ns()
                peer = ActorPeer(command, actor_log, assignment)
                stack.callback(peer.close)
                weights = inputs.read(PAIR / "FROZEN_ACTOR_CHECK.json")["weights_sha256"]
                expected = {size: next(digest for name, digest in weights.items() if marker in name)
                            for size, marker in (("107", "phase6_clean"), ("186", "phase20_unknown"))}
                ready = peer.ready(DecisionBudget(), expected)
                save(drive / "ACTOR_READY.json", {**ready, "startup_wall_ns": monotonic_ns() - before})
                assembler_sha = files[str(ORIGINAL.relative_to(ROOT))]
                controller = bind_controller(files[str(CONTROLLER.relative_to(ROOT))], assembler_sha)
                memory = SCCRCommandMemory(controller(assignment))
                stack.callback(memory.close)
                policy = SCCRPolicyInput(assignment, task["goal_xy"], body_path, assembler_sha256=assembler_sha,
                                         base_actor=RemoteActor(peer, 107), residual_actor=RemoteActor(peer, 186))
            with PairedBackend(plant, public, fixed, task, method, scope, files, emit, sensors=sensors,
                               save_frame=archive.append, policy=policy, memory=memory, actor_peer=peer) as backend:
                drive_start_ns = monotonic_ns()
                outcome = execute(backend, task, method, actor is not None, emit, timing=timing)
                drive_wall_ns = monotonic_ns() - drive_start_ns
        stats = plant.finish()
        clock_record = {key: outcome.pop(key) for key in ("reaction", "decision_timing")}
        save(drive / "TIMING.json", {**clock_record, "task_wall_ns": drive_wall_ns})
        if outcome["execution"] == "unexecuted":
            save(drive / "RESULT.json", {**outcome, "assignment_id": assignment, "classification": "unexecuted",
                                         "independent_audit_complete": False, "native": observed_native(
                                             plant, {"classification": "unexecuted"})})
            return
        if (stats["actual_native"] != plant.count or stats["fully_recorded_native"] != plant.count
                or stats["root_guard_native_count"] != plant.count or stats["minimum_actual_clearance_m"] < .15
                or stats["bad_contacts"] or stats["final_translation_speed_m_s"] > .03):
            raise ValueError("The captured tape differs from the measured clearance or full-stop contract")
        from qualify_capability import replay_capability

        replay = replay_capability(plant)
        assert replay["passed"] and replay["replay_native"] == plant.count
        assert replay["maximum_qpos_qvel_ctrl_mocap_error"] == 0.
        save(drive / "REPLAY.json", replay)
        with (drive / "DECISIONS.jsonl").open() as stream:
            decisions = map(json.loads, stream)
            proposals = sum(row["result"].get("solver_calls", 0) for row in decisions if row["kind"] == "worker_result")
        save(drive / "CAPABILITY_SUMMARY.json", {"method": assignment, "actual_native": plant.count,
             "recorded_native": plant.count, "stop_native": STOP_TICKS,
             "minimum_clearance_m": stats["minimum_actual_clearance_m"], "bad_contacts": stats["bad_contacts"],
             "live_sensor_packets": len(plant.sensor_rows), "solver_calls": proposals})
        subprocess.run([sys.executable, "-B", str(driver.OLD / "independent_audit.py"), str(drive), assignment], check=True)
        subprocess.run([sys.executable, "-B", str(HERE / "causal_audit.py"), str(drive)], check=True)
        causal, paired = (inputs.read(drive / filename) for filename in ("CAUSAL_AUDIT.json", "PAIR_AUDIT.json"))
        assert causal["passed"] and paired["passed"] and causal["native_ticks"] == plant.count
        terminal = {**outcome, "assignment_id": assignment, "independent_audit_complete": True,
                    "minimum_clearance_m": stats["minimum_actual_clearance_m"],
                    "goal_distance_m": stats["goal_distance_m"], "solver_calls": proposals,
                    "reaction": clock_record["reaction"], "time_accounting": paired["time_accounting"],
                    "bad_contacts": 0, "replay_error": 0.}
        if settings["split"] == "qualification":
            terminal["pair_audit_sha256"] = hash_file(drive / "PAIR_AUDIT.json")
            terminal["decision_journal_sha256"] = hash_file(drive / "DECISIONS.jsonl")
        terminal["native"] = observed_native(plant, terminal, causal)
        save(drive / "RESULT.json", terminal)
    except Exception as error:
        terminal = {"assignment_id": assignment, "classification": "technical_censor",
                    "independent_audit_complete": False, "type": type(error).__name__, "error": str(error),
                    "vehicle_steps": plant.count}
        try:
            saved_clock = timing.readout(observation_complete=False)
            terminal["reaction"] = saved_clock["reaction"]
            if not (drive / "TIMING.json").exists():
                save(drive / "TIMING.json", saved_clock)
            terminal["native"] = observed_native(plant, terminal)
        except Exception as partial:
            terminal["partial_readout_error"] = f"{type(partial).__name__}: {partial}"
        save(drive / "FAILURE.json", terminal)
        raise
    finally:
        if not hasattr(plant, "finished_summary"):
            plant.finish()


def main(scope):
    if (os.sched_getaffinity(0) != {2} or os.environ.get("PHASE_REPO") != str(ROOT)
            or int(os.environ["PHASE_HOST_NET_INODE"]) == Path("/proc/self/ns/net").stat().st_ino):
        raise ValueError("V2907 capture requires the isolated Phase CPU2 service")
    with ExitStack() as stack:
        closed_coordinator = stack.enter_context((HELDOUT / "SUPERVISOR.lock").open("rb"))
        fcntl.flock(closed_coordinator, fcntl.LOCK_SH | fcntl.LOCK_NB)
        for path in LOCKS:
            lock = stack.enter_context(path.open("rb"))
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        source = inputs.read(scope / "SOURCE_READBACK.json")
        settings, registered = admit(scope, source)
        drive = scope / "drive"
        drive.mkdir()
        try:
            capture(scope, drive, source, settings, registered)
        except Exception as error:
            if not (drive / "FAILURE.json").exists():
                save(drive / "FAILURE.json", {"assignment_id": settings["assignment_id"],
                     "classification": "technical_censor", "independent_audit_complete": False,
                     "type": type(error).__name__, "error": str(error)})
            raise


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
