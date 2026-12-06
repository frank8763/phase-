"""Use the frozen speed selector with the registered transfer layout."""
from dispatch import EXP, load


pilot = load(EXP / "v2757_certified_speed_selection_pilot/run.py", "phase_shared_speed_selection")
STOP, tape, scoped, stopped = pilot.STOP, pilot.tape, pilot.scoped, pilot.stopped
execute, public_task, modules = pilot.execute, pilot.public_task, pilot.modules


if __name__ == "__main__":
    pilot.worker.modules = modules
    pilot.worker.main()
