"""Exercise shared sensor calculations with audited Phase development tapes."""

from hashlib import sha256
import json
import os
from pathlib import Path

import numpy as np

from experiments.v2170_sccr_live_source_scope import union_features
from experiments.v2176_sccr_common_plant_component.assemble import DEPTH
from experiments.v2907_sccr_direct_pair import sensor_source


ROOT = sensor_source.ROOT
RUNS = ROOT / "runs"
DEPTH_FIXTURE = RUNS / "v2176_sccr_common_plant_component/components/SCCR/actual"
DEPTH_SOURCE_SHA256 = "c5009d06ddebcbc1cd0e4866efea9de7c0929131cf62e1fba21b8e8123c30c2f"


def read(path):
    return json.loads(path.read_bytes())


def hash_files(paths):
    return {str(path.relative_to(ROOT)): sha256(path.read_bytes()).hexdigest() for path in paths}


def check_rays(name, ticks, *, dynamic):
    drive = RUNS / f"v2903_confirmation_g3_{name}" / "drive"
    setup_path = drive / "vehicle/SETUP.json"
    native_path = drive / "vehicle/NATIVE_TRACE.npz"
    journal = drive / "DECISIONS.jsonl"
    audit, replay = drive / "CAUSAL_AUDIT.json", drive / "REPLAY.json"
    assert read(audit)["passed"] and read(replay)["passed"]
    setup = read(setup_path)
    known = setup["known"]
    rows = {}
    with journal.open() as stream:
        for line in stream:
            row = json.loads(line)
            if row["kind"] == "measured_root" and row["origin"]["native_tick"] in ticks:
                assert row["origin"]["native_tick"] not in rows
                rows[row["origin"]["native_tick"]] = row
    assert rows.keys() == set(ticks)
    with np.load(native_path, allow_pickle=False) as native:
        times, mocap = native["time"], native["mocap_pos"]
        for tick in ticks:
            root, scan = rows[tick]["origin"], rows[tick]["packet"]
            assert root["sim_time"] == times[tick - 1]
            circles = known["known_circles"].copy()
            if dynamic:
                actor = setup["actor"]
                xy = mocap[tick - 1, actor["mocap_id"], :2].tolist()
                circles.append([*xy, actor["radius_m"]])
            world = {"native": tick, "sim_time": root["sim_time"], "bounds": [-5., 5.],
                     "rectangles": known["known_rectangles"], "circles": circles}
            values, profile = sensor_source.ray_blocks(root, scan, world, setup["noise"])
            assert profile["primary32_measured_meters_byte_exact"]
            assert profile["lidar_noise_index"] == profile["depth_noise_index"] == tick // 5
            assert set(values) == {"core_lidar36_raw_m", "phase6_lidar32", "phase7_depth15",
                                   "phase17_lidar32", "phase17_depth15"}
            unexpected = {**setup["noise"], "call_offset": 1}
            try:
                sensor_source.ray_blocks(root, scan, world, unexpected)
            except ValueError as error:
                assert "sensor clock" in str(error)
            else:
                raise AssertionError("An altered noise origin was accepted")
    return hash_files([setup_path, native_path, journal, audit, replay])


def check_camera():
    audit = DEPTH_FIXTURE / "FINAL_INDEPENDENT_AUDIT.json"
    evidence = DEPTH_FIXTURE / "SCCR_DEPTH_000000.json"
    data = read(evidence)
    saved = DEPTH_FIXTURE / data["raw_frame"]
    assert read(audit)["passed"] and sha256(saved.read_bytes()).hexdigest() == data["raw_frame_sha256"]
    with np.load(saved, allow_pickle=False) as source:
        depth = source["depth"]
    rgb = np.zeros((*sensor_source.CAMERA_SHAPE, 3), dtype=np.uint8)
    own_state = object()
    calls = []

    class RecordedCamera:
        depth_enabled = False

        def update_scene(self, state, *, camera):
            assert state is own_state and camera == sensor_source.CAMERA
            calls.append("scene")

        def render(self):
            calls.append("depth" if self.depth_enabled else "rgb")
            return depth if self.depth_enabled else rgb

        def enable_depth_rendering(self):
            self.depth_enabled = True

        def disable_depth_rendering(self):
            self.depth_enabled = False

    renderer = RecordedCamera()
    color, depth_copy = sensor_source.capture_camera(renderer, own_state)
    assert calls == ["scene", "rgb", "depth"] and not renderer.depth_enabled
    assert np.array_equal(color, rgb) and np.array_equal(depth_copy, depth)
    assert color is not rgb and depth_copy is not depth
    reduce = sensor_source.depth_reducer(DEPTH_SOURCE_SHA256)
    assert np.array_equal(reduce(depth_copy), np.asarray(data["packet"]["depth24"], dtype=np.float32))
    for invalid in (np.full_like(depth, np.nan), depth[:, :-1], depth.astype(np.float64)):
        try:
            reduce(invalid)
        except ValueError as error:
            assert "finite 64 by 64 depth frame" in str(error)
        else:
            raise AssertionError("An invalid depth image was accepted")
    return hash_files([audit, evidence, saved])


def main():
    assert os.sched_getaffinity(0) == {0}
    inputs = {
        **check_rays("d102_static_rp_ccr", (2200, 4300), dynamic=False),
        **check_rays("d301_dynamic_a_rp_ccr", (2200, 3800), dynamic=True),
        **check_camera(),
    }
    sources = [Path(__file__).resolve(), Path(sensor_source.__file__).resolve(),
               Path(union_features.__file__).resolve(), union_features.PURE, union_features.NOISE,
               union_features.CONSTANTS, DEPTH]
    print(json.dumps({
        "status": "COMMON_SENSOR_CALCULATIONS_VERIFIED_OFFLINE",
        "scope": "audited static and dynamic G3 lidar, an audited SCCR depth image and a software camera adapter",
        "g3_lidar_samples_byte_exact": 4,
        "saved_sccr_depth_reductions_byte_exact": 1,
        "invalid_sensor_inputs_rejected": 7,
        "input_sha256": inputs,
        "source_sha256": hash_files(sources),
        "vehicle_actor_and_renderer_initializations": 0,
        "heldout_outcomes_read": 0,
        "online_v2907_qualification": False,
    }, indent=2))


if __name__ == "__main__":
    main()
