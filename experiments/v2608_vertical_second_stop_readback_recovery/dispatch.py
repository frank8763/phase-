"""Complete the original byte readback after an upstream EOF."""
from datetime import datetime, timedelta, timezone
import importlib.util
from pathlib import Path
import subprocess
import sys
import time


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
WAVE = "phase-v2608-vertical-second-stop-readback-recovery"
PRIOR_CODE = EXP / "v2607_vertical_second_stop_goal_screen"
PRIOR_RUN = RUNS / PRIOR_CODE.name
COMMIT = "d5b4edcad383c8cabbb79ac7ac00bf436d88297b"


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


registered = load(PRIOR_CODE / "dispatch.py")
ORIGINAL = registered.ORIGINAL


def configured():
    scope = registered.configured()
    scope.HERE, scope.OUT, scope.WAVE = HERE, OUT, WAVE
    return scope


def bind_worker():
    sys.modules["dispatch"] = configured()


def main():
    once = PRIOR_RUN / "QUEUE.once"
    assert (PRIOR_RUN / "QUEUE_EXIT").read_text().strip() == "1"
    assert not (PRIOR_RUN / "OWNED_CHILD").exists() and not (PRIOR_RUN / "SOURCE_READBACK.json").exists()
    deadline = datetime.fromisoformat(once.read_text().strip()) + timedelta(seconds=2400)
    assert datetime.now(timezone.utc) < deadline
    log = OUT / "ORIGINAL_READBACK_EOF.console"
    journal = subprocess.check_output(["journalctl", "--user", "-u", "phase-v2607-vertical-second-stop-goal-screen.service",
                                       "--no-pager", "-o", "cat"])
    assert b"EOF" in journal and b"git/blobs/" in journal
    with log.open("xb") as stream:
        stream.write(journal)
    scope = configured()
    original_load = scope.load
    original_files = [PRIOR_CODE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py")]
    original_files.extend((ORIGINAL / "dispatch.py", ORIGINAL / "run.py", once))

    def patch(path, name=None):
        module = original_load(path, name)
        if path != EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py":
            return module
        freeze = module.git_scope

        def recover(base, record, sources, message, output, inherited=()):
            original_api = record.transport.api

            def read_api(route, *, value=None):
                for attempt in range(4):
                    try:
                        return original_api(route, value=value)
                    except RuntimeError as error:
                        if value is not None or "/git/blobs/" not in route or attempt == 3:
                            raise
                        if not any(status in str(error) for status in ("HTTP 502", "HTTP 503", "HTTP 504", "EOF")):
                            raise
                        time.sleep(2 ** attempt)

            record.transport.api = read_api
            try:
                proof = OUT / "RECOVERED_SOURCE.json"
                with base.locks():
                    verified = record.readback(original_files)
                    assert verified["commit"] == COMMIT
                    verified["original_deadline_utc"] = deadline.isoformat()
                    record.save(proof, record.transport.encoded(verified))
                summary = registered.PARENT / "SUMMARY/drive/RESULT.json"
                receipt = RUNS / f"{registered.PARENT_TAG}-summary-20261206-transport/REMOTE_CLOSURE.json"
                binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
                binder.bound_git(base, summary, receipt)
                freeze(base, record, [*sources, *original_files, summary, receipt, proof, log, PRIOR_RUN / "QUEUE_EXIT"],
                       message, output, inherited)
            finally:
                record.transport.api = original_api

        module.git_scope = recover
        return module

    scope.load = patch
    scope.main()


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
