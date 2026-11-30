"""Two exact controller imports observed under the pinned Python 3.10 runtime."""
from hashlib import sha256
from pathlib import Path

from experiments.v2264_derived_runtime_code_binding.code_identity import code_sha

ROOT = Path(__file__).resolve().parents[2]
# Compiler identity includes filename, future flags, line table and nested code.
RECIPES = (
    ('experiments/v2173_sccr_inner_control_readout/readout.py',
     '763bb2916736bc6443c297a97e04da719249b75f4f929d07519a25a8671f6c07',
     '<original_controller_AST_prefixes>',
     'd87cc10228f9d01a5e3cc86fb4eaac3ce317afafcda6f3d0f877c5db1092ba82',
     'd4e507eb905599a7147ce97a642d37d3966682108f2738c45c3f56a44dba0032'),
    ('experiments/v2171_sccr_control_contract_readout/study.py',
     '1ef3230df86abf9396e968384bbfdb5586118c489029f3cace5d9cf0abe51c8f',
     '<extracted_original_source>',
     'f11862f5eaab5394904ca885d773e9c8db404f99f3c2626f3fbafcd0934de70c',
     '54631832ccc4bb01c8939f7d4ba5bee3cea5ff799893ddb8d699d93272f0d6c2'),
)


def register(guard):
    path, raw = guard.pinned(Path(__file__).resolve())
    for origin, expected, filename, fragment, caller in RECIPES:
        _, body = guard.pinned(ROOT / origin)
        if sha256(body).hexdigest() != expected or fragment in guard.derived:
            raise ValueError('SCCR_CONTROLLER_IMPORT_SOURCE_OR_DUPLICATE')
        guard.derived[fragment] = dict(
            role='exact_sccr_controller_import', origin=origin, origin_sha256=expected,
            filename=filename, code_sha256=fragment, caller_code_sha256=caller,
            transform_source=str(path.relative_to(ROOT)), transform_source_sha256=sha256(raw).hexdigest())


def verify_caller(row, caller):
    if code_sha(caller) != row['caller_code_sha256']:
        raise ValueError('SCCR_CONTROLLER_REQUIRES_EXACT_SOURCE_CALLER')
