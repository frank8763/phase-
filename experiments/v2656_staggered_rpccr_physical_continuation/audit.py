"""Independently rebuild the physical prefix and all new signed certificates."""
from pathlib import Path
import sys

from dispatch import HERE, load


if __name__ == "__main__":
    worker = load(HERE / "run.py", "v2656_continuation_worker")
    original = worker.prefix_worker()
    audit = original.import_scoped(original.PARENT, "audit.py", "v2656_causal_audit")
    worker.configure(audit.runner, original)
    audit.main(Path(sys.argv[1]))
