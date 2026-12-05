"""Apply the unchanged measured-root branch driver to the causal prefix."""
import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
spec = importlib.util.spec_from_file_location("phase_v2348_branch_base",
    ROOT / "experiments/v2346_crossing_certified_refuge_branch/run.py")
branch = importlib.util.module_from_spec(spec)
spec.loader.exec_module(branch)
branch.HERE = HERE
branch.OUT = ROOT / "runs/v2348_causal_parked_crossing_branch"
branch.PARENT = ROOT / "runs/v2332_dynamic_alternate_phase"
branch.REFERENCE = branch.PARENT / "visible_crossing_B/RP-CCR-AXIS/drive"
branch.NAME = "CAUSAL-LONG-REFUGE"
branch.DRIVE = branch.OUT / "visible_crossing_B" / branch.NAME / "drive"
branch.TICK = 3480
branch.PULSE = 2100


original_write = branch.write


def write(path, value):
    if path.name == "BRANCH_CERTIFICATE.json":
        assert value.pop("exact_oracle_reference_prefix")
        value["exact_archived_causal_prefix"] = True
        value["historical_fixed_oracle_wait"] = False
    original_write(path, value)


def preflight():
    original = branch.read(branch.REFERENCE / "RESULT.json")
    assert original["termination"] == "RESERVED_STOP_EXHAUSTED" and original["normal_native"] == 3405
    prior = branch.read(ROOT / "runs/v2347_crossing_causal_recovery_roots/drive/RESULT.json")["phases"]["three_pi_over_2"]
    assert prior["first_settled_native"] == branch.TICK
    row = prior["checks"][0]
    assert row["native_tick"] == branch.TICK
    short, long = row["checks"]
    assert short["pulse_native"] == 100 and not short["forecast_variants"]["bounded_speed_acceleration"]["qualified"]
    assert long["pulse_native"] == branch.PULSE and long["forecast_variants"]["bounded_speed_acceleration"]["qualified"]
    result, _, _, _ = branch.qualify_saved(branch.REFERENCE)
    assert result["admitted"]
    assert all(result[key] == long[key] for key in ("rollout_state_sha256", "rollout_ctrl_sha256"))
    assert abs(result["actor_m"]-long["forecast_variants"]["bounded_speed_acceleration"]["dynamic_m"]) <= 1e-12
    names = ("SETUP.json", "INITIAL_STATE.npz", "NATIVE_TRACE.npz", "BODY_COMMANDS.json", "SENSORS.json.gz", "CONTACTS.json.gz")
    write(branch.OUT / "PREFLIGHT.json", {"passed": True, "new_physical_steps": 0, "certificate": result,
          "source_sha256": {str((branch.REFERENCE / "vehicle" / name).relative_to(ROOT)):
                            branch.sha(branch.REFERENCE / "vehicle" / name) for name in names}})


branch.preflight = preflight
branch.write = write


if __name__ == "__main__":
    branch.main()
