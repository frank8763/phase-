"""Register MPPI seeds and bind the original engine before construction."""

import ctypes
import hashlib

ENGINE = "_ZZN2xt6random25get_default_random_engineEvE2mt"
GUARD = "_ZGVZN2xt6random25get_default_random_engineEvE2mt"
ENGINE_BYTES = 5000
RNG_HELPER = "runs/v2034_mppi_original_rng_object/libphase_mppi_original_rng.so"
RNG_CORE_NAME = "libmppi_controller.so"


def seed_row(layout_id):
    """Reset the same layout stream at the start of each condition."""
    digest = hashlib.sha256(f"PHASE_V2852_MPPI_RNG_V1\0{layout_id}".encode()).hexdigest()
    return {"layout_id": layout_id, "derivation_sha256": digest, "seed32": int(digest[:8], 16)}


def seed_before_constructor(core, helper, registered, *, constructor_count):
    """Bind preloaded handles from the authorized CPU2 worker.

    The offline checker supplies function and address doubles via a separate
    check. This function is for the runtime integration and opens no DLL.
    """
    if constructor_count != 0 or registered != seed_row(registered["layout_id"]):
        raise ValueError("MPPI seed must be registered and precede construction")
    expected = ctypes.addressof((ctypes.c_ubyte * ENGINE_BYTES).in_dll(core, ENGINE))
    helper.phase_mppi_rng_seed.argtypes = [ctypes.c_ulonglong]
    helper.phase_mppi_rng_seed.restype = ctypes.c_int
    for name in ("phase_mppi_rng_chosen_seed", "phase_mppi_rng_engine_address", "phase_mppi_rng_seeded"):
        function = getattr(helper, name)
        function.argtypes = []
        function.restype = ctypes.c_int if name == "phase_mppi_rng_seeded" else ctypes.c_ulonglong
    if helper.phase_mppi_rng_seeded() != 0 or helper.phase_mppi_rng_seed(registered["seed32"]) != 0:
        raise RuntimeError("MPPI RNG binding did not seed the engine exactly once")
    if (helper.phase_mppi_rng_seeded() != 1
            or helper.phase_mppi_rng_chosen_seed() != registered["seed32"]
            or helper.phase_mppi_rng_engine_address() != expected):
        raise RuntimeError("MPPI RNG helper did not bind the original engine")
    return {**registered, "engine_bytes": ENGINE_BYTES, "seeded_before_constructor": True}
