"""Cold allowance for group-written files inside each original task slice."""
from pathlib import Path

from experiments.v2333_manual_four_cpu.budget import GroupBudget, LANES

CONSOLE_CAP=4*1024**2
# Six metadata files, each<=64KiB, console, directory/inode block allowances.
# This is part of the existing80MiB other-IO pool, not an added task allowance.
OWNER_HOLD=5*1024**2
KEY='manual-group-owner-console-and-metadata'
PREPARATION_CAP=8*1024**2+320*1024
SHARED_METADATA_CAP=8*1024**2


def require_reservation(record):
    boot_id = Path('/proc/sys/kernel/random/boot_id').read_text().strip()
    if (record.get('scope') != 'FRESH_ACTUAL_FOUR_LANE_CAPACITY_RESERVATION'
            or record.get('actual_original702_and5linktext_verified') is not True
            or record.get('preparation_cap_bytes') != PREPARATION_CAP
            or record.get('shared_metadata_cap_bytes') != SHARED_METADATA_CAP
            or record.get('original_baseline') != 14873092096
            or record.get('boot_id') != boot_id
            or record.get('cpu_by_method') != LANES):
        raise ValueError('NEW_GROUP_FRESH_CENSUS_AND_FIXED_BUDGET_REQUIRED')
    if record.get('charged_before_group', 0) < 15011893248 + PREPARATION_CAP + SHARED_METADATA_CAP:
        raise ValueError('GROUP_PREPARATION_OR_INHERITED_CREDIT_UNDERCHARGED')
    return GroupBudget(record['charged_before_group'])
