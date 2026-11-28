"""Cold adoption plus actual nested-physics output/recorder binding."""
import os
import threading
from pathlib import Path
from experiments.v2247_planned_exception_channel.channel import Plan, plan, KEY, FIELDS
from experiments.v2248_planned_exception_filesystem.durable import DurableFailureSink
from experiments.v2235_guarded_driver_integration.driver_binding import RecordingGate as PreviousGate
from experiments.v2235_guarded_driver_integration.recorder import ContactExceptionCapture
from experiments.v2233_raw_contact_diagnostics.metadata_bits import encode
from experiments.v2249_active_exception_context.exception_context import require_clear_exception_context
import json


class AdoptedSink(DurableFailureSink):
    def __init__(self, quota, *, output, np, expected_shapes, plan):
        assert type(plan) is Plan
        assert quota.grant is None and quota.holds.get(KEY) == plan.reservation
        assert KEY not in getattr(quota, 'spending', set())
        assert set(expected_shapes) == FIELDS
        self.output = Path(output).resolve()
        self.quota = quota
        self.np = np
        self.plan = plan
        assert self.output.is_relative_to(quota.output) and self.output.is_dir()
        self.shapes = {key: tuple(value) for key, value in expected_shapes.items()}
        self.pid = os.getpid()
        self.boot = Path('/proc/sys/kernel/random/boot_id').read_text().strip()
        self.remaining = plan.reservation
        self.file_remaining = {}
        self.file_caps = {}
        self.active = None
        self.events = 0
        self.poisoned = False
        self.receipts = []
        self.emitted = {}
        self.debited = {}
        self.write_checks = 0
        self.original_failed_path = self.output / 'FAILED_NATIVE_STATE.npz'
        self.active_record = None
        self.file_caps[self.original_failed_path] = plan.npz_file_cap
        self.file_remaining[self.original_failed_path] = plan.npz_file_cap
        # Deliberately no hold/release/refresh here: adopt the original token.


class RecordingGate(PreviousGate):
    def __init__(self, quota, output, *, plan):
        assert type(plan) is Plan and not plan.production_qualified
        self.quota = quota
        self.output = Path(output).resolve()
        self.plan = plan
        self.vehicle = self.recorder = self.sink = None
        self.original_native = self.original_step = None
        self.attached = self.sealed = self.replay_mode = False
        self.monitor_errors = []
        self.owner_pid = os.getpid()
        self.owner_thread = threading.get_ident()
        self.owner_boot = Path('/proc/sys/kernel/random/boot_id').read_text().strip()
        assert quota.grant is None and KEY not in quota.holds
        quota.hold(KEY, plan.reservation)

    def owner(self):
        assert os.getpid() == self.owner_pid
        assert threading.get_ident() == self.owner_thread
        assert Path('/proc/sys/kernel/random/boot_id').read_text().strip() == self.owner_boot

    def capture_vehicle(self, vehicle):
        self.owner()
        super().capture_vehicle(vehicle)
        try:
            self.physics_output = Path(vehicle.out).resolve()
            assert self.physics_output == self.output / 'physics'
            model = vehicle.m
            assert 1 <= int(model.ngeom) <= self.plan.ngeom
            assert int(model.nflex) == int(model.npair) == int(model.nplugin) == 0
            assert len(model.geom_type) == int(model.ngeom)
            assert all(int(kind) in range(8) for kind in model.geom_type)
        except BaseException:
            self.sealed = True
            raise

    def attach_initial(self, np, initial, counted_native, phase):
        self.owner()
        assert self.vehicle is not None and not self.attached and not self.sealed
        assert self.quota.holds.get(KEY) == self.plan.reservation
        self.quota.retire_grant()
        try:
            self.sink = AdoptedSink(
                self.quota, output=self.physics_output, np=np,
                expected_shapes={key: getattr(value, 'shape', ()) for key, value in initial.items()},
                plan=self.plan)
            self.vehicle.native = counted_native
            self.vehicle.step = self.original_step
            self.recorder = ContactExceptionCapture(
                self.vehicle, phase=phase, write_complete_failure=self.sink)
            assert self.recorder.buffers.geom_count == int(self.vehicle.m.ngeom)
            catalog = self.recorder.buffers.catalog
            encoded_bytes = json.dumps(encode(catalog), separators=(',', ':'), allow_nan=False).encode()
            assert len(encoded_bytes) + 1 <= self.plan.catalog_upper
            self.sink.bind_active_record(lambda: self.recorder.active)
            self.attached = True
        except BaseException:
            self.sealed = True
            self.vehicle.native = self.blocked
            self.vehicle.step = self.blocked
            raise

    def before_actual(self):
        self.owner()
        require_clear_exception_context()
        return super().before_actual()

    def seal_actual(self):
        self.owner()
        return super().seal_actual()
