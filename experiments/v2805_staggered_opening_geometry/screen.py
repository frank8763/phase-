"""Run the frozen V2726 route-qualification worker with the new inputs."""
import runpy

from dispatch import GEOMETRY_SOURCE


if __name__ == "__main__":
    runpy.run_path(str(GEOMETRY_SOURCE), run_name="__main__")
