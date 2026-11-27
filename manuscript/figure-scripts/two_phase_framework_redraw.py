"""Draw the TPILS flow at the manuscript text width.

The flow follows Section 4 and two_phase_framework.py from commit 61a9ff4.
"""

import argparse
from pathlib import Path

import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, Rectangle
from matplotlib.path import Path as ArrowPath


WIDTH, HEIGHT = 468, 239  # PostScript points
TEXT = "#161616"
INK = "#202a35"
CUT = "#4c535a"
CUT_DASHES = (0, (3.2, 2.2))
MASTER_FILL = "#f0f3f5"


def draw_figure():
    fig = plt.figure(figsize=(WIDTH / 72, HEIGHT / 72))
    ax = fig.add_axes((0, 0, 1, 1), xlim=(0, WIDTH), ylim=(HEIGHT, 0))
    ax.axis("off")

    left, right, box_width = 32, 270, 166
    route_center, scenario_center = left + box_width / 2, right + box_width / 2
    route_edge, scenario_edge = left + box_width, right + box_width
    master_top, master_bottom, master_center = 44, 82, 63
    evaluation_top, evaluation_bottom, evaluation_center = 118, 166, 142
    exact_top, exact_bottom, exact_center = 194, 230, 212

    def label(x, y, value, *, size=9.5, align="center", bold=False):
        ax.text(x, y, value, color=TEXT, fontsize=size, ha=align, va="center",
                fontweight="bold" if bold else "normal", zorder=4)

    def box(x, top, bottom, *, fill="white"):
        ax.add_patch(Rectangle((x, top), box_width, bottom - top, facecolor=fill,
                               edgecolor=INK, linewidth=.85, zorder=2))

    def arrow(points, *, color=INK, weight=.95, style="solid"):
        ax.add_patch(FancyArrowPatch(path=ArrowPath(points), arrowstyle="-|>",
                                    mutation_scale=8, color=color, linewidth=weight,
                                    linestyle=style, zorder=1))

    label(left, 14, "Phase 1", size=11.5, bold=True, align="left")
    label(left, 28, "Drop shared plug-in capacity constraints", size=9.7, align="left")
    label(right, 14, "Phase 2", size=11.5, bold=True, align="left")
    label(right, 28, "Restore shared plug-in capacity constraints", size=9.7, align="left")

    box(left, master_top, master_bottom, fill=MASTER_FILL)
    label(route_center, 55, "Restricted master", size=10.3, bold=True)
    label(route_center, 71, r"$w,\ z_\omega,\ \widehat{\theta}_{\omega,r}$", size=10.2)

    box(right, master_top, master_bottom, fill=MASTER_FILL)
    label(scenario_center, 55, "Extended master", size=10.3, bold=True)
    label(scenario_center, 71,
          r"$w,\ z_\omega,\ \theta_\omega,\ \widehat{\theta}_{\omega,r}$", size=10.2)

    handoff_center = (route_edge + right) / 2
    arrow(((route_edge + 1, master_center), (right - 1, master_center)), weight=1.3)
    label(handoff_center, 51, "Route-level cuts", size=9.3)
    label(handoff_center, 75, r"$LB^R$", size=10.1)

    for x in (route_center, scenario_center):
        arrow(((x, master_bottom), (x, evaluation_top - 1)))
    label(route_center + 7, 99, r"Fix $w,z_\omega$", align="left")
    label(scenario_center - 7, 99, r"Fix $w,z_\omega$", align="right")

    box(left, evaluation_top, evaluation_bottom)
    label(route_center, 130, r"Independent route LPs for each $\omega$", size=10, bold=True)
    label(route_center, 145, r"$\widehat{Q}_{\omega,1},\ \widehat{Q}_{\omega,2},\ \ldots$",
          size=10.3)
    label(route_center, 158, r"Charging and energy variables $y_{\omega,r}$", size=9.3)
    label(route_center, 179, r"Occupancy variables $x$ eliminated", size=9.3)

    box(right, evaluation_top, evaluation_bottom)
    label(scenario_center, 130, r"Scenario LP (RSP) for each $\omega$", size=10.3, bold=True)
    label(scenario_center, 145,
          r"$Q_\omega^{\mathrm{LP}}\qquad 0\leq x_\omega\leq 1,\ y_\omega$", size=10.3)
    label(scenario_center, 158, "Return to master if any RSP is infeasible", size=9.1)

    arrow(((scenario_center, evaluation_bottom), (scenario_center, exact_top - 1)))
    label(scenario_center + 7, 179, "All RSPs feasible", size=9.3, align="left")

    box(right, exact_top, exact_bottom)
    label(scenario_center, 204, r"Exact scenario MILP for each $\omega$", size=10.3, bold=True)
    label(scenario_center, 220,
          r"$Q_\omega\qquad x_\omega\in\{0,1\},\ y_\omega$", size=10.3)

    # Both Phase 2 evaluations can send cuts back to the extended master.
    route_return, scenario_return = 15, 453
    arrow(((left, evaluation_center), (route_return, evaluation_center),
           (route_return, master_center), (left - 1, master_center)),
          color=CUT, style=CUT_DASHES)
    arrow(((scenario_edge, exact_center), (scenario_return, exact_center),
           (scenario_return, master_center), (scenario_edge + 1, master_center)),
          color=CUT, style=CUT_DASHES)
    ax.plot((scenario_edge, scenario_return), (evaluation_center, evaluation_center),
            color=CUT, linewidth=.95, linestyle=CUT_DASHES, zorder=1)
    label(route_return + 7, 99, "Route cuts", size=9.3, align="left")
    label(scenario_return - 7, 99, "Scenario cuts", size=9.3, align="right")

    return fig


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=Path(__file__).with_suffix('.pdf'))
    args = parser.parse_args()
    settings = {
        "font.family": "Times New Roman",
        "mathtext.fontset": "custom",
        "mathtext.rm": "Times New Roman",
        "mathtext.it": "Times New Roman:italic",
        "mathtext.bf": "Times New Roman:bold",
        "mathtext.fallback": "stix",
        "pdf.fonttype": 42,
        "figure.facecolor": "white",
    }
    with mpl.rc_context(settings):
        fig = draw_figure()
        fig.savefig(args.output, metadata={
            "Title": "Two-phase solution framework for TPILS",
            "Subject": (
                "Phase 1 solves independent route LPs after dropping shared plug-in capacity constraints. "
                "The extended Phase 2 master retains the route-level cuts from Phase 1. "
                "The Phase 1 lower bound initializes the Phase 2 global lower bound. "
                "Phase 2 solves all scenario LP relaxations before solving exact scenario "
                "subproblems, which are evaluated only if every relaxation is feasible."
            ),
            "CreationDate": None,
        })
        plt.close(fig)


if __name__ == "__main__":
    main()
