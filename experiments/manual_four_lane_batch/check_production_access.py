"""Exercise the candidate access seam and canonical proof writer on real data."""

from hashlib import sha256
import io
import json
from pathlib import Path
import sys

from experiments.manual_four_lane_batch.audit_sources import bodies
from experiments.manual_four_lane_batch.check_saved_batch import CORPUS, load
from experiments.manual_four_lane_batch.proof_append import ProofAppender
from experiments.manual_four_lane_batch.record_access import open_audit, open_capture
from experiments.v1436_pathlib_control_rename.bounded_io import OutputBoundary
from experiments.v1903_dwa_durable_proof_pack.proof_pack import read_record


def run(output):
    import numpy as np

    output = Path(output).resolve()
    assert output.is_relative_to(CORPUS.parents[5]/'runs') and output.is_dir()
    groups, _ = load()
    sample = groups[83]
    writer_path = output/'BATCH_RECORDS.bin'
    proof_path = output/'DWA_PREDICTIONS.pack'
    cap = 8*1024**2
    debits = {writer_path: [], proof_path: []}

    def charge(path, amount):
        series = debits[path]
        if sum(series)+amount > cap:
            raise ValueError('TEST_INTERCEPTED_OUTPUT_LIMIT')
        series.append(amount)

    class Quota:
        def __init__(self):
            self.output = output

        def admit(self, pending, stage):
            assert stage == 'BOUNDED_CANONICAL_PROOF_APPEND'
            assert pending+sum(debits[proof_path]) <= cap

    kwargs = dict(fallback_json=lambda p:json.loads(p.read_bytes()), fallback_npz=np.load,
                  fallback_sha=lambda p:sha256(p.read_bytes()).hexdigest())
    proofs = {}
    with OutputBoundary(output, charge):
        with open_capture(output, byte_cap=cap, **kwargs) as access:
            writer = access.writer
            for label, raw in sorted(sample.items()):
                path = output/label
                if label.endswith('.json'):
                    access.write_json(path, json.loads(raw))
                    assert access.read_json(path) == json.loads(raw)
                else:
                    with np.load(io.BytesIO(raw), allow_pickle=False) as arrays:
                        access.write_depth(path, {'depth':arrays['depth']}, np)
                assert access.exists(path) and access.sha(path)==sha256(raw).hexdigest()
            writer.flush()
            assert not writer.pending
            for label, raw in sample.items():
                assert access.sha(output/label)==sha256(raw).hexdigest()
            receipt = writer.close()
        appender = ProofAppender(proof_path, Quota(), byte_cap=cap)
        try:
            with (CORPUS/proof_path.name).open('rb') as original:
                for records in groups.values():
                    for label, raw in sorted(records.items()):
                        if not label.endswith(('_shadow.json','_admission_0.json')):
                            continue
                        row = json.loads(raw)['hybrid_evidence']
                        body, end = read_record(original, row['offset'], row['name'])
                        assert end == row['offset'] + row['frame_bytes']
                        proofs[row['name']] = (appender.append(row['name'], body), sha256(body).hexdigest())
        finally:
            appender.close()
    with open_audit(output, byte_cap=cap, **kwargs) as access, proof_path.open('rb') as proof_file:
        view = access.view
        assert access.verify_all(output)['records'] == len(sample)
        assert list(access.glob('*.json')) == sorted(output/name for name in sample if name.endswith('.json'))
        assert view.chain.hex()==receipt['chain_sha256']
        for name, raw in sample.items():
            path = output/name
            assert access.exists(path) and not path.exists() and access.sha(path)==sha256(raw).hexdigest()
            if name.endswith('.npz'):
                with access.load_npz(path) as actual, np.load(io.BytesIO(raw), allow_pickle=False) as expected:
                    assert np.array_equal(actual['depth'], expected['depth'])
        for name, (proof, expected) in proofs.items():
            raw, end = read_record(proof_file, proof['offset'], name)
            assert end==proof['offset']+proof['frame_bytes'] and sha256(raw).hexdigest()==expected
    assert len(proofs)==334
    assert all(path.stat().st_size+8192==sum(values) and values[0]==8192
               for path, values in debits.items())
    for path in (writer_path,proof_path):
        assert path.stat().st_blocks*512 <= cap

    changes = {}
    for method in ('PSF','PCBF','SCCR'):
        audit, depth = bodies(method)
        changes[method] = dict(audit_access_sites=sum(row[1] for row in audit.values()),
                               audited_bodies=len(audit), depth_body_sha256=sha256(depth).hexdigest())
        assert b'records.write_depth' in depth and b'records.load_npz' in depth
    return dict(scope='BATCH_TYPED_ACCESS_AND_CANONICAL_PREDICTION_BYTES', captured_members=len(sample),
                prediction_receipts=len(proofs), prediction_payload_sha_all_match=True,
                prediction_file_bytes=proof_path.stat().st_size,
                recorder_file_bytes=writer_path.stat().st_size,
                prediction_open_debit_avoided=(len(proofs)-1)*8192,
                writer_open_charges={'batch':8192,'proof':8192}, derived_audit_sources=changes,
                producer_and_independent_predicates_have_read_seams=True,
                production_entry_frozen=False, vehicle_native=0, replay_native=0)


if __name__ == '__main__':
    print(json.dumps(run(sys.argv[1]), sort_keys=True))
