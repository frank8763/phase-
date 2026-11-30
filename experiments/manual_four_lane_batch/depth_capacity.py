"""Lossless reversible depth-frame transform for capacity measurements."""

from hashlib import sha256
import io
import json
import lzma
import math


HEIGHT = WIDTH = 64
RAW_BYTES = HEIGHT*WIDTH*4
GROUP = 32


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
