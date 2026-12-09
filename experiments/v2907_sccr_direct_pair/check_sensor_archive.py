"""Verify the complete paired prefix and detect a changed raw image."""

from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path

import numpy as np

from experiments.v2907_sccr_direct_pair import sensor_archive as archive
from experiments.v2907_sccr_direct_pair.sensor_source import depth_reducer


def make_tape(reduce, *, changed_rgb=False, false_depth=False):
    raw = BytesIO()
    scans = []
    with archive.SensorArchive(raw) as tape:
        for tick in range(0, archive.STOP_TICKS + 1, archive.CADENCE):
            scan = {"native_tick": tick, "time": tick * .01, "xy": [0., 0.], "yaw": 0., "ranges": [3.] * 32}
            rgb = np.zeros((*archive.CAMERA_SHAPE, 3), dtype=np.uint8)
            depth = np.full(archive.CAMERA_SHAPE, 1.25, dtype=np.float32)
            frame = {"native": tick, "scan": scan, "blocks": {"rendered_depth24": reduce(depth).tolist()}}
            if tick == archive.STOP_TICKS:
                if changed_rgb:
                    rgb[0, 0, 0] = 1
                if false_depth:
                    depth.fill(1.5)
            tape.append(frame, {"rgb": rgb, "depth": depth}, {"observed_fixture": True})
            scans.append(scan)
    return raw, scans


def main():
    assert os.sched_getaffinity(0) == {1}
    frozen_depth = "c5009d06ddebcbc1cd0e4866efea9de7c0929131cf62e1fba21b8e8123c30c2f"
    reduce = depth_reducer(frozen_depth)
    first, scans = make_tape(reduce)
    second, _ = make_tape(reduce)
    assert archive.verify_tape(first, scans, reduce) == archive.verify_tape(second, scans, reduce) == 441
    prefix = archive.match_prefix(first, second)
    assert prefix["prefix_frames"] == 441 and prefix["prefix_native_ticks"] == 2200
    different, _ = make_tape(reduce, changed_rgb=True)
    assert archive.verify_tape(different, scans, reduce) == 441
    try:
        archive.match_prefix(first, different)
    except ValueError as error:
        assert "native tick 2200" in str(error)
    else:
        raise AssertionError("A changed raw camera byte passed the prefix comparison")
    misprojected, _ = make_tape(reduce, false_depth=True)
    try:
        archive.verify_tape(misprojected, scans, reduce)
    except ValueError as error:
        assert "depth features" in str(error)
    else:
        raise AssertionError("A changed raw depth image verified against the old feature vector")
    root = Path(__file__).resolve().parents[2]
    sources = [Path(__file__).resolve(), Path(archive.__file__).resolve()]
    print(json.dumps({
        "status": "SHARED_SENSOR_ARCHIVE_AND_RAW_PREFIX_VERIFIED_OFFLINE",
        "software_prefix": prefix,
        "one_changed_rgb_byte_rejected": True,
        "misprojected_depth_rejected": True,
        "actual_render_and_vehicle_calls": 0,
        "source_sha256": {str(path.relative_to(root)): sha256(path.read_bytes()).hexdigest() for path in sources},
    }, indent=2))


if __name__ == "__main__":
    main()
