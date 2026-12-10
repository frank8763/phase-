"""One-shot, explicitly confirmed Q01 dispatch through the V2907 supervisor contract."""
from contextlib import ExitStack
import fcntl
import os
from pathlib import Path
import signal
import subprocess
import sys
from time import monotonic, sleep

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from experiments.v2907_sccr_direct_pair import sequence as original
from experiments.v2914_q01_entry import contract as c

def service_command(base):
    command = base.service_environment()
    command[1] = 'LD_LIBRARY_PATH=' + str(original.MESA) + ':' + command[1].split('=', 1)[1]
    command[-1:] = [str(c.HERE / 'capture.py'), str(c.SCOPE)]
    return [str(ROOT/'experiments/phase_cpu_partition/launch.sh'), '2', c.UNIT, '2400s', *command]

def stage(base):
    with base.locks():
        c.confirmation()
        source = c.source()
        c.need(original.bind_final() == c.settings()['heldout_result_sha256'], 'held-out closure')
        c.need(not (c.PAIR/'PAUSE').exists() and original.REVIEW.is_file(), 'review gate')
        c.need(not c.SCOPE.exists() and not c.SCOPE.is_symlink(), 'repair scope already allocated')
        active = {'active','activating','deactivating','reloading'}
        c.need(original.service_state(c.UNIT).get('ActiveState') not in active, 'service already running')
        now = original.now()
        claim = dict(assignment_id=c.ASSIGNMENT, split='qualification', unit=c.UNIT, ordinal=9,
                     cpu2_cap_seconds=2400, wall_start_utc=now.isoformat(), layout_cutoff_utc=c.CUTOFF.isoformat())
        c.validate_claim(c.SCOPE, c.settings(), claim, now)
        c.SCOPE.mkdir()
        with (c.SCOPE/'ARM.json').open('xb') as target:
            target.write((c.PREP/'ARM_TEMPLATE.json').read_bytes())
        original.save(c.SCOPE/'SOURCE_READBACK.json', source)
        now = original.now()
        claim['wall_start_utc'] = now.isoformat()
        c.validate_claim(c.SCOPE, c.settings(), claim, now)
        original.save(c.SCOPE/'QUEUE.once', claim)
        original.REVIEW.rename(c.SCOPE/'PRIOR_REVIEW_GATE')

def vehicle(base):
    command = service_command(base)
    claim = c.read(c.SCOPE/'QUEUE.once')
    wall = original.datetime.fromisoformat(claim['wall_start_utc'])
    deadline = monotonic() + max(0, 2400 - (original.now()-wall).total_seconds())
    disposition = dict(assignment_id=c.ASSIGNMENT, attempt_id=c.ATTEMPT, return_code=1)
    try:
        subprocess.run(command, check=True, timeout=min(20, max(.001, deadline-monotonic())))
        while monotonic() < deadline:
            state = original.service_state(c.UNIT)
            if state.get('MainPID','0') != '0' and not (c.SCOPE/'OWNED_CHILD').exists():
                original.save(c.SCOPE/'OWNED_CHILD', dict(unit=c.UNIT, pid=int(state['MainPID'])))
            if state.get('ActiveState') not in {'active','activating','reloading','deactivating'}:
                disposition['service'] = state
                break
            sleep(min(1, max(0,deadline-monotonic())))
        else:
            raise TimeoutError('Q01 vehicle budget elapsed')
        result = c.SCOPE/'drive/RESULT.json'
        if result.is_file():
            disposition['return_code'] = int(c.read(result)['classification'] not in original.VALID_OUTCOMES)
    except (OSError, TimeoutError, subprocess.SubprocessError) as error:
        disposition['service_error'] = str(error)
    finally:
        if original.service_state(c.UNIT).get('ActiveState') in {'active','activating','reloading','deactivating'}:
            subprocess.run(['systemctl','--user','stop',c.UNIT], check=True, timeout=30)
        with base.locks():
            gate = (c.SCOPE/'PRIOR_REVIEW_GATE').read_bytes()
            if not original.REVIEW.exists():
                with original.REVIEW.open('xb') as out:
                    out.write(gate)
            c.need(original.REVIEW.read_bytes() == gate, 'original review gate recovery')
            drive = c.SCOPE/'drive'
            if not any((drive/n).exists() for n in ('RESULT.json','FAILURE.json')):
                drive.mkdir(exist_ok=True)
                original.save(drive/'FAILURE.json', dict(assignment_id=c.ASSIGNMENT,classification='technical_censor',
                      independent_audit_complete=False,reason='service_ended_without_terminal_record'))
            original.save(c.SCOPE/'QUEUE_EXIT', disposition)
            with (c.SCOPE/'SERVICE.console').open('xb') as out:
                subprocess.run(['journalctl','--user','-u',c.UNIT,'--no-pager','-o','cat'], stdout=out,timeout=20)

def main():
    c.need(os.sched_getaffinity(0) == {5} and not sys.flags.optimize, 'Phase coordinator CPU5')
    if len(sys.argv) != 1:
        raise ValueError('No alternate assignments or settings are supported')
    base, _ = original.transport()
    with ExitStack() as stack:
        for scope, mode in [(c.PAIR, fcntl.LOCK_EX), (original.HELDOUT, fcntl.LOCK_SH)]:
            stream = stack.enter_context((scope/'SUPERVISOR.lock').open('rb'))
            fcntl.flock(stream, mode | fcntl.LOCK_NB)
        stage(base)
        vehicle(base)
        remaining = min(600, (c.CUTOFF-original.now()).total_seconds())
        c.need(remaining > 0, 'original archive deadline')
        subprocess.run([sys.executable,'-B',str(original.HERE/'draft_archive.py'),str(c.SCOPE),c.UNIT],
                       check=True, timeout=remaining)
        subprocess.run(['taskset','-c','6',sys.executable,'-B',str(c.HERE/'qualification.py')],check=True,timeout=60)

if __name__ == '__main__':
    def interrupted(signum,frame):
        raise InterruptedError('Q01 coordinator interrupted')
    for sig in (signal.SIGHUP, signal.SIGTERM):
        signal.signal(sig, interrupted)
    main()
