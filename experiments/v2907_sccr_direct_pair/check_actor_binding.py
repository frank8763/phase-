"""Check both frozen actor bindings without constructing an inference model."""

from contextlib import nullcontext
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace
from zipfile import ZipFile

import numpy as np

from experiments.v2907_sccr_direct_pair import actor_binding as binding


ROOT = binding.ROOT
COMPONENTS = (binding.ENVIRONMENT, ROOT / "runs/v2176_sccr_common_plant_component")


def check_sources():
    freeze = [path / "SOURCE_FREEZE.json" for path in COMPONENTS]
    remote = [path / "CURRENT_SOURCE_REMOTE_RECOVERY.json" for path in COMPONENTS]
    software = binding.ENVIRONMENT / "SOFTWARE_PROOF.json"
    files = {}
    for record, closure in zip(freeze, remote, strict=True):
        assert json.loads(closure.read_bytes())["all_frozen_members_remote_chain_covered"]
        files.update(json.loads(record.read_bytes())["files"])
    archive_specs = json.loads(software.read_bytes())
    assert archive_specs["passed"]
    for row in archive_specs["weights"].values():
        name, digest = row["path"], row["sha256"]
        path = ROOT / name
        assert binding.hash_file(path) == digest and files.get(name, digest) == digest
        files[name] = digest
        with ZipFile(path) as archive:
            data = json.loads(archive.read("data"))
            assert data["policy_kwargs"] == {"net_arch": [256, 256], "use_sde": False}
            assert data["use_sde"] is False and "policy.pth" in archive.namelist()
    return files, [*freeze, *remote, software]


def must_refuse(operation):
    try:
        operation()
    except ValueError as error:
        assert "requires the isolated Phase CPU2 arm" in str(error)
    else:
        raise AssertionError("A CPU0 check admitted real weight loading")


def check_software_limit(actor_type, dimension):
    # Skip construction and supply software arithmetic. No Torch module is imported.
    actor = object.__new__(actor_type)
    actor.dimension, actor.calls, actor.returns = dimension, 0, 0
    actor.seen, actor.poisoned, actor.inflight = set(), False, False
    result = np.array([.25, -.5], dtype=np.float32)
    actor.torch = SimpleNamespace(inference_mode=nullcontext, from_numpy=lambda values: values)
    actor.actor = lambda values: SimpleNamespace(cpu=lambda: SimpleNamespace(numpy=result.copy))
    features = np.zeros(dimension, dtype=np.float32)
    for tick in range(0, 25, 5):
        assert np.array_equal(actor.predict_component(features, receipt_id=str(tick)), result)
        if tick == 0:
            try:
                actor.predict_component(features, receipt_id="0")
            except AssertionError as error:
                assert "SCCR_ACTOR_DUPLICATE_POISON_OR_COUNT" in str(error)
            else:
                raise AssertionError("A repeated policy receipt was accepted")
    assert actor.calls == actor.returns == 5 and not actor.poisoned and not actor.inflight
    try:
        actor.predict_component(features, receipt_id="25")
    except AssertionError as error:
        assert "SCCR_ACTOR_DUPLICATE_POISON_OR_COUNT" in str(error)
    else:
        raise AssertionError("The explicit call limit was exceeded")


def main():
    assert os.sched_getaffinity(0) == {0} and "torch" not in sys.modules
    files, receipts = check_sources()

    def no_authority():
        raise AssertionError("Offline checks have no vehicle arm authority")

    actor = binding.bind_frozen_actor(files, no_authority, forward_limit=5)
    prior_meta_path = sys.meta_path[:]
    with binding.pinned_actor_imports(files) as guard:
        assert sys.meta_path[0] is guard and len(guard.pins) > 5000
        for dimension in (107, 186):
            must_refuse(lambda: actor(dimension))
            check_software_limit(actor, dimension)
    assert "torch" not in sys.modules and sys.meta_path == prior_meta_path
    sources = [Path(__file__).resolve(), Path(binding.__file__).resolve(), binding.ACTOR, binding.POLICY]
    dependency_names = [str((binding.ENVIRONMENT / name).relative_to(ROOT)) for name in binding.ENVIRONMENT_RECEIPTS]
    print(json.dumps({
        "status": "FROZEN_SCCR_ACTOR_BINDING_VERIFIED_OFFLINE",
        "weights_sha256": {name: value for name, value in files.items()
                           if name.endswith(("55k_confirmed.zip", "stage_b_325000_steps.zip"))},
        "dependency_receipt_sha256": {name: files[name] for name in dependency_names},
        "source_and_prior_receipt_sha256": {str(path.relative_to(ROOT)): binding.hash_file(path)
                                             for path in (*sources, *receipts)},
        "offline_cpu_loading_refused_for_both_actors": True,
        "software_receipt_handling_checked": [107, 186],
        "network_constructions": 0,
        "weight_deserializations": 0,
        "inference_calls": 0,
        "online_v2907_qualification": False,
    }, indent=2))


if __name__ == "__main__":
    main()
