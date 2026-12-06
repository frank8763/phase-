"""Run the original west independent audit against the new registered runner."""
from pathlib import Path
import sys

from dispatch import EXP, load


if __name__ == "__main__":
    audit = load(EXP / "v2575_vertical_west_refuge_commitment_pair/audit.py", "west_wider_authority_audit")
    audit.main(Path(sys.argv[1]), sys.argv[2])
