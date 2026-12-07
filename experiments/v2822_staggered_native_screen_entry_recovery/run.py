"""Expose V2719's public keys through the frozen native screen interface."""
from dispatch import EXP, PRIOR, load


parent = load(EXP / PRIOR / "run.py", "phase_v2822_parent_screen")
scoped = parent.scoped


def bind_reference(folder, name):
    module = scoped(folder, name)
    if folder.name == "v2719_north_mid_commitment":
        assert not hasattr(module, "reference")
        assert module.PUBLIC_KEYS == ("known", "actuator_ids", "limits", "slew_per_second", "dt")
        module.reference = module
    return module


if __name__ == "__main__":
    parent.scoped = bind_reference
    parent.main()
