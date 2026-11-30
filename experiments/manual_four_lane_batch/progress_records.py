"""Lossless progress writer using the existing bounded PHBATCH1 framing.

Each checkpoint is durable before the normal writer would return. The status
names are kept out of the decision-record name space and no earlier state is
overwritten. A sealed reader verifies the history independently.
"""

from experiments.manual_four_lane_batch.batch_records import ENTRY, HEADER, MAGIC, OPEN_DEBIT, SEALED_BYTES, Reader, Writer
from experiments.v2271_joined_initializer_recording_driver.metadata_pack import serialized

QUERY_LIMIT = 11520
ACTOR = 'SCCR_UNION_POLICY_PROGRESS.json'
NAVIGATION = 'FILTER_CONTINUOUS_PROGRESS.json'
SCHEMAS = {ACTOR: (7+4*QUERY_LIMIT, 512), NAVIGATION: (QUERY_LIMIT, 256)}


def storage_bound():
    # Numbered names have one ASCII stream letter and five decimal digits.
    per_record = ENTRY.size+HEADER.size+32+6
    return OPEN_DEBIT+len(MAGIC)+SEALED_BYTES+sum(
        count*(per_record+width) for count,width in SCHEMAS.values())


class ProgressRecords:
    def __init__(self, stream, *, sync):
        self.writer = Writer(stream, byte_cap=storage_bound()-OPEN_DEBIT, sync=sync)
        self.counts = dict.fromkeys(SCHEMAS, 0)

    def latest_name(self, name):
        seq = self.counts[name]
        if not seq:
            raise KeyError(name)
        return self.record_name(name, seq-1)

    @staticmethod
    def record_name(name, seq):
        prefix = 'A' if name == ACTOR else 'N'
        return f'{prefix}{seq:05d}'

    def append(self, name, value):
        count_limit, width = SCHEMAS[name]
        seq = self.counts[name]
        raw = serialized(value)
        if seq >= count_limit or len(raw) > width:
            raise ValueError('FORMAL_PROGRESS_COUNT_OR_WIDTH')
        self.writer.append(self.record_name(name, seq), raw)
        self.writer.flush()
        self.counts[name] = seq+1
        return raw

    def close(self):
        return self.writer.close()


    def verify(self, stream, receipt):
        reader = Reader(stream, byte_cap=storage_bound()-OPEN_DEBIT,
                        record_cap=sum(count for count, _ in SCHEMAS.values()))
        expected = {self.record_name(name, seq)
                    for name, count in self.counts.items() for seq in range(count)}
        if (reader.chain.hex() != receipt['chain_sha256']
                or reader.bytes != receipt['bytes']
                or set(reader.index) != expected):
            raise ValueError('FORMAL_PROGRESS_INDEPENDENT_SEAL')
        return reader
