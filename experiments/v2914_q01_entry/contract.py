"""Identity, deadline and immutable inputs of the one public repair attempt."""
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
RUN = ROOT / 'runs'
PREP = RUN / HERE.name
PAIR = RUN / 'v2907_sccr_direct_pair'
SCOPE = RUN / 'v2907_sccr_direct_pair_arm_repair_v2914_q01'
ANCHOR = RUN / 'v2907_sccr_direct_pair_arm_0001/drive/vehicle'
UNIT = 'phase-v2914-q01-d101-static-sccr-cp'
ATTEMPT = 'V2914-Q01'
ASSIGNMENT = 'D101_static__SCCR-CP'
CUTOFF = datetime.fromisoformat('2026-12-10T05:17:36.587905+00:00')
LATEST = CUTOFF - timedelta(seconds=3000)
ORIGINAL = '6ce75c8044c610be9d0e25551d3b2361487f44a98e54877c9abd1a7d0ee8380c'

def read(p):
    return json.loads(p.read_bytes())

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def need(condition, message):
    if not condition:
        raise ValueError(message)

def settings():
    return dict(assignment_id=ASSIGNMENT, split='qualification', ordinal=9,
                attempt_id=ATTEMPT, prefix_anchor=str(ANCHOR.relative_to(ROOT)),
                heldout_result_sha256='924776cd0f19d0bf5546323a3f9be41fd2424f014ebaf6ebbdee41ee2ad28bc8')

def manifest():
    location = PREP / 'FREEZE.json'
    data = read(location)
    old = PAIR / 'SOURCE_READBACK.json'
    need(sha(old) == ORIGINAL, 'original V2907 source receipt')
    files = dict(read(old)['files'])
    for key, value in data['additional'].items():
        need(key not in files or files[key] == value, 'inherited source changed')
        files[key] = value
    for key, digest in files.items():
        need(sha(ROOT / key) == digest, 'source mismatch ' + key)
    need(read(PREP/'ARM_TEMPLATE.json') == settings(), 'settings template')
    return files

def source():
    files = manifest()
    remote = read(PREP/'REMOTE_SOURCE.json')
    expected = read(PREP/'FREEZE.json')['published']
    need(remote['files'] == {p: sha(ROOT / p) for p in expected}, 'remote delta')
    need(len(remote['commit']) == 40, 'remote commit')
    files[str((SCOPE/'ARM.json').relative_to(ROOT))] = sha(PREP/'ARM_TEMPLATE.json')
    return dict(files=files, git=remote)

def confirmation():
    digest = sha(PREP/'FREEZE.json')
    verified = read(PREP/'INDEPENDENT_READBACK.json')
    need(verified['passed'] is True and verified['freeze_sha256'] == digest and
         verified['remote_receipt_sha256'] == sha(PREP/'REMOTE_SOURCE.json'), 'CPU6 proof')
    need(read(PREP/'EXECUTION_CONFIRMATION.json') == dict(attempt_id=ATTEMPT, max_claims=1,
         freeze_sha256=digest, independent_readback_sha256=sha(PREP/'INDEPENDENT_READBACK.json'),
         latest_start_utc=LATEST.isoformat()), 'specific authorization')

def validate_claim(scope, arm, claim, now):
    need(scope == SCOPE and scope.resolve() == SCOPE and arm == settings(), 'Q01 scope and settings')
    need(claim['assignment_id'] == ASSIGNMENT and claim['ordinal'] == 9 and
         claim['unit'] == UNIT and claim['split'] == 'qualification' and
         claim['cpu2_cap_seconds'] == 2400, 'Q01 claim identity')
    start = datetime.fromisoformat(claim['wall_start_utc'])
    need(datetime.fromisoformat(claim['layout_cutoff_utc']) == CUTOFF and
         start <= LATEST and start <= now < min(start + timedelta(seconds=2400), CUTOFF),
         'Q01 claim lacks the original time allowance')

def admit(scope, receipt):
    need(scope == SCOPE and (scope/'PRIOR_REVIEW_GATE').is_file()
         and not (scope/'QUEUE_EXIT').exists(), 'Q01 review and exit')
    confirmation()
    need(receipt == source(), 'runtime receipt differs from the freeze')
    need(sha(scope/'ARM.json') == sha(PREP/'ARM_TEMPLATE.json'), 'arm template bytes')
    arm = read(scope/'ARM.json')
    validate_claim(scope, arm, read(scope/'QUEUE.once'), datetime.now(timezone.utc))
    from experiments.v2907_sccr_direct_pair.registered_inputs import RegisteredInputs
    return arm, RegisteredInputs().bind('D101_static','SCCR-CP')
