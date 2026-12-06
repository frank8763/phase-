"""Reconstruct the nested continuation and short terminal correction."""
from pathlib import Path
import sys

from dispatch import HERE, load


if __name__ == "__main__":
    worker = load(HERE / "run.py", "v2658_terminal_worker")
    continuation = worker.frozen_continuation()
    original = continuation.prefix_worker()
    audit = original.import_scoped(original.PARENT, "audit.py", "v2658_causal_audit")
    continuation.configure(audit.runner, original)
    worker.continue_reference(audit.runner)
    audit.main(Path(sys.argv[1]))
