"""Recover a frozen source readback without changing a scientific arm."""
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
WAVE = "phase-v2606-vertical-continuation-readback-recovery"
PRIOR_CODE = EXP / "v2605_vertical_continued_native_pair"
PRIOR_RUN = RUNS / PRIOR_CODE.name
ORIGINAL_COMMIT = "1e655bafd9cb7ae080e7618482a0662c23d9f455"


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def configured(here):
    source = load(PRIOR_CODE / "dispatch.py")
    source.HERE, source.OUT, source.WAVE = here, OUT, WAVE
    return source


def bind_worker(here):
    sys.modules["dispatch"] = configured(here)


def main():
    assert (PRIOR_RUN / "QUEUE_EXIT").read_text().strip() == "1"
    once = PRIOR_RUN / "QUEUE.once"
    deadline = datetime.fromisoformat(once.read_text().strip()) + timedelta(seconds=4800)
    assert datetime.now(timezone.utc) < deadline
    assert not (PRIOR_RUN / "OWNED_CHILD").exists()
    assert not any((PRIOR_RUN / arm).exists() for arm in ("west-rpp", "west-dwa"))
    assert not (PRIOR_RUN / "SOURCE_READBACK.json").exists()
    original_console = OUT / "ORIGINAL_502.console"
    journal = subprocess.check_output(["journalctl", "--user", "-u", "phase-v2605-vertical-continued-native-pair.service",
                                       "--no-pager", "-o", "cat"])
    assert b"HTTP 502" in journal and b"git/blobs/" in journal
    with original_console.open("xb") as stream:
        stream.write(journal)

    source = configured(HERE)
    original_load = source.load
    phase_original = [PRIOR_CODE / name for name in ("PROTOCOL.md", "run.py", "dispatch.py", "audit.py")]
    phase_original += [PRIOR_RUN / "ASSIGNMENTS.json", once]

    def patch(path, name=None):
        module = original_load(path, name)
        if path != EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py":
            return module
        freeze = module.git_scope

        def retried_freeze(base, record, sources, message, output, inherited=()):
            original_api = record.transport.api

            def read_api(route, *, value=None):
                for attempt in range(4):
                    try:
                        return original_api(route, value=value)
                    except RuntimeError as error:
                        if value is not None or "/git/blobs/" not in route or attempt == 3:
                            raise
                        if not any(status in str(error) for status in ("HTTP 502", "HTTP 503", "HTTP 504")):
                            raise
                        time.sleep(2 ** attempt)

            record.transport.api = read_api
            try:
                recovered = OUT / "RECOVERED_SOURCE.json"
                with base.locks():
                    verified = record.readback(phase_original)
                    assert verified["commit"] == ORIGINAL_COMMIT
                    verified["original_deadline_utc"] = deadline.isoformat()
                    record.save(recovered, record.transport.encoded(verified))
                sources.extend((*phase_original, original_console, recovered, PRIOR_RUN / "QUEUE_EXIT"))
                freeze(base, record, sources, message, output, inherited)
            finally:
                record.transport.api = original_api

        module.git_scope = retried_freeze
        return module

    source.load = patch
    source.main()


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
