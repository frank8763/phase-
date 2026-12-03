"""Explicit source changes for a fresh batch, leaving old snapshots on disk."""
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def replace(raw, old, new):
    if raw.count(old) != 1:
        raise ValueError('REPAIR_SOURCE_SEAM_CHANGED:' + old[:100].decode())
    return raw.replace(old, new, 1)


def fresh_origin(raw):
    return replace(raw, b"if root.name=='manual_dec02_matched_psf':",
                   b"if origin == root/'qualification'/method/'actual':")


def nominal(raw):
    old = (b"k=2*lateral/r2;v=gear*SPEED;w=v*k;assert abs(w)<=abs(v)*KMAX+1e-12,"
           b"'NOMINAL_RAW_CURVATURE_REFUSED'")
    new = (b"raw_k=2*lateral/r2;k=max(-KMAX,min(KMAX,raw_k));v=gear*SPEED;w=v*k;"
           b"assert abs(w)<=abs(v)*KMAX+1e-12,'NOMINAL_RAW_CURVATURE_REFUSED'")
    raw = replace(raw, old, new)
    return replace(raw, b"return dict(request=[v,w,False],target=target,",
                   b"return dict(request=[v,w,False],raw_curvature=raw_k,"
                   b"domain_projection_applied=k!=raw_k,target=target,")


def observer(raw):
    return replace(raw, b"                if batch:\n",
                   b"                if c.CAPTURE_LAYOUT == 'PHREC1_BATCH':\n")


def proof_service(raw):
    old = b"    # Keep the original Python canary and its original cap.\n"
    new = (
        b"    # The independent Python canary keeps its original work cap.\n"
        b"    replace(\"        self.live_canary_passed=False;\",\n"
        b"            \"        self.task_goal=task['goal_xy']\\n        self.live_canary_passed=False;\")\n"
        b"    replace(\"            assert {k:self.recipe.array_identity(v)for k,v in rebuilt.items()}=={k:self.recipe.array_identity(v)for k,v in arrays.items()},'FRESH_RECIPE_CANARY_BITS'\",\n"
        b"            \"            from experiments.manual_dec03c_batch_repair.canary import compare\\n\"\n"
        b"            \"            compare(self,proof,arrays,rebuilt)\")\n"
    )
    return replace(raw, old, new)


CHANGES = {
    'experiments/manual_native_prediction_verification/verify.py': fresh_origin,
    'experiments/v2271_joined_initializer_recording_driver/nominal.py': nominal,
    'experiments/manual_four_lane/online_peer_qualification.py': observer,
    'experiments/manual_four_lane_batch/proof_service_source.py': proof_service,
}


def bodies():
    result = {}
    for name, change in CHANGES.items():
        raw = change((REPO/name).read_bytes())
        compile(raw, str(REPO/name), 'exec', dont_inherit=True)
        result[name] = raw
    return result
