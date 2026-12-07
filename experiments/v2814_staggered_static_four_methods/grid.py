"""Rasterize each of the four registered static maps on CPU4."""
import runpy

import dispatch


if __name__ == "__main__":
    for layout in dispatch.LAYOUTS:
        dispatch.bind_case(layout)
        runpy.run_path(str(dispatch.ORIGINAL / "grid.py"), run_name="__main__")
