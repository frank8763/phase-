"""Use the verified measured-tape actor geometry evaluator."""
import runpy

from dispatch import GEOMETRY_SOURCE


if __name__ == "__main__":
    runpy.run_path(str(GEOMETRY_SOURCE), run_name="__main__")
