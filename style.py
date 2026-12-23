"""Shared chart style and small output helpers."""
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation, PillowWriter

BLUE, ORANGE, AQUA, YELLOW = "#257de0", "#f47230", "#00b894", "#f2a600"
NOTE = "Simulated data"
CRITICAL, MUTED, INK, SECONDARY = "#dc3c3d", "#c2c2c2", "#191919", "#666666"
ROOT = Path(__file__).resolve().parent
ASSETS, RESULTS = ROOT / "assets", ROOT / "results"
ASSETS.mkdir(exist_ok=True)
RESULTS.mkdir(exist_ok=True)

plt.rcParams.update({
    "figure.dpi": 130, "font.family": ["Segoe UI", "DejaVu Sans"], "font.size": 10,
    "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": MUTED,
    "axes.labelcolor": SECONDARY, "xtick.color": SECONDARY, "ytick.color": SECONDARY,
    "axes.titlesize": 12, "axes.titleweight": "bold", "axes.titlelocation": "left",
    "axes.titlepad": 12, "axes.grid": True, "grid.color": "#e7e7e7", "grid.linewidth": 0.8,
    "axes.axisbelow": True, "legend.frameon": False, "lines.linewidth": 2,
})


def note(fig, y=.005):
    fig.text(.995, y, NOTE, ha="right", va="bottom", fontsize=7.5, color=SECONDARY)


def save(fig, name):
    fig.tight_layout()
    note(fig, -.03)
    fig.savefig(ASSETS / name, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def save_gif(fig, update, frames, name="demo.gif", fps=8):
    note(fig)
    anim = FuncAnimation(fig, update, frames=frames, blit=False)
    anim.save(ASSETS / name, writer=PillowWriter(fps=fps), dpi=90)
    plt.close(fig)


def save_metrics(metrics):
    clean = {k: (v.item() if hasattr(v, "item") else v) for k, v in metrics.items()}
    (RESULTS / "metrics.json").write_text(json.dumps(clean, indent=2), encoding="utf-8")
    print(json.dumps(clean, indent=2))
