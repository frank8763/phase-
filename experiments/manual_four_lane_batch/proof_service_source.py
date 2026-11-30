"""Select a persistent writer for the unchanged prediction evidence format."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ORIGIN = ROOT/'experiments/v2271_joined_initializer_recording_driver/evidence_service.py'


def body(raw):
    original = b"        self.writer=self.pack.AppendWriter(self.out/'DWA_PREDICTIONS.pack',quota,lambda p,m:p.open(m))"
    if raw.count(original) != 1:
        raise ValueError('EXACT_PREDICTION_WRITER_SEAM_REQUIRED')
    replacement = (
        b"        from experiments.manual_four_lane_batch.proof_append import ProofAppender\n"
        b"        self.writer=ProofAppender(self.out/'DWA_PREDICTIONS.pack',quota,\n"
        b"                                  byte_cap=quota.prediction_record_reservation)"
    )
    patched = raw.replace(original, replacement, 1)
    anchor = b'    def clean_proof(self,proof):'
    if patched.count(anchor) != 1:
        raise ValueError('EXACT_PREDICTION_CLOSE_SEAM_REQUIRED')
    patched = patched.replace(anchor, b'    def close(self):\n        self.writer.close()\n\n'+anchor)
    compile(patched, str(ORIGIN), 'exec', dont_inherit=True)
    return patched
