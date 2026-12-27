import argparse
import csv
from decimal import Decimal
import io
from pathlib import Path

import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import StrMethodFormatter

EXPERIMENTS = Path(__file__).resolve().parents[2] / "experiments"
invest = "section53_2026-11-09"
tariffs = "tariff_spread_2026-11-10"
parser = argparse.ArgumentParser(description="Plot matched-incumbent cost sensitivity.")
parser.add_argument("--batch-dir", type=Path,
                    default=EXPERIMENTS / "sensitivity_extension_2026-11-26",
                    help="Supplemental run directory containing paired-results.csv and runs/")
parser.add_argument("--output", type=Path, required=True, help="Output PDF path")
args = parser.parse_args()


def archived(path):
    return (EXPERIMENTS / path).read_text(encoding="utf-8-sig")


def csv_rows(text):
    return list(csv.DictReader(io.StringIO(text)))


fleet_rows = csv_rows(archived(f"{invest}/exports/baseline_routes.csv"))
weights = {
    (int(row["scenario"]), int(row["route_index"])):
        int(row["buses"]) * Decimal(row["scenario_probability"])
    for row in fleet_rows if row["run_id"] == "C4_DWC"
}
assert len(weights) == 140
assert weights == {
    (int(row["scenario"]), int(row["route_index"])):
        int(row["buses"]) * Decimal(row["scenario_probability"])
    for row in fleet_rows if row["run_id"] == "C4_noDWC_EF"
}
no_dwc_base = archived(f"{invest}/plans/C4_noDWC_EF.plan")
dwc_base = archived(f"{invest}/plans/C4_DWC.plan")


def battery_cost(plan, price_multiplier):
    allocations = {}
    for line in plan.splitlines():
        if line.startswith("battery "):
            _, scenario, route, capacity = line.split()
            allocations[int(scenario), int(route)] = Decimal(capacity)
    assert len(allocations) == 140 and allocations.keys() == weights.keys()
    return Decimal("0.148") * price_multiplier * sum(
        weights[key] * allocations[key] for key in weights
    )


def compare(no_dwc, dwc, battery_multiplier, no_dwc_total, dwc_total):
    assert abs(Decimal(next(line.split()[1] for line in no_dwc.splitlines()
                            if line.startswith("source_ub "))) - no_dwc_total) < Decimal("0.001")
    assert abs(Decimal(next(line.split()[1] for line in dwc.splitlines()
                            if line.startswith("source_ub "))) - dwc_total) < Decimal("0.001")
    # A plan without DWC facilities is feasible in both models at the same parameter level.
    if no_dwc_total <= dwc_total:
        dwc, dwc_total = no_dwc, no_dwc_total
    elif not any(line.startswith("facility ") for line in dwc.splitlines()):
        no_dwc, no_dwc_total = dwc, dwc_total
    battery_saved = battery_cost(no_dwc, battery_multiplier) - battery_cost(dwc, battery_multiplier)
    net_saving = no_dwc_total - dwc_total
    return battery_saved, battery_saved - net_saving


series = {"battery": {}, "dwc": {}, "tariff": {}}
for kind, csv_file in (("battery", "battery_cost_sensitivity.csv"),
                       ("dwc", "dwc_cost_sensitivity.csv")):
    for row in csv_rows(archived(f"{invest}/exports/{csv_file}")):
        factor = Decimal(row["factor"])
        multiplier = factor if kind == "battery" else Decimal(1)
        plans = [archived(f"{invest}/plans/{row[arm + '_run_id']}.plan")
                 for arm in ("nodwc", "dwc")]
        for plan, arm in zip(plans, ("nodwc", "dwc"), strict=True):
            assert abs(battery_cost(plan, multiplier) - Decimal(row[arm + "_battery_cost"])) < Decimal("0.001")
        series[kind][factor] = compare(*plans, multiplier, Decimal(row["nodwc_ub_original"]),
                                       Decimal(row["dwc_ub_original"]))

for row in csv_rows(archived(f"{tariffs}/paired_results_portable.csv")):
    factor = Decimal(row["s"])
    key = "s" + row["s"].replace(".", "p")
    plans = ((no_dwc_base, dwc_base) if factor == 1 else
             tuple(archived(f"{tariffs}/runs/{key}_{arm}/final.plan") for arm in ("ef", "full")))
    series["tariff"][factor] = compare(*plans, Decimal(1), Decimal(row["nodwc_ub"]),
                                      Decimal(row["dwc_ub"]))

batch = args.batch_dir
new_points = []
extra_rows = csv_rows((batch / "paired-results.csv").read_text(encoding="utf-8"))
for row in extra_rows:
    if not row["no_dwc_incumbent"] or not row["dwc_incumbent"]:
        continue
    factor = Decimal(row["factor"])
    level = int(factor * 100)
    kind = row["family"]
    name = f"{kind}_{level:03}"
    dwc_plan = (batch / "runs" / (name + "_full") / "final.plan").read_text(encoding="utf-8")
    no_dwc_plan = (no_dwc_base if kind == "dwc" else
                   (batch / "runs" / (name + "_ef") / "final.plan").read_text(encoding="utf-8"))
    multiplier = factor if kind == "battery" else Decimal(1)
    assert factor not in series[kind]
    series[kind][factor] = compare(no_dwc_plan, dwc_plan, multiplier,
                                   Decimal(row["no_dwc_incumbent"]), Decimal(row["dwc_incumbent"]))
    new_points.append((kind, level))

baseline = series["battery"][Decimal(1)]
assert all(points[Decimal(1)] == baseline for points in series.values())
for kind, points in series.items():
    start = 0 if kind == "tariff" else 1
    if set(points) != {Decimal(i) / 4 for i in range(start, 9)}:
        raise ValueError(f"Unexpected parameter levels for {kind}")
print("Paired levels:", {key: len(values) for key, values in series.items()})
print("New levels:", new_points)
print("Baseline battery savings and net added DWC installation and electricity costs:", *baseline)

ink, navy, rust = "#20324A", "#244F77", "#9C4527"
grid, axis = "#DCE5ED", "#A4B3C0"
style = {
    "font.family": "DejaVu Sans",
    "font.size": 8.2,
    "axes.labelsize": 8.8,
    "axes.titlesize": 8.8,
    "axes.titleweight": "normal",
    "axes.labelcolor": ink,
    "axes.edgecolor": axis,
    "axes.linewidth": 0.6,
    "text.color": ink,
    "xtick.color": ink,
    "ytick.color": ink,
    "xtick.labelsize": 7.8,
    "ytick.labelsize": 7.8,
    "axes.spines.left": False,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "pdf.fonttype": 42,
}
panel_labels = ("(a) Battery unit cost", "(b) DWC installation cost", "(c) Electricity price difference")
amounts = [float(amount) for group in series.values() for point in group.values() for amount in point]
upper = max(3180, max(amounts) * 1.07)
lower = min(0, min(amounts) * 1.07)
lo_tick = int(lower / 1000) * 1000
ticks = range(lo_tick, int(upper / 1000) * 1000 + 1, 1000)
with mpl.rc_context(style):
    fig, axes = plt.subplots(1, 3, sharex=True, sharey=True, figsize=(6.5, 2.67))
    fig.subplots_adjust(left=.124, right=.977, top=.85, bottom=.302, wspace=.16)

    for ax, panel_label, cases in zip(axes, panel_labels, series.values(), strict=True):
        points = sorted(cases.items())
        levels = [int(factor * 100) for factor, costs in points]
        savings, added = zip(*(tuple(map(float, costs)) for _, costs in points), strict=True)
        fig.text(ax.get_position().x0 + ax.get_position().width / 2, .055,
                 panel_label, ha="center", va="bottom", fontsize=8.1)
        ax.set(xticks=[0, 50, 100, 150, 200], xlim=(-7, 207), ylim=(lower, upper), yticks=ticks)
        ax.tick_params(axis="both", length=0, pad=4)
        ax.set_axisbelow(True)
        ax.grid(axis="y", linewidth=.5, color=grid)
        ax.axvline(100, color="#D3DEE7", linewidth=.65, zorder=1)
        ax.axhline(0, color=axis, linewidth=.55, zorder=2)
        ax.plot(levels, savings, color=navy, linewidth=1.15, marker="o", markersize=3.65,
                markerfacecolor="white", markeredgewidth=.85, label="Battery savings",
                clip_on=False, zorder=4)
        ax.plot(levels, added, color=rust, linewidth=1.15, linestyle=(0, (3.2, 2.1)), marker="s",
                markersize=3.5, markeredgewidth=.65, label="Additional costs",
                clip_on=False, zorder=3)

    reference = float(series["battery"][Decimal("1.5")][0]) / 1.5
    axes[0].plot([0, 200], [0, reference * 2], color="#688348", linewidth=1.0,
                 linestyle=(0, (1.5, 2)), label="Fixed capacity difference at 150%", zorder=2)
    axes[0].annotate("Minimum battery size\nwith DWC installed", xy=(150, float(series["battery"][Decimal("1.5")][0])), xytext=(3, 4050),
                     fontsize=6.7, color=ink, ha="left", va="top",
                     arrowprops={"arrowstyle": "->", "color": ink, "lw": .7})

    axes[0].set_ylabel("Cost difference\n(USD/representative day)", labelpad=6)
    axes[0].yaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(.55, .985), ncol=3,
               frameon=False, handlelength=2.35, columnspacing=1.8, fontsize=7.2)
    fig.text(.551, .145, "Parameter level (% of baseline)", va="bottom", ha="center", fontsize=8.8)
    fig.savefig(args.output, facecolor="white", metadata={
        "Title": "Battery cost savings and net additional DWC installation and electricity costs",
        "Subject": "R28-S5-F50-C4 matched feasible solutions at completed parameter levels",
        "CreationDate": None,
    })
    plt.close(fig)

