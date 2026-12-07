"""Expose the complete frozen capture in both the worker and its auditor."""
from dispatch import EXP, load


runner = load(EXP / "v2748_north_offset_dynamic_paired_transfer/run.py", "phase_v2826_north_capture")
STOP, execute, modules = runner.STOP, runner.execute, runner.modules
tape, scoped, stopped, public_task = runner.tape, runner.scoped, runner.stopped, runner.public_task


if __name__ == "__main__":
    runner.main()
