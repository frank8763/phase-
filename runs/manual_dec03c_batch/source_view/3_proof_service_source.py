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


def native_body(raw):
    """Preserve evidence semantics while moving rebuild work to the counted engine."""
    from experiments.manual_four_lane.production_source import replace_once

    def replace(old, new):
        nonlocal raw
        raw = replace_once(raw, old.encode(), new.encode())

    replace('self.pack.AppendWriter(self.out/\'DWA_PREDICTIONS.pack\',quota,lambda p,m:p.open(m))',
            'ProofAppender(self.out/\'DWA_PREDICTIONS.pack\',quota,'
            'byte_cap=record_bounds[\'file_reservation_bytes\'],limits=record_bounds)')
    replace('        self.writer=ProofAppender',
            '        from experiments.manual_four_lane_batch.proof_append import ProofAppender\n'
            '        from experiments.manual_four_lane_batch.native_response import NativeResponse, record_limits\n'
            '        record_bounds=record_limits()\n'
            '        self.writer=ProofAppender')
    a = raw.index(b'        self.reconstruct,proof=')
    b = raw.index(b'        self.binding=', a)
    raw = raw[:a] + (
        b"        response=load('phase_native_full_response',C/'response.py')\n"
        b"        self.native=NativeResponse(q,setup,R,source,ledger,response)\n"
        b"        self.reconstruct=self.native.reconstruct\n"
        b"        self.prove=self.native.prove\n"
    ) + raw[b:]
    # The independent Python canary keeps its original work cap.
    replace("        self.live_canary_passed=False;",
            "        self.task_goal=task['goal_xy']\n        self.live_canary_passed=False;")
    replace("            assert {k:self.recipe.array_identity(v)for k,v in rebuilt.items()}=={k:self.recipe.array_identity(v)for k,v in arrays.items()},'FRESH_RECIPE_CANARY_BITS'",
            "            from experiments.manual_dec03c_batch_repair.canary import compare\n"
            "            compare(self,proof,arrays,rebuilt)")
    replace("        else:\n            assert self.recipe_native+n<=self.MAX_REBUILD_NATIVE,'EXACT_REBUILD_NATIVE_CAP'\n"
            "        if mode=='RECIPE':\n            self.escrow.reserve(key,n,self.ledger.python)",
            "        if mode=='RECIPE':\n"
            "            self.native.work.reserve(key,arrays['requests'])")
    a = raw.index(b'                record=json.loads(raw);')
    b = raw.index(b'                self.rebuilt_native+=', a)
    raw = raw[:a] + (
        b"                record=json.loads(raw);start=time.monotonic()\n"
        b"                arrays=self.recipe.regenerate(record,clean,self.binding,"
        b"lambda packet,requests:self.native.rebuild(key,self.q,packet,requests))\n"
    ) + raw[b:]
    replace('    def clean_proof(self,proof):',
            '    def close(self):\n        self.writer.close()\n\n    def clean_proof(self,proof):')
    replace('dict(self.escrow.holds)', 'dict(self.native.work.escrow.holds)')
    replace('poisoned=self.poisoned or self.escrow.poisoned,',
            'poisoned=self.poisoned or self.writer.poisoned or self.escrow.poisoned or self.native.work.escrow.poisoned,')
    replace('maximum_rebuild_subset_native=self.MAX_REBUILD_NATIVE,',
            'maximum_rebuild_subset_native=self.native.work.audit_limit,'
            'reconstruction_engine="COUNTED_CPP",prediction_writer_closed=self.writer.closed,')
    compile(raw, str(ORIGIN), 'exec', dont_inherit=True)
    return raw
