"""Reuse the verified measured-distance and clearance plot for the east state."""
import runpy

from dispatch import FIGURE_SOURCE


if __name__ == "__main__":
    runpy.run_path(str(FIGURE_SOURCE), run_name="__main__")
