"""Finite OS-affinity and reservation checks; no algorithm/model invocation."""
import json
import os
from pathlib import Path
import select
import subprocess
import sys
import time

from experiments.v2333_manual_four_cpu.budget import GroupBudget, LANES, TASK


def child(method):
    import threading
    from experiments.v2333_manual_four_cpu import resource_policy as policy
    original_query = os.sched_getaffinity
    policy.install(method)
    observed = []
    def worker():
        for requested in ({2}, {4}, {6}):
            os.sched_setaffinity(0, requested)
            observed.append(sorted(os.sched_getaffinity(0)))
    thread = threading.Thread(target=worker)
    thread.start(); thread.join(timeout=3)
    if thread.is_alive() or observed != [[LANES[method]]] * 3:
        raise AssertionError('REAL_OWN_THREAD_AFFINITY')
    negatives = []
    for label, call in [('foreign_pid', lambda: os.sched_setaffinity(-1, {2})),
                        ('foreign_cpu', lambda: os.sched_setaffinity(0, {15})),
                        ('second_install', lambda: policy.install(method))]:
        try:
            call()
        except ValueError:
            negatives.append(label)
        else:
            raise AssertionError(label)
    if os.sched_getaffinity is not original_query:
        raise AssertionError('AFFINITY_QUERY_REPLACED')
    ready = policy.report()
    ready.update(thread_role_requests=observed, refused=negatives,
                 numerical_imports=False, models_started=0,
                 process_kind='STDLIB_CPU_POLICY_CHECK_NOT_ALGORITHM')
    print(json.dumps(ready), flush=True)
    # Wait for the parent to observe all four live identities simultaneously.
    if not select.select([sys.stdin], [], [], 10)[0]:
        raise TimeoutError('PARENT_RENDEZVOUS_TIMEOUT')
    if sys.stdin.readline() != 'release\n':
        raise ValueError('RENDEZVOUS_COMMAND')


def main():
    if len(sys.argv) == 3 and sys.argv[1] == '--child':
        child(sys.argv[2]); return
    if sys.argv[1:]:
        raise ValueError('NO_UNDECLARED_ARGUMENTS')
    root = Path(__file__).resolve().parents[2]
    # Caller is responsible for replacing this witness with a fresh complete
    # census at actual group admission; this check issues no admission token.
    budget = GroupBudget(15024476160)
    for method in LANES:
        assert budget.admit_lane(method, own_allocated=TASK,
                                 pending_and_held=0) == budget.peak
        try:
            budget.admit_lane(method, own_allocated=TASK, pending_and_held=1)
        except ValueError:
            pass
        else:
            raise AssertionError('TASK_CAP_NOT_ENFORCED')
    children = []
    rows = []
    try:
        for method in LANES:
            children.append(subprocess.Popen(
                ['taskset', '-c', str(LANES[method]), sys.executable, '-B',
                 '-m', 'experiments.v2333_manual_four_cpu.check', '--child', method],
                cwd=root, env=dict(os.environ, PYTHONDONTWRITEBYTECODE='1'),
                stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=subprocess.PIPE, text=True))
        deadline = time.monotonic()+12
        for process in children:
            timeout = max(0, deadline-time.monotonic())
            if not select.select([process.stdout], [], [], timeout)[0]:
                raise TimeoutError('CPU_CHECK_READY_TIMEOUT')
            row = json.loads(process.stdout.readline())
            if row['pid'] != process.pid or process.poll() is not None:
                raise AssertionError('CHECK_CHILD_NOT_LIVE')
            rows.append(row)
        assert len({r['assigned_cpu'] for r in rows}) == 4
        for row, process in zip(rows, children):
            stat = Path('/proc', str(process.pid), 'stat').read_text()
            assert stat.split(') ', 1)[1].split()[19] == row['start_ticks']
            assert os.sched_getaffinity(process.pid) == {row['assigned_cpu']}
        for process in children:
            process.stdin.write('release\n'); process.stdin.flush()
        for process in children:
            stdout, stderr = process.communicate(timeout=5)
            if process.returncode or stdout or stderr:
                raise AssertionError((process.returncode, stdout, stderr))
        print(json.dumps(dict(scope='FOUR_CPU_OS_CHECK_ONLY',
                              budget=budget.report(), processes=rows,
                              all_four_observed_alive=True,
                              all_check_processes_exited=True,
                              actual_algorithm_starts=0, formal_tasks=0), sort_keys=True))
    finally:
        for process in children:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    process.kill(); process.wait(timeout=2)


if __name__ == '__main__':
    main()
