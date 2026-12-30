"""Phase 1: contact sheets of the composite previews, one per glacier and view."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

D = Path(__file__).resolve().parents[1] / "outputs" / "p1_previews"
for g in ("baltoro", "biafo"):
    for v in ("terminus", "full"):
        fig, ax = plt.subplots(2, 3, figsize=(18, 12 if v == "terminus" or g == "biafo" else 9))
        for a in ax.flat:
            a.axis("off")
        for a, y in zip(ax.flat, (1991, 2000, 2010, 2020, 2026)):
            a.imshow(plt.imread(D / f"{g}_{y}_{v}.jpg"))
            a.set_title(f"{g.title()} {y} {v}", fontsize=14)
        ax.flat[5].text(0, .5, "SWIR1 / NIR / red\nblue-cyan: snow and clean ice\nbrown-grey: rock and debris\n"
                        "green: plants\nmagenta: no clear data\nyellow: RGI 7.0 outline\n(automatic, not hand-checked)", fontsize=16)
        fig.tight_layout()
        fig.savefig(D / f"sheet_{g}_{v}.jpg", dpi=85)
        plt.close(fig)
