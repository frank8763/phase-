"""Lossless reversible depth-frame transform for capacity measurements."""

from hashlib import sha256
import io
import json
import lzma
import math
import re
import struct
import zlib
import zipfile


HEIGHT = WIDTH = 64
RAW_BYTES = HEIGHT*WIDTH*4
GROUP = 32
FRAME_MAGIC = b'PHDEP1\0\0'
FRAME_HEADER = struct.Struct('<BII32s32s')
FRAME_NAME = re.compile(r'SCCR_DEPTH_(\d{6})\.npz')
MAX_NPZ = RAW_BYTES+1024


def recorded_frame_bound(maximum_native):
    """Current PHDEP1 raw NPZ fallback, not a hypothetical raw-array layout."""
    if type(maximum_native) is not int or not 0 <= maximum_native <= 60000:
        raise ValueError('DEPTH_RECORD_NATIVE_BOUND')
    frames = maximum_native//5 + 3
    return dict(maximum_native=maximum_native, maximum_frames=frames,
                frame_bytes=len(FRAME_MAGIC)+FRAME_HEADER.size+MAX_NPZ,
                bytes=frames*(len(FRAME_MAGIC)+FRAME_HEADER.size+MAX_NPZ))


def frame_tick(name):
    match = FRAME_NAME.fullmatch(name)
    if match is None or int(match[1]) > 60000 or int(match[1]) % 5:
        raise ValueError('DEPTH_REFERENCE_FRAME_NAME')
    return int(match[1])


def frame_array(np, raw):
    if not 0 < len(raw) <= MAX_NPZ:
        raise ValueError('DEPTH_REFERENCE_NPZ_BYTES')
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        entries = archive.infolist()
        if (len(entries) != 1 or entries[0].filename != 'depth.npy'
                or not RAW_BYTES < entries[0].file_size <= MAX_NPZ):
            raise ValueError('DEPTH_REFERENCE_INFLATED_NPZ_BOUND')
    with np.load(io.BytesIO(raw), allow_pickle=False) as arrays:
        if arrays.files != ['depth']:
            raise ValueError('DEPTH_REFERENCE_NPZ_SCHEMA')
        depth = arrays['depth'].copy()
    transform(np, depth)
    return depth


def npz_bytes(np, depth):
    with io.BytesIO() as buffer:
        np.savez_compressed(buffer, depth=depth)
        return buffer.getvalue()


def encode_frame(np, name, raw, read):
    """Bound every stored frame; references stop at each 32-frame boundary."""
    tick = frame_tick(name)
    depth = frame_array(np, raw)
    # Preserve noncanonical ZIP metadata exactly through the raw fallback.
    candidates = [(0, raw, bytes(32))]
    if npz_bytes(np, depth) == raw:
        candidates.append((1, zlib.compress(transform(np, depth), 3), bytes(32)))
        if tick//5 % GROUP:
            try:
                previous = read(f'SCCR_DEPTH_{tick-5:06d}.npz')
            except KeyError:
                pass  # A real stopped-segment gap starts a new keyframe.
            else:
                prior = frame_array(np, previous)
                candidates.append((2, zlib.compress(transform(np, depth, prior), 3),
                                   sha256(previous).digest()))
    codec, payload, previous_sha = min(candidates, key=lambda row:len(row[1]))
    return (FRAME_MAGIC + FRAME_HEADER.pack(codec, len(raw), len(payload),
                                          sha256(raw).digest(), previous_sha) + payload)


def decode_frame(np, name, raw, read):
    tick = frame_tick(name)
    prefix = len(FRAME_MAGIC)+FRAME_HEADER.size
    if not raw.startswith(FRAME_MAGIC) or len(raw) < prefix:
        raise ValueError('DEPTH_REFERENCE_SELECTED_FORMAT')
    codec, size, count, expected, previous_sha = FRAME_HEADER.unpack_from(raw, len(FRAME_MAGIC))
    if (codec not in (0, 1, 2) or not 0 < size <= MAX_NPZ
            or not 0 < count <= MAX_NPZ or len(raw) != prefix+count):
        raise ValueError('DEPTH_REFERENCE_HEADER')
    payload = raw[prefix:]
    if codec == 0:
        restored = payload
    else:
        previous = None
        if codec == 2:
            if tick//5 % GROUP == 0:
                raise ValueError('DEPTH_REFERENCE_CROSSES_KEYFRAME_BOUNDARY')
            prior = read(f'SCCR_DEPTH_{tick-5:06d}.npz')
            if sha256(prior).digest() != previous_sha:
                raise ValueError('DEPTH_REFERENCE_PREDECESSOR_SHA')
            previous = frame_array(np, prior)
        decoder = zlib.decompressobj()
        unpacked = decoder.decompress(payload, RAW_BYTES+1)
        if len(unpacked) != RAW_BYTES or not decoder.eof or decoder.unused_data:
            raise ValueError('DEPTH_REFERENCE_COMPRESSED_FRAME')
        restored = npz_bytes(np, restore(np, unpacked, previous))
    if codec != 2 and previous_sha != bytes(32):
        raise ValueError('DEPTH_REFERENCE_UNEXPECTED_PREDECESSOR')
    if len(restored) != size or sha256(restored).digest() != expected:
        raise ValueError('DEPTH_REFERENCE_ORIGINAL_NPZ_SHA')
    frame_array(np, restored)
    return restored


def transform(np, depth, predecessor=None):
    if depth.shape != (HEIGHT, WIDTH) or depth.dtype.str != '<f4' or not np.isfinite(depth).all():
        raise ValueError('DEPTH_CAPACITY_FRAME_DOMAIN')
    words = depth.view('<u4')
    if predecessor is not None:
        words = words - predecessor.view('<u4')
    return words.reshape(HEIGHT, WIDTH).view('u1').reshape(HEIGHT, WIDTH, 4).transpose(2,0,1).tobytes()


def restore(np, transformed, predecessor=None):
    if len(transformed) != RAW_BYTES:
        raise ValueError('DEPTH_CAPACITY_TRANSFORM_BYTES')
    plane = np.frombuffer(transformed, 'u1').reshape(4, HEIGHT, WIDTH)
    words = np.ascontiguousarray(plane.transpose(1,2,0)).view('<u4').reshape(HEIGHT, WIDTH)
    if predecessor is not None:
        words = words + predecessor.view('<u4')
    depth = words.view('<f4')
    if not np.isfinite(depth).all():
        raise ValueError('DEPTH_CAPACITY_DECODED_NONFINITE')
    return depth


def run():
    import numpy as np

    from experiments.manual_four_lane_batch.check_saved_batch import CAP, load
    from experiments.manual_four_lane.record_block_close import case_bound
    from experiments.manual_four_lane.navigation import MAX_QUERIES
    from experiments.v2334_four_lane_io.console import HOLD_BYTES

    groups, _ = load()
    original = []
    frames = []
    stream = bytearray()
    blocks = []
    previous = None
    for i, records in sorted(groups.items()):
        raw, = [data for name,data in records.items() if name.endswith('.npz')]
        original.append(raw)
        with np.load(io.BytesIO(raw), allow_pickle=False) as file:
            assert file.files == ['depth']
            depth = file['depth'].copy()
        frames.append(depth)
        stream.extend(transform(np, depth, previous))
        previous = depth
        if (i+1) % GROUP == 0 or i+1 == len(groups):
            blocks.append(lzma.compress(bytes(stream), preset=4))
            previous = None
            stream.clear()

    decoded = []
    packed_hash = sha256()
    for i, block in enumerate(blocks):
        packed_hash.update(block)
        records = GROUP if i+1<len(blocks) else len(groups)-GROUP*i
        decoder = lzma.LZMADecompressor(memlimit=32*1024**2)
        raw = decoder.decompress(block, max_length=records*RAW_BYTES+1)
        assert decoder.eof and not decoder.unused_data and len(raw)==records*RAW_BYTES
        previous = None
        for offset in range(0,len(raw),RAW_BYTES):
            previous = restore(np, raw[offset:offset+RAW_BYTES], previous)
            decoded.append(previous)

    for a,b,payload in zip(frames, decoded, original, strict=True):
        assert a.tobytes()==b.tobytes()
        with io.BytesIO() as reconstructed:
            np.savez_compressed(reconstructed, depth=b)
            assert reconstructed.getvalue()==payload
    actual = sum(map(len,blocks))
    original_bytes = sum(map(len,original))
    holds = case_bound()
    return dict(scope='LOSSLESS_DEPTH_TRANSFORM_REAL_CAPTURE', actual_depth_frames=len(frames),
                original_npz_bytes=original_bytes, lossless_compressed_payload_bytes=actual,
                complete_npz_byte_roundtrip=len(original), payload_sha256=packed_hash.hexdigest(),
                observed_scaled_depth_payload=math.ceil(actual*MAX_QUERIES/len(frames)),
                raw_fallback_depth_bound_bytes=RAW_BYTES*MAX_QUERIES,
                normal_pool_after_owner_bytes=CAP, existing_console_cold_hold_bytes=HOLD_BYTES,
                remaining_after_console_hold_bytes=CAP-HOLD_BYTES,
                prior_physical_case_holds=holds, prior_case_hold_sum=sum(holds.values()),
                full_other_io_bound_proven=False, rendered_frame_count=0,
                physical_native=0, replay_native=0)


if __name__ == '__main__':
    print(json.dumps(run(), sort_keys=True))
