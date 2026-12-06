"""Audit the exact recorded action and measured-input journal independently."""
from pathlib import Path
import sys

from dispatch import HERE, load


if __name__ == "__main__":
    worker = load(HERE / "run.py", "v2659_combined_method")
    prefix = worker.prefix_worker()
    audit = prefix.import_scoped(prefix.PARENT, "audit.py", "v2659_full_audit")
    drive = Path(sys.argv[1])
    worker.configure(audit.runner, prefix, drive.parent.name)
    audit.main(drive)
