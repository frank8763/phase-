"""Use the independently audited public-grid raster with the north offset inputs."""
from dispatch import EXP, load


if __name__ == "__main__":
    grid = load(EXP / "v2746_south_dynamic_paired_transfer/grid.py", "phase_v2748_shared_grid")
    grid.main()
