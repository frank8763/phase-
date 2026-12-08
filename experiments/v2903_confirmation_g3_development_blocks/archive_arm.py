"""Archive a closed Phase development arm with a separate readback receipt."""

import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from experiments.v2872_confirmation_g2_d101_dynamic_rpccr.record import transport
from experiments.v2890_confirmation_g3_d101_static_continuation import sequence

if __name__ == "__main__":
    assert os.sched_getaffinity(0) == {5}
    assignment, scope, tag = sys.argv[1:]
    base, record = transport()
    sequence.archive(base, record, assignment, Path(scope), tag)
