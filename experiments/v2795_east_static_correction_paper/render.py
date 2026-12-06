"""Give the original Figure 16 markers visible room at zero."""
import json
import os
import sys
from functools import partial
from unittest.mock import patch

from matplotlib.figure import Figure

from dispatch import EXP, OUT, PRIOR_PAPER, load


class MarginFigure(Figure):
    def savefig(self, fname, **kwargs):
        self.axes[0].set_xlim(left=-.18)
        return super().savefig(fname, **kwargs)


if __name__ == "__main__":
    assert os.sched_getaffinity(0) == {4}
    previous = sys.modules["dispatch"]
    source = EXP / PRIOR_PAPER.name
    try:
        sys.modules["dispatch"] = load(source / "dispatch.py", "figure16_original_config")
        figure = load(source / "render.py", "figure16_original_renderer")
    finally:
        sys.modules["dispatch"] = previous
    data = json.loads((PRIOR_PAPER / "INPUTS.json").read_text())
    with patch.object(figure.plt, "subplots", partial(figure.plt.subplots, FigureClass=MarginFigure)):
        figure.draw(data["shorter"], OUT / "drive/OFFSET_OPENINGS.svg")
