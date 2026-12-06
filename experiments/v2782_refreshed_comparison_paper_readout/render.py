"""Use the verified trace and matched-admission renderer on the south tapes."""
from dispatch import EXP, load


if __name__ == "__main__":
    renderer = load(EXP / "v2776_west_and_south_paper_readout/render.py")
    renderer.main()
