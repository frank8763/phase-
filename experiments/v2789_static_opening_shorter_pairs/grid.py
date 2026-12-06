"""Use the exact existing four public grid files from V2787."""
from dispatch import LAYOUTS, PRIOR


def verified_grids(_owner=None):
    return [PRIOR / "grid.console", *(PRIOR / case / "grid/drive/PUBLIC_STATIC_GRID.json" for case in LAYOUTS)]
