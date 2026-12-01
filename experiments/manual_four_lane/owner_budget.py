"""Cold allowance for group-written files inside each original task slice."""
from pathlib import Path

from experiments.v2333_manual_four_cpu.budget import GroupBudget, LANES
from experiments.manual_four_lane_batch.dual_budget import DualFilterBudget
from experiments.manual_four_lane_batch.production_capacity import (
    GLOBAL_BYTES, ProductionBudget, RemainingProductionBudget, task_limit,
)
from experiments.manual_dec01_remaining.sccr_budget import SCOPE, SCCRQualificationBudget

CONSOLE_CAP=4*1024**2
# Six metadata files, each<=64KiB, console, directory/inode block allowances.
# This is part of the existing80MiB other-IO pool, not an added task allowance.
OWNER_HOLD=5*1024**2
KEY='manual-group-owner-console-and-metadata'
PREPARATION_CAP=8*1024**2+512*1024
SHARED_METADATA_CAP=8*1024**2


def require_reservation(record, *, remaining_authority=None):
    boot_id = Path('/proc/sys/kernel/random/boot_id').read_text().strip()
    cls = {'FRESH_ACTUAL_FOUR_LANE_CAPACITY_RESERVATION':GroupBudget,
           'FRESH_ACTUAL_DUAL_FILTER_CAPACITY_RESERVATION':DualFilterBudget,
           'FRESH_ACTUAL_MORNING_CAPACITY_RESERVATION':ProductionBudget,
           'FRESH_ACTUAL_REMAINING_ONE_LANE_RESERVATION':RemainingProductionBudget,
           SCOPE:SCCRQualificationBudget}.get(record.get('scope'))
    if (cls is None
            or record.get('actual_original702_and5linktext_verified') is not True
            or record.get('preparation_cap_bytes') != PREPARATION_CAP
            or record.get('shared_metadata_cap_bytes') != SHARED_METADATA_CAP
            or record.get('original_baseline') != 14873092096
            or record.get('boot_id') != boot_id
            or record.get('cpu_by_method') != LANES):
        raise ValueError('NEW_GROUP_FRESH_CENSUS_AND_FIXED_BUDGET_REQUIRED')
    if record.get('charged_before_group', 0) < 15011893248 + PREPARATION_CAP + SHARED_METADATA_CAP:
        raise ValueError('GROUP_PREPARATION_OR_INHERITED_CREDIT_UNDERCHARGED')
    if cls is RemainingProductionBudget:
        method = record.get('selected_method')
        if (remaining_authority is None or remaining_authority.get('user_explicitly_authorized') is not True
                or remaining_authority.get('methods') != [method]
                or remaining_authority.get('global_cap_bytes') != GLOBAL_BYTES
                or remaining_authority.get('task_cap_bytes') != task_limit(method)):
            raise ValueError('REMAINING_PRODUCTION_CAPACITY_AUTHORITY_REQUIRED')
        budget = cls(record['charged_before_group'], method)
    else:
        budget = cls(record['charged_before_group'])
    if cls is not GroupBudget and record.get('budget') != budget.report():
        raise ValueError('FROZEN_SELECTED_LANE_RESERVATION_CHANGED')
    return budget
