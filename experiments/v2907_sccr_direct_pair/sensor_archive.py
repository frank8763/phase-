"""Preserve the shared sensor bytes and independently compare paired prefixes."""

from hashlib import sha256
import json
from zipfile import ZIP_DEFLATED, ZipFile

import numpy as np

from experiments.v2854_confirmation_input_adapter.inputs import encode
from experiments.v2855_confirmation_offline_runtime_adapters.budget import STOP_TICKS
from experiments.v2907_sccr_direct_pair.sensor_source import CAMERA_SHAPE


NAMES = ("frame.json", "rgb.u8", "depth.f32")
CADENCE = 5


def names_at(tick):
    return tuple(f"{tick:06d}/{name}" for name in NAMES)


class SensorArchive:
    def __init__(self, file):
        self.file = ZipFile(file, "x", compression=ZIP_DEFLATED, compresslevel=3)
        self.next_tick = 0

    def __enter__(self):
        return self

    def __exit__(self, kind, value, traceback):
        self.file.close()

    def append(self, frame, raw, profile):
        tick = frame["native"]
        if type(tick) is not int or tick != self.next_tick or frame["scan"]["native_tick"] != tick:
            raise ValueError("Common sensor archive requires every sampled native tick in order")
        rgb, depth = raw["rgb"], raw["depth"]
        if (rgb.dtype != np.uint8 or rgb.shape != (*CAMERA_SHAPE, 3) or depth.dtype != np.float32
                or depth.shape != CAMERA_SHAPE or not np.isfinite(depth).all()):
            raise ValueError("Invalid raw image shape, encoding or values")
        rgb_bytes = rgb.tobytes(order="C")
        depth_bytes = depth.astype("<f4", copy=False).tobytes(order="C")
        document = encode({"frame": frame, "profile": profile, "rgb_sha256": sha256(rgb_bytes).hexdigest(),
                           "depth_sha256": sha256(depth_bytes).hexdigest()})
        for name, member in zip(names_at(tick), (document, rgb_bytes, depth_bytes), strict=True):
            self.file.writestr(name, member)
        self.next_tick += CADENCE


def read_frame(tape, tick):
    metadata, rgb, depth = (tape.read(name) for name in names_at(tick))
    record = json.loads(metadata)
    if (record["frame"]["native"] != tick or record["frame"]["scan"]["native_tick"] != tick
            or len(rgb) != 3 * np.prod(CAMERA_SHAPE) or len(depth) != 4 * np.prod(CAMERA_SHAPE)
            or sha256(rgb).hexdigest() != record["rgb_sha256"] or sha256(depth).hexdigest() != record["depth_sha256"]
            or not np.isfinite(np.frombuffer(depth, dtype="<f4")).all()):
        raise ValueError("Common sensor archive member has invalid raw bytes or tick")
    return record, (metadata, rgb, depth)


def verify_tape(file, scans, depth_reducer):
    """Verify the common scan binding and raw-to-feature depth projection."""
    with ZipFile(file) as tape:
        ticks = range(0, CADENCE * len(scans), CADENCE)
        expected = [name for tick in ticks for name in names_at(tick)]
        if not expected or tape.namelist() != expected:
            raise ValueError("Common sensor archive does not cover the measured lidar clock")
        for tick, scan in zip(ticks, scans, strict=True):
            record, (_, _, depth) = read_frame(tape, tick)
            frame = record["frame"]
            image = np.frombuffer(depth, dtype="<f4").reshape(CAMERA_SHAPE)
            blocks = depth_reducer(image)
            if frame["scan"] != scan or not np.array_equal(blocks, np.asarray(frame["blocks"]["rendered_depth24"], np.float32)):
                raise ValueError("Common sensor bytes do not bind measured lidar and depth features")
    return len(scans)


def match_prefix(first, second):
    """Compare raw RGB, raw depth and causal frame bytes through the shared prefix."""
    digest = sha256()
    with ZipFile(first) as left, ZipFile(second) as right:
        if len(left.namelist()) != len(set(left.namelist())) or len(right.namelist()) != len(set(right.namelist())):
            raise ValueError("Duplicate entries in paired sensor archives")
        for tick in range(0, STOP_TICKS + 1, CADENCE):
            _, a = read_frame(left, tick)
            _, b = read_frame(right, tick)
            if a != b:
                raise ValueError(f"Raw paired sensor prefix differs at native tick {tick}")
            for part in a:
                digest.update(len(part).to_bytes(8, "little"))
                digest.update(part)
    return {"prefix_native_ticks": STOP_TICKS, "prefix_frames": STOP_TICKS // CADENCE + 1,
            "raw_sensor_prefix_sha256": digest.hexdigest()}
