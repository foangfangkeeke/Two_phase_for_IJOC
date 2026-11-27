"""Redraw the traversal-to-link schematic from Section 3 of the manuscript.

The three event pairs and their shared physical link come from
physical_service_mapping.py in commit 61a9ff4.
"""

import argparse
from pathlib import Path

import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, Rectangle


WIDTH, HEIGHT = 397.8, 172  # PostScript points at 0.85 of the manuscript text width
TEXT = "#161616"
INK = "#202a35"
ASSOCIATION = "#4c535a"


def draw_figure():
    fig = plt.figure(figsize=(WIDTH / 72, HEIGHT / 72))
    ax = fig.add_axes((0, 0, 1, 1), xlim=(0, WIDTH), ylim=(HEIGHT, 0))
    ax.axis("off")

    left_visit, right_visit = 148, 340
    midpoint = (left_visit + right_visit) / 2
    label_offset = 8.5
    traversals = (
        (39, "Bus 1, traversal 1"),
        (69, "Bus 1, traversal 2"),
        (99, "Bus 2, traversal 1"),
    )
    physical = 135

    def label(x, y, value, *, size=9.5, align="center", bold=False):
        ax.text(x, y, value, color=TEXT, fontsize=size, ha=align, va="center",
                fontweight="bold" if bold else "normal", zorder=5)

    def directed_link(y, *, physical_link=False):
        side = 9 if physical_link else 7.6
        weight = 1.5 if physical_link else .95
        head = 9 if physical_link else 7.5
        for x in (left_visit, right_visit):
            ax.add_patch(Rectangle((x - side / 2, y - side / 2), side, side,
                                   facecolor=INK if physical_link else "white",
                                   edgecolor=INK, linewidth=.95, zorder=4))
        ax.add_patch(FancyArrowPatch((left_visit + side / 2 + 2, y),
                                     (right_visit - side / 2 - 2, y),
                                     arrowstyle="-|>", mutation_scale=head,
                                     linewidth=weight, color=INK, shrinkA=0, shrinkB=0,
                                     zorder=3))

    label(12, 14, "Service network", size=10.5, align="left", bold=True)
    label(midpoint, 14, r"$i^\prime_k, j^\prime_k \in \mathcal{V},\quad a_k \in \mathcal{A}$")
    label(12, physical, "Physical network", size=10.5, align="left", bold=True)

    # The open visit markers and filled station marker interrupt each dashed column.
    first_y = traversals[0][0]
    for x in (left_visit, right_visit):
        ax.plot((x, x), (first_y, physical), color=ASSOCIATION, linewidth=1.05,
                linestyle=(0, (3.3, 2.5)), zorder=1)

    for k, (y, bus) in enumerate(traversals, start=1):
        label(12, y, bus, align="left")
        directed_link(y)
        label(left_visit - label_offset, y, rf"$i^\prime_{{{k}}}$", size=10, align="right")
        label(midpoint, y - 8.5, rf"$a_{{{k}}}$", size=10)
        label(right_visit + label_offset, y, rf"$j^\prime_{{{k}}}$", size=10, align="left")

    directed_link(physical, physical_link=True)
    label(left_visit - label_offset, physical, r"$i$", size=10.5, align="right")
    label(midpoint, physical - 9.5, r"$l=(i,j) \in \mathcal{L}$", size=10.5)
    label(right_visit + label_offset, physical, r"$j$", size=10.5, align="left")
    label(midpoint, 159, r"$s(i^\prime_k)=i,\quad s(j^\prime_k)=j,\quad"
                         r"\ell(a_k)=l\quad (k=1,2,3)$")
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
        "mathtext.cal": "cmsy10",
        "mathtext.fallback": "stix",
        "pdf.fonttype": 42,
        "figure.facecolor": "white",
    }
    with mpl.rc_context(settings):
        fig = draw_figure()
        fig.savefig(args.output, metadata={
            "Title": "Mapping from service-network traversal events to a physical link",
            "Subject": (
                "Three traversal events, two by bus 1 and one by bus 2, map to one directed "
                "physical link. Vertical dashed lines connect the origin and destination visits "
                "of each traversal to their respective physical stations."
            ),
            "CreationDate": None,
        })
        plt.close(fig)


if __name__ == "__main__":
    main()
