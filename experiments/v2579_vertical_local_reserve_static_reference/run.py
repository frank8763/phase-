"""Use the existing held-out static reference entry with the newly bound route."""
from dispatch import EXP, load


if __name__ == "__main__":
    reference = load(EXP / "v2519_heldout_layout_extension_four_methods/run.py", "local_reserve_static_reference")
    reference.main()
