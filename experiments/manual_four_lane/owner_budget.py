"""Cold allowance for group-written files inside each original task slice."""
CONSOLE_CAP=4*1024**2
# Six metadata files, each<=64KiB, console, directory/inode block allowances.
# This is part of the existing80MiB other-IO pool, not an added task allowance.
OWNER_HOLD=5*1024**2
KEY='manual-group-owner-console-and-metadata'
PREPARATION_CAP=8*1024**2+256*1024
SHARED_METADATA_CAP=8*1024**2
