"""Console reservation selected from the frozen morning capacity limits."""

from pathlib import Path
from experiments.v2334_four_lane_io.console import (
    HOLD_BYTES as ORIGINAL_HOLD, KEY, MAX_FILE_BYTES as ORIGINAL_MAX,
    QuotaFile as Original,
)
from experiments.manual_four_lane_batch.production_capacity import GLOBAL_BYTES,CONSOLE_BYTES

MAX_FILE_BYTES = CONSOLE_BYTES-8192


def hold_bytes(quota):
    return CONSOLE_BYTES if quota.limits['storage_limit_bytes']==GLOBAL_BYTES else ORIGINAL_HOLD


def reserve(quota):
    if quota.grant is not None or KEY in quota.holds:
        raise ValueError('CONSOLE_COLD_RESERVATION_REQUIRED')
    quota.hold(KEY,hold_bytes(quota))


class QuotaFile(Original):
    def __init__(self, quota, path):
        self.quota,self.path=quota,Path(path)
        self.remaining=hold_bytes(quota)
        self.file_cap=MAX_FILE_BYTES if self.remaining==CONSOLE_BYTES else ORIGINAL_MAX
        if (quota.holds.get(KEY)!=self.remaining or self.path.exists()
                or not self.path.is_relative_to(quota.output)):
            raise ValueError('EXACT_FROZEN_CONSOLE_RESERVATION')
        with quota.spend(KEY):
            self.stream=self.path.open('xb')
        self._consume(8192)
