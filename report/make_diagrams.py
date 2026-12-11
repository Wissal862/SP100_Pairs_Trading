"""Draw the data-independent methodology diagram used in the report (cohort timeline).

    python report/make_diagrams.py   -> report/figures/fig0_cohort_timeline.png
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

BLUE, ORANGE, INK, INK2 = "#257de0", "#f47230", "#191919", "#666666"
OUT = Path(__file__).resolve().parent / "figures"


def main():
    OUT.mkdir(exist_ok=True)
    fig, ax = plt.subplots(figsize=(9, 2.9))
    # three consecutive cohorts; x in months from Jan 2005
    cohorts = [("2006H1", 0), ("2006H2", 6), ("2007H1", 12)]
    for row, (label, start) in enumerate(cohorts):
        y = 2 - row
        ax.add_patch(FancyBboxPatch((start, y - 0.3), 12, 0.6, boxstyle="round,pad=0,rounding_size=0.15",
                                    fc=BLUE, ec="white", alpha=0.85))
        ax.add_patch(FancyBboxPatch((start + 12, y - 0.3), 6, 0.6, boxstyle="round,pad=0,rounding_size=0.15",
                                    fc=ORANGE, ec="white"))
        ax.text(start + 6, y, "formation: 12 months\n(EG test, hedge ratio, sigma)", ha="center",
                va="center", fontsize=7.5, color="white")
        ax.text(start + 15, y, "trading:\n6 months", ha="center", va="center", fontsize=7.5, color="white")
        ax.text(start - 0.4, y, label, ha="right", va="center", fontsize=9, color=INK)
        ax.plot([start + 12, start + 12], [y - 0.42, y + 0.42], color=INK, lw=1.2)
    ax.annotate("ranking date: universe, GICS and\npairs fixed; parameters frozen", xy=(12, 2.42),
                xytext=(19.5, 2.55), fontsize=8, color=INK, arrowprops=dict(arrowstyle="-", color=INK2))
    ticks = list(range(0, 31, 6))
    ax.set_xticks(ticks)
    ax.set_xticklabels(["Jan 2005", "Jul 2005", "Jan 2006", "Jul 2006", "Jan 2007", "Jul 2007"],
                       fontsize=8, color=INK2)
    ax.set_xlim(-5, 31)
    ax.set_ylim(-0.6, 2.9)
    ax.set_yticks([])
    for s in ["top", "right", "left"]:
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(INK2)
    ax.set_title("Walk-forward design: 40 self-contained cohorts (first three shown)", loc="left",
                 fontsize=10, color=INK)
    fig.savefig(OUT / "fig0_cohort_timeline.png", dpi=200, bbox_inches="tight")
    print(f"saved {OUT / 'fig0_cohort_timeline.png'}")


if __name__ == "__main__":
    main()
