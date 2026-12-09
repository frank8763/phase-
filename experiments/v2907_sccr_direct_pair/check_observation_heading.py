"""Check the common lidar heading encoding without a vehicle or actor."""

from hashlib import sha256
import json
import os
from pathlib import Path

import numpy as np

from experiments.v2855_confirmation_offline_runtime_adapters.observation import lidar_packet
from experiments.v2907_sccr_direct_pair.observation import FEATURES, ROOT, shared_frame


OUT = ROOT / "runs/v2907_sccr_direct_pair"
FIXTURE = ROOT / "runs/v2903_confirmation_g3_d301_dynamic_a_rp_ccr/drive/DECISIONS.jsonl"
ADAPTER = Path(__file__).with_name("observation.py")
ORIGINAL = OUT / "ORIGINAL_OBSERVATION_SOURCE.py.txt"


def check_packet(root, scan):
    # Use stand-in auxiliary sensor blocks to isolate the primary lidar check.
    blocks = {name: [0.] * size for name, (size, _) in FEATURES.items()}
    blocks["phase17_lidar32"] = (np.asarray(scan["ranges"], dtype=np.float32) / 3.).tolist()
    frame = shared_frame(root, scan, blocks)
    assert frame["body"] == root["body"] and frame["scan"] == scan
    return blocks


def main():
    assert os.sched_getaffinity(0) == {0}
    prior = json.loads((OUT / "OBSERVATION_CHECK.json").read_bytes())["source_and_input_sha256"]
    original_hash = sha256(ORIGINAL.read_bytes()).hexdigest()
    assert original_hash == prior[str(ADAPTER.relative_to(ROOT))]
    saved_frames = 0
    for name, expected in prior.items():
        if not Path(name).name.startswith("SCCR_UNION_"):
            continue
        raw = (ROOT / name).read_bytes()
        assert sha256(raw).hexdigest() == expected
        saved = json.loads(raw)
        packet, receipt = saved["sensor_packet"], saved["receipt"]
        blocks = {name: packet[name] for name in FEATURES}
        frame = shared_frame(receipt["packet"], receipt["scan"], blocks)
        assert frame["scan"] == receipt["scan"] and frame["blocks"] == blocks
        saved_frames += 1
    assert saved_frames == 3

    # Read the public root at reset from a G3 development decision journal.
    with FIXTURE.open("rb") as stream:
        line = stream.readline()
    sample = json.loads(line)
    assert sample["kind"] == "measured_root"
    root, scan = sample["origin"], sample["packet"]
    assert root["native_tick"] == scan["native_tick"] == 0
    heading_rounding = abs(scan["yaw"] - root["body"][2])
    assert heading_rounding > 1e-8
    blocks = check_packet(root, scan)

    for invalid_yaw in (root["body"][2], float(np.nextafter(np.float32(scan["yaw"]), np.float32(np.inf))),
                        float("nan")):
        try:
            shared_frame(root, {**scan, "yaw": invalid_yaw}, blocks)
        except ValueError as error:
            assert str(error) == "Sensor sample and measured body are not at the same cause"
        else:
            raise AssertionError("An incorrectly encoded lidar bearing was accepted")

    registry_path = OUT / "REGISTRATION.json"
    raw = registry_path.read_bytes()
    layouts = json.loads(raw)["layouts"]
    rounded = 0
    for layout in layouts:
        yaw = layout["start_yaw"]
        body = [*layout["start_xy"], yaw, 0., 0.]
        test_root = {"native_tick": 0, "sim_time": 0., "body": body}
        reading = lidar_packet({"seed": 0, "call_offset": 0, "cadence_native_ticks": 5},
                               0, 0., body[:2], yaw, np.ones(32), lambda values, *_: values)
        check_packet(test_root, reading)
        rounded += abs(reading["yaw"] - yaw) > 1e-8
    assert len(layouts) == 16
    print(json.dumps({
        "status": "COMMON_LIDAR_HEADING_ENCODING_VERIFIED_OFFLINE",
        "scope": "saved SCCR frames, one public G3 reset with stand-in auxiliary blocks, and registered start headings",
        "saved_sccr_frames": saved_frames,
        "public_g3_reset_frame_sha256": sha256(line).hexdigest(),
        "public_g3_heading_rounding_rad": heading_rounding,
        "registered_layouts_checked": len(layouts),
        "registered_headings_outside_original_tolerance": rounded,
        "incorrect_encodings_rejected": 3,
        "registration_sha256": sha256(raw).hexdigest(),
        "original_source_sha256": original_hash,
        "adapter_sha256": sha256(ADAPTER.read_bytes()).hexdigest(),
        "check_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
        "model_renderer_actor_and_vehicle_calls": 0,
        "heldout_outcomes_read": 0,
        "online_qualification": False,
    }, indent=2))


if __name__ == "__main__":
    main()
