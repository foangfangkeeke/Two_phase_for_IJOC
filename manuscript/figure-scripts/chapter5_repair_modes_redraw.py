"""Redraw the C3 Phase 2 comparison from the published solver logs.

The source directory mirrors the paths at cd6bcbdddc35f7947f7d375d8bada697a2d28af5.
"""

import argparse
from bisect import bisect_right
from dataclasses import dataclass
import math
from pathlib import Path
import statistics
import sys

import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from matplotlib.ticker import StrMethodFormatter
import numpy as np


WIDTH, HEIGHT = 458.64, 336  # PostScript points at 0.98 of the manuscript text width.
INK = "#202528"
GRID = "#e5e7e9"
TPILS = "#5c6369"
R_TPILS = "#235e83"
UB_STYLE = (0, (4.6, 2.6))
MIN_LB_GAIN = 1.0
LABEL_BACKGROUND = {"facecolor": "white", "edgecolor": "none", "pad": 0.6}
COMPONENTS = (
    ("Master", "master_ms", "#737c84"),
    ("RSP", "rsp_ms", "#cddfec"),
    ("Exact / UB checks", "subproblem_ms", "#a0aab3"),
    ("Repair", "repair_ms", R_TPILS),
)


@dataclass
class Run:
    status: str
    end_time: float
    lb: list[tuple[float, float]]
    ub: list[tuple[float, float]]
    incumbent_count: int
    components: np.ndarray


def read_run(source, path):
    switch, _, evaluations, final = source.read_log(path)
    masters = source.master_returns(path)
    start = source.seconds(switch)
    end = source.seconds(final) - start
    master_times = source.reconstructed_master_times(
        evaluations, masters, start, final, ("rsp_ms", "subproblem_ms", "repair_ms"),
    )
    lb = [(0.0, float(switch["LB"]))]
    lb.extend((time, float(master["bound"]))
              for time, master in zip(master_times, masters, strict=True))
    if end > lb[-1][0] + 1e-6:
        lb.append((end, float(final["LB"])))

    ub = []
    best = math.inf
    for evaluation in evaluations:
        value = float(evaluation["UB"])
        if math.isfinite(value) and value < best - 1e-6:
            best = value
            ub.append((source.seconds(evaluation) - start, value))
    incumbent_count = len(ub)
    if ub and end > ub[-1][0] + 1e-6:
        ub.append((end, float(final["UB"])))

    records = source.component_records(evaluations, masters)
    components = np.array([
        [float(row[field]) for _, field, _ in COMPONENTS] for row in records
    ]) / 1000
    return Run(final["status"], end, lb, ub, incumbent_count, components)


def plot_bounds(ax, tpils, repair):
    for run, color, width, label, layer in (
        (tpils, TPILS, 1.15, "TPILS LB", 3),
        (repair, R_TPILS, 1.30, "R-TPILS LB", 4),
    ):
        times, returned_bounds = np.asarray(run.lb).T
        global_bounds = np.maximum.accumulate(returned_bounds)
        ax.step(times, global_bounds, where="post", color=color, lw=width, label=label, zorder=layer)
    ax.step(*zip(*repair.ub), where="post", color=R_TPILS, lw=1.20, ls=UB_STYLE,
            label="R-TPILS UB", marker="o", markevery=list(range(repair.incumbent_count)),
            ms=4.0, mec=R_TPILS, mfc="white", mew=0.75, zorder=4)


def note(ax, label, point, offset, *, color=INK, align="left", valign="bottom"):
    ax.annotate(label, xy=point, xytext=offset, textcoords="offset points", ha=align,
                va=valign, multialignment=align, fontsize=8.3, color=color, zorder=6,
                bbox=LABEL_BACKGROUND,
                arrowprops={"arrowstyle": "-", "color": color, "lw": 0.55,
                            "shrinkA": 1.8, "shrinkB": 1.2,
                            "relpos": (1 if align == "right" else 0, 1 if offset[1] < 0 else 0)})


def plot_changes(ax, tpils, repair, *, box_width=0.33, median_size=7.6):
    colors = (TPILS, R_TPILS)
    boxes = ax.boxplot(
        (tpils, repair), orientation="horizontal", widths=box_width, whis=(0, 100),
        patch_artist=True, showfliers=False,
        boxprops={"linewidth": 0.72}, whiskerprops={"linewidth": 0.68},
        capprops={"linewidth": 0.68}, medianprops={"linewidth": 1.0},
    )
    fills = ("#ececec", "#e7f0f6")
    for index, (color, fill, values) in enumerate(zip(colors, fills, (tpils, repair), strict=True)):
        boxes["boxes"][index].set(facecolor=fill, edgecolor=color)
        boxes["medians"][index].set(color=color)
        ends = slice(2 * index, 2 * index + 2)
        for line in boxes["whiskers"][ends] + boxes["caps"][ends]:
            line.set_color(color)
        median = statistics.median(values)
        ax.text(median, index + 1.23, f"Median {median:g}", ha="center", va="bottom",
                fontsize=median_size, color=color)
    ax.set(xlim=(0, 42), ylim=(0.53, 2.55), xticks=(0, 20, 40),
           yticks=(1, 2), yticklabels=("TPILS", "R-TPILS"))
    ax.spines["left"].set_visible(False)
    ax.tick_params(axis="both", labelsize=7.6, pad=2, length=2)
    ax.tick_params(axis="y", length=0)
    ax.set_xlabel("Changed decisions", fontsize=7.8, labelpad=1)
    ax.grid(axis="x", linewidth=0.45, color=GRID)


def plot_components(ax, run):
    iters = np.arange(1, len(run.components) + 1)
    bottom = np.zeros(len(iters))
    for values, (_, _, color) in zip(run.components.T, COMPONENTS, strict=True):
        ax.bar(iters, values, width=0.66, bottom=bottom, color=color, zorder=3)
        bottom += values
    ax.set(xlim=(0.48, iters[-1] + 0.52), ylim=(0, 420),
           xticks=(1, 4, 7, 10, 13, 16, 19), yticks=(0, 100, 200, 300, 400))
    ax.set_xticks(iters, minor=True)
    ax.tick_params(axis="x", which="minor", length=1.7, width=0.45)
    note(ax, f"{bottom[-1]:.2f} s\nMaster only", (iters[-1], bottom[-1]),
         (0, 22), align="right")


def style_panel(ax, title):
    ax.set_title(title, loc="left", pad=6)
    ax.set_axisbelow(True)
    ax.grid(axis="y", color=GRID, linewidth=0.55)
    ax.yaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))


def mark_lb_improvements(lines):
    for line, marker, size, width in zip(
        lines, ("x", "o"), (3.5, 3.3), (0.82, 0.92), strict=True,
    ):
        gains = np.diff(line.get_ydata())
        line.set_markevery((np.flatnonzero(gains >= MIN_LB_GAIN) + 1).tolist())
        line.set_linewidth(width)
        line.set_marker(marker)
        line.set_markersize(size)
        line.set_markerfacecolor("white")
        line.set_markeredgecolor(line.get_color())
        line.set_markeredgewidth(0.66)


def annotate_bounds(bounds, repair):
    first = repair.ub[0]
    note(bounds, f"First UB ({first[0]:.0f} s)", first, (8, 4), color=R_TPILS)
    tpils_curve, repair_curve = [line.get_xydata() for line in bounds.lines[:2]]
    tpils_index = bisect_right(tpils_curve[:, 0], repair.end_time) - 1
    relative_gain = 100 * (repair_curve[-1, 1] / tpils_curve[tpils_index, 1] - 1)
    note(bounds, f"{relative_gain:.3f}% higher LB\nat R-TPILS termination", repair_curve[-1],
         (10, 12), color=R_TPILS)
    note(bounds, "TPILS time limit (no incumbent)", tpils_curve[-1],
         (0, -6), color=TPILS, align="right", valign="top")


def draw(tpils, repair, changes, *, bounds_only=False):
    height = 210 if bounds_only else HEIGHT
    shift = HEIGHT - height
    fig = plt.figure(figsize=(WIDTH / 72, height / 72))
    bounds = fig.add_axes((56 / WIDTH, (176 - shift) / height, 391 / WIDTH, 124 / height))
    style_panel(bounds, "(a) Bounds on R28-S5-F50-C3")
    plot_bounds(bounds, tpils, repair)
    if bounds_only:
        mark_lb_improvements(bounds.lines[:2])
        fig.text(
            56 / WIDTH, 10 / height,
            f"LB markers indicate improvements of at least {MIN_LB_GAIN:g} over the previous best bound.",
            ha="left", va="center", fontsize=8.5,
        )
    bounds.set(xlim=(-90, 7190), ylim=(17355, 19130), xticks=range(0, 7001, 1000),
               yticks=(17500, 18000, 18500, 19000))
    bounds.xaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))
    inset = bounds.inset_axes((0.58, 0.60, 0.39, 0.28))
    plot_changes(inset, *changes)
    inset.set_title("Master-solution changes", fontsize=8.4, weight="normal", pad=3,
                    bbox=LABEL_BACKGROUND)
    annotate_bounds(bounds, repair)

    label = {"fontsize": 9.7, "ha": "center", "va": "center"}
    fig.text(10 / WIDTH, (238 - shift) / height, "Objective value", rotation=90, **label)
    fig.text(251.5 / WIDTH, (151 - shift) / height, "Phase 2 wall-clock time (s)", **label)

    bound_handles, _ = bounds.get_legend_handles_labels()
    legends = [(bound_handles, 327 - shift, 2.65)]
    if not bounds_only:
        times = fig.add_axes((56 / WIDTH, 44 / height, 391 / WIDTH, 80 / height))
        style_panel(times, "(b) R-TPILS component times")
        plot_components(times, repair)
        fig.text(10 / WIDTH, 84 / height, "Recorded time (s)", rotation=90, **label)
        fig.text(251.5 / WIDTH, 22 / height, "Phase 2 iteration", **label)
        parts = [Patch(facecolor=color, label=name) for name, _, color in COMPONENTS]
        legends.append((parts, 7.5, 1.38))

    for handles, y, handlelength in legends:
        fig.legend(handles=handles, ncols=len(handles), loc="center",
                   bbox_to_anchor=(251.5 / WIDTH, y / height),
                   fontsize=8.8, frameon=False, columnspacing=1.55, handlelength=handlelength,
                   handletextpad=0.55, borderpad=0)
    return fig


def draw_zoom_and_changes(tpils, repair, changes):
    height = 238
    fig = plt.figure(figsize=(WIDTH / 72, height / 72))
    bounds = fig.add_axes((53 / WIDTH, 45 / height, 253 / WIDTH, 155 / height))
    distribution = fig.add_axes((343 / WIDTH, 45 / height, 104 / WIDTH, 155 / height))
    style_panel(bounds, "(a) Bounds on R28-S5-F50-C3")
    plot_bounds(bounds, tpils, repair)
    mark_lb_improvements(bounds.lines[:2])
    bounds.set(xlim=(-90, 7190), ylim=(17355, 19130), xticks=(0, 2000, 4000, 6000, 7000),
               yticks=(17500, 18000, 18500, 19000))
    bounds.xaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))

    time_start, time_end = 2000, 3000
    lb_min, lb_max = 17605, 17727
    bounds.axvspan(time_start, time_end, facecolor="#eef3f6", linewidth=0, zorder=0.7)
    zoom = bounds.inset_axes((0.48, 0.47, 0.48, 0.41))
    for original in bounds.lines[:2]:
        zoom.step(*original.get_xydata().T, where="post", color=original.get_color(),
                  zorder=original.get_zorder())
    mark_lb_improvements(zoom.lines)
    zoom.set(xlim=(time_start, time_end), ylim=(lb_min, lb_max), xticks=(2000, 2500, 3000),
             yticks=(17620, 17660, 17700))
    zoom.xaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))
    zoom.yaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))
    zoom.set_title("LB detail", fontsize=9.1, weight="normal", pad=3, loc="left")
    zoom.tick_params(axis="both", labelsize=8.1, pad=2.1, length=2)
    zoom.set_axisbelow(True)
    zoom.grid(axis="y", color=GRID, linewidth=0.48)
    for spine in zoom.spines.values():
        spine.set(visible=True, color="#8d9ca6", linewidth=0.48)

    plot_changes(distribution, *changes, box_width=0.19, median_size=8.5)
    distribution.set_title("(b) Master-solution changes", loc="left", x=-18 / 104, pad=6)
    distribution.set_xlabel("")
    distribution.tick_params(axis="both", labelsize=8.6)
    for label, color in zip(distribution.get_yticklabels(), (TPILS, R_TPILS), strict=True):
        label.set_color(color)

    label = {"fontsize": 9.7, "ha": "center", "va": "center"}
    fig.text(10 / WIDTH, 122.5 / height, "Objective value", rotation=90, **label)
    fig.text(179.5 / WIDTH, 21 / height, "Phase 2 wall-clock time (s)", **label)
    fig.text(395 / WIDTH, 21 / height, "Changed decisions", **label)
    fig.text(53 / WIDTH, 7.5 / height,
             f"LBs are best bounds to date. Markers show LB gains ≥ {MIN_LB_GAIN:g}. TPILS found no incumbent.",
             ha="left", va="center", fontsize=8.5)

    handles, labels = bounds.get_legend_handles_labels()
    fig.legend(handles, labels, ncols=3, loc="center",
               bbox_to_anchor=(179.5 / WIDTH, 227 / height), fontsize=8.8, frameon=False,
               columnspacing=1.35, handlelength=2.65, handletextpad=0.55, borderpad=0)
    return fig


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path,
                        default=Path(__file__).resolve().parents[2])
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--bounds-only", action="store_true",
                       help="Export panel (a) with markers for material LB improvements.")
    modes.add_argument("--zoom-and-changes", action="store_true",
                       help="Export the bounds zoom beside the master-solution boxplots.")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    filename = "chapter5_repair_modes_c3.pdf"
    if args.bounds_only:
        filename = "chapter5_c3_bounds_improvements_outlined.pdf"
    if args.zoom_and_changes:
        filename = "chapter5_c3_global_bounds.pdf"
    output = args.output or Path(__file__).with_name(filename)

    sys.path.insert(0, str(args.source_root / "manuscript/figures"))
    import chapter5_progress as source

    logs = args.source_root / "experiments/final_2026-11-07/logs"
    methods = ("lifted-two-phase", "full")
    c3_paths = [logs / f"R28-N5-F50-C3_{method}.log" for method in methods]
    tpils, repair = [read_run(source, path) for path in c3_paths]
    if tpils.status != "TIME_LIMIT" or tpils.ub:
        raise ValueError("Expected the C3 TPILS run to reach the time limit without an incumbent")
    if repair.status != "OPTIMAL" or not repair.ub:
        raise ValueError("Expected the C3 R-TPILS run to finish with a finite incumbent")
    changes = [source.completed_master_changes(path) for path in c3_paths]

    with mpl.rc_context({
        "font.family": "Times New Roman", "font.size": 9.2, "pdf.fonttype": 42,
        "figure.facecolor": "white", "axes.facecolor": "white", "text.color": INK,
        "axes.labelcolor": INK, "axes.edgecolor": TPILS, "axes.linewidth": 0.62,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.titlesize": 10.2, "axes.titleweight": "bold",
        "xtick.color": INK, "ytick.color": INK, "xtick.labelsize": 9.0, "ytick.labelsize": 9.0,
        "xtick.major.width": 0.55, "ytick.major.width": 0.55,
        "xtick.major.size": 2.6, "ytick.major.size": 2.6,
        "xtick.major.pad": 3.4, "ytick.major.pad": 3.4,
    }):
        if args.zoom_and_changes:
            fig = draw_zoom_and_changes(tpils, repair, changes)
        else:
            fig = draw(tpils, repair, changes, bounds_only=args.bounds_only)
        subject = (
            f"LB curves show best bounds to date. Markers show gains of at least {MIN_LB_GAIN:g}."
            if args.bounds_only or args.zoom_and_changes else
            "Bounds, recorded component times, and changes in consecutive master solutions from the published logs."
        )
        fig.savefig(output, metadata={
            "Title": "Phase 2 progress on R28-S5-F50-C3",
            "Subject": subject,
            "CreationDate": None,
        })
        plt.close(fig)


if __name__ == "__main__":
    main()
