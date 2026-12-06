"""Check the original MPPI binding on real paths without running a model."""
import importlib.util
import sys
from types import SimpleNamespace


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def preflight(config, base, inherited):
    entry = load(config.EXP / "v2766_refreshed_north_five_arm/run.py", "mppi_path_regression")
    root = config.ROOT_TICKS[config.old.PHASE]
    saved = base.read(config.SCREEN / "drive/METHOD_SCREEN.json")
    replies = base.read(config.old.BOUND_REPLIES)["replies"]
    expected = saved["methods"]["MPPI"]
    assert len(replies) == 1 and expected["selected"]["motion_native"] == 800
    brake = saved["standalone_brakes"][expected["forecast"]]
    packet = {"sha": saved["observation_sha256"]}
    route = {"cursor": saved["route_cursor"]}
    vehicle = SimpleNamespace(count=root)

    def require_saved_reply(query, method, plant):
        assert method == "MPPI" and query(plant, packet, route) == replies[0]
        return (expected["selected"],), expected["candidate_classification"], expected["reason"]

    def unexpected_live_call(*_):
        raise AssertionError("The departure must use the archived native reply")

    static = SimpleNamespace(live_query=lambda: unexpected_live_call)
    capture = SimpleNamespace(identity=lambda packet: packet["sha"], select=require_saved_reply)
    worker = SimpleNamespace(committed=SimpleNamespace(zero_proof=lambda: (brake, None)))
    solver = config.EXP / "v2281_strong_common_comparison"
    environment = (SimpleNamespace(OLD=solver),)
    entry.modules = lambda: (static, capture, worker, environment)
    sys.path.insert(1, str(solver))
    try:
        entry.checked_modules("MPPI", config.old.PHASE, base, inherited)
        assert capture.select(static.live_query(), "MPPI", vehicle)[0][0] == expected["selected"]
        assert worker.committed.zero_proof()[0] == brake
    finally:
        sys.path.remove(str(solver))
