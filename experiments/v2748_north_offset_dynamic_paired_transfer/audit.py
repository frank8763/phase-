"""Use the independent matched comparison audit with the north offset inputs."""
from pathlib import Path
import sys

from dispatch import EXP, load


if __name__ == "__main__":
    verifier = load(EXP / "v2719_north_mid_commitment/audit.py", "phase_v2748_fixed_pair_audit")
    verifier.audit(Path(sys.argv[1]), sys.argv[2], sys.argv[3])
