"""Worst-case accounting for the existing archive writers, with no data changes.

This computes the physical-record ceiling under the guarded descriptor and
schema. It does not include a bound on all optimizer, initializer or exception
inputs. The current two-times-size hold remains in the frozen driver.
"""
import ctypes
import json
from pathlib import Path
import zlib

from experiments.v2268_source_bound_record_schema.schema import (
    COMMAND_INDENTED_SINGLETON_UPPER,
    SENSOR_DEFAULT_UPPER,
)

BLOCK = 4096
TASK_CAP = 224 * 1024**2
BASE_HOLD = 64 * 1024
TERMINAL_HOLD = 1024**2
BYTE_AUDIT_HOLD = 16 * 1024
INITIALIZER_GRANT = 16 * 1024**2
EXCEPTION_HOLD = 57511936
FIELDS = dict(qpos=160, qvel=152, ctrl=88, mocap_pos=24, mocap_quat=32, time=8)
TRACE_FIELDS = dict(**FIELDS, clearance=8, self_margin=8)


class ZStream(ctypes.Structure):
    _fields_ = [
        ('next_in', ctypes.c_void_p), ('avail_in', ctypes.c_uint), ('total_in', ctypes.c_ulong),
        ('next_out', ctypes.c_void_p), ('avail_out', ctypes.c_uint), ('total_out', ctypes.c_ulong),
        ('msg', ctypes.c_void_p), ('state', ctypes.c_void_p), ('zalloc', ctypes.c_void_p),
        ('zfree', ctypes.c_void_p), ('opaque', ctypes.c_void_p), ('data_type', ctypes.c_int),
        ('adler', ctypes.c_ulong), ('reserved', ctypes.c_ulong),
    ]


class DeflateBound:
    """Ask the actual mapped libz for its initialized raw-DEFLATE bound."""

    def __init__(self):
        maps = Path('/proc/self/maps').read_text().splitlines()
        mapped = {line.split()[-1] for line in maps if '/libz.so.' in line}
        assert len(mapped) == 1
        self.path = Path(mapped.pop()).resolve()
        self.library = ctypes.CDLL(str(self.path))
        self.library.zlibVersion.restype = ctypes.c_char_p
        self.version = self.library.zlibVersion()
        assert self.version.decode() == zlib.ZLIB_RUNTIME_VERSION
        stream = ctypes.POINTER(ZStream)
        self.library.deflateInit2_.argtypes = [
            stream, ctypes.c_int, ctypes.c_int, ctypes.c_int,
            ctypes.c_int, ctypes.c_int, ctypes.c_char_p, ctypes.c_int,
        ]
        self.library.deflateBound.argtypes = [stream, ctypes.c_ulong]
        self.library.deflateBound.restype = ctypes.c_ulong
        self.library.deflateEnd.argtypes = [stream]

    def raw(self, size):
        assert type(size) is int and 0 <= size < 2**31
        limits = []
        for level in (zlib.Z_DEFAULT_COMPRESSION, 9):
            stream = ZStream()
            pointer = ctypes.byref(stream)
            status = self.library.deflateInit2_(
                pointer, level, zlib.DEFLATED, -zlib.MAX_WBITS,
                zlib.DEF_MEM_LEVEL, zlib.Z_DEFAULT_STRATEGY, self.version,
                ctypes.sizeof(stream),
            )
            assert status == 0
            try:
                limits.append(self.library.deflateBound(pointer, size))
            finally:
                assert self.library.deflateEnd(pointer) == 0
        assert limits[0] == limits[1] and limits[0] >= size
        return limits[0]


def block(size):
    return (size + BLOCK - 1) // BLOCK * BLOCK


def close_paths(rows, constructor_scans, bound, *, failed_scan_bytes):
    """Include the available failed contact frame, current scan and old file opens.

    Assumptions: at most 69 successful support contacts per row, 68,900 entries
    in the one failed appended frame, and actual constructor scans already
    accounted. A caller must supply a separate proved failed-scan ceiling.
    """
    assert 0 <= rows <= 60000 and constructor_scans >= 0 and failed_scan_bytes >= 0
    traces = rows * sum(TRACE_FIELDS.values())
    nplus1 = (rows + 1) * sum(FIELDS.values())
    good_contact = 69 * (len(json.dumps([52, 52, 'ground_support', -1.7976931348623157e308])) + 2) + 4
    failed_contact = 68900 * 128 + 32
    raw_contacts = 2 + (rows + 1) * good_contact + failed_contact
    raw_sensors = 2 + (constructor_scans + rows // 5 + 1) * (SENSOR_DEFAULT_UPPER + 2) + failed_scan_bytes
    # Logical output charges include the open charge and one allocation block.
    def file_upper(emitted):
        return block(emitted + 2 * BLOCK) + BLOCK

    def npz(fields, count):
        # Fixed f64 arrays, <=3 dimensions and <=60,001 rows. 4KiB per field
        # exceeds NPY headers, ZIP64 local/central headers and header rewrites.
        return sum(bound(count * per_row + 256) + BLOCK for per_row in fields.values()) + BLOCK

    actual_nplus1_upper = file_upper(npz(FIELDS, rows + 1))
    original_nplus1_admit = 2 * block(nplus1) + 65536 + 8192 * len(FIELDS)
    paths = {
        'NATIVE_TRACE.npz': file_upper(npz(TRACE_FIELDS, rows)) if rows else 0,
        'BODY_COMMANDS.json': file_upper(rows * COMMAND_INDENTED_SINGLETON_UPPER + 3),
        'CONTACTS.json.gz': file_upper(bound(raw_contacts) + 18),
        'SENSORS.json.gz': file_upper(bound(raw_sensors) + 18),
        'FULL_STATE_NPLUS1.npz': max(actual_nplus1_upper, original_nplus1_admit),
    }
    # Include the original N+1 pre-write request after the other files charge
    # their ceilings, even though its actual emitted upper is much smaller.
    total = sum(paths.values())
    return dict(native=rows, paths=paths, trace_f64_payload=traces, nplus1_f64_payload=nplus1,
                capture_upper=total, npz_open_and_header_charges=True,
                existing_nplus1_admit=original_nplus1_admit,
                existing_nplus1_emission_upper=actual_nplus1_upper,
                shared_hold_plus_initializer_and_error_reserves=(
                    total + EXCEPTION_HOLD + INITIALIZER_GRANT + TERMINAL_HOLD + BYTE_AUDIT_HOLD + BASE_HOLD
                ))

