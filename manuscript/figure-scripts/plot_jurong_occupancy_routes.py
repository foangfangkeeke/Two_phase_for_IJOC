"""Plot the Jurong East comparisons from archived route totals and the verified occupancy bins."""

import argparse
from csv import DictReader
from io import StringIO
from pathlib import Path
from subprocess import check_output
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Rectangle
from matplotlib.ticker import FuncFormatter

commit = "cd6bcbd"
archive = "experiments/section53_2026-11-09/exports/baseline_routes.csv"
routes = ("41","49","66","98","98M","183","333","334","335")
arms = ("C4_noDWC_EF","C4_DWC")

def git_show(path):
    return check_output(["git","show",f"{commit}:{path}"],encoding="utf-8-sig")

cfg = [line.split(",") for line in git_show("data/R28_N5_data/globalCfg.txt").splitlines()
       if line.strip() and not line.lstrip().startswith("#")]
rate_plug, rate_dwc = float(cfg[4][0]), float(cfg[4][2])
rows = {(r["run_id"], r["scenario"], r["route"]): r
        for r in DictReader(StringIO(git_show(archive))) if r["route"] in routes}
assert len(rows) == 5*len(arms)*len(routes)

observations = []
for route in routes:
    scenarios = []
    for case in map(str,range(5)):
        off,on = [rows[arm,case,route] for arm in arms]
        assert float(off["scenario_probability"]) == float(on["scenario_probability"]) == .2
        assert off["buses"] == on["buses"]
        assert off["plug_available_minutes"] == on["plug_available_minutes"]
        assert float(off["dwc_available_minutes"]) == 0
        buses = int(on["buses"])
        scenarios.append((rate_plug*float(on["plug_available_minutes"])/buses,
                          rate_dwc*float(on["dwc_available_minutes"])/buses,
                          float(off["battery_kwh"]),float(on["battery_kwh"])))
    observations.append(np.mean(scenarios,axis=0))
plug,dwc,battery_without,battery_enabled = np.asarray(observations).T
assert np.allclose([dwc[1],battery_without[1],battery_enabled[1],
                    battery_without[-1],battery_enabled[-1]],[0,360,300,100,50])
assert np.all((plug+dwc >= 0) & (plug+dwc <= 500))
assert np.all((battery_without >= 0) & (battery_without <= 500))
assert np.all((battery_enabled >= 0) & (battery_enabled <= 500))

start,end,bin_width = 300,1560,30
time = np.arange(start,end,bin_width)
plug_minutes = np.asarray(json.loads((Path(__file__).resolve().parents[1] / "data/figure_inputs/jurong-occupancy-bins.json").read_text(
    encoding="utf-8")), dtype=int).reshape(5, 2, len(time))
assert np.all((0 <= plug_minutes) & (plug_minutes <= 4*bin_width))
mean_occupied = plug_minutes.mean(axis=0)/bin_width
window_means = mean_occupied.mean(axis=1)
assert np.allclose(window_means*(end-start),[3975.6,4317.6])

ink,rule = "#223247","#a1aeb9"
blue,orange = "#264e76","#9b4729"
plug_fill,dwc_fill,hatch = "#c7d6e2","#985b39","#e5c3af"
style = {
    "font.family":"DejaVu Sans","font.size":8,"text.color":ink,
    "axes.labelcolor":ink,"xtick.color":ink,"ytick.color":ink,
    "axes.spines.top":False,"axes.spines.right":False,"axes.spines.left":False,
    "axes.edgecolor":rule,"axes.linewidth":.62,"hatch.linewidth":.44,
    "pdf.fonttype":42,"svg.hashsalt":"je-occupancy-compact","savefig.facecolor":"white",
}
plans = (
    ("No DWC",blue,"o","white"),
    ("DWC enabled",orange,"s",orange),
)
rows = np.arange(len(routes))

def clock(minute,_):
    hour,remainder = divmod(int(minute),60)
    return f"{hour % 24:02d}:{remainder:02d}"

plotted_data = {
    "source":f"{commit}:{archive}",
    "site":"Jurong East",
    "scenario_weights":[.2]*5,
    "plan_order":[arm for arm in arms],
    "occupancy_start_minute":start,
    "bin_minutes":bin_width,
    "plug_minutes_by_scenario_plan_bin":plug_minutes.tolist(),
    "route_order":list(routes),
    "charging_opportunity_kwh_per_bus_day":np.column_stack((plug,dwc)).tolist(),
    "battery_kwh_per_bus":np.column_stack((battery_without,battery_enabled)).tolist(),
}
parser = argparse.ArgumentParser(description="Plot the Jurong East occupancy and route comparisons.")
parser.add_argument("--output-dir", required=True, type=Path)
folder = parser.parse_args().output_dir
folder.mkdir(parents=True, exist_ok=True)
description=("Occupancy is the number of occupied plug-minutes divided by bin length, averaged over five "
             "scenarios. The source minute schedules are feasible reconstructions of archived fixed plans "
             "validated against the archived route and station energy totals. Charging opportunities equal "
             "rated charge rate times window duration divided by bus count, then averaged over scenarios. "
             "Data "+json.dumps(plotted_data,separators=(",",":")))


def export_pdf(figure, filename, title):
    output = folder / (filename + ".pdf")
    figure.savefig(output,transparent=False,metadata={"Title":title,"Subject":description})
    plt.close(figure)
    print(output.as_posix(),output.stat().st_size)

with plt.rc_context(style):
    fig = plt.figure(figsize=(5.23,2.24),facecolor="white")
    occ_ax = fig.add_axes([.134,.239,.780,.683])
    for idx,(label,color,marker,face) in enumerate(plans):
        occ_ax.plot(time,mean_occupied[idx],label=label,color=color,marker=marker,
                    markerfacecolor=face,markeredgewidth=.7,
                    markersize=3.4 if idx==0 else 2.55,linewidth=1.08,zorder=4+idx)
        occ_ax.axhline(window_means[idx],color=color,linestyle=(0,(4,3)),
                       alpha=.62,linewidth=.66,zorder=2)
        occ_ax.annotate(f"{window_means[idx]:.2f}",(1,window_means[idx]),
                        xycoords=occ_ax.get_yaxis_transform(),xytext=(4.5,0),
                        textcoords="offset points",ha="left",va="center",fontsize=7,color=color)
    occ_ax.set_ylim(-.13,4.20)
    occ_ax.set_yticks(range(5))
    occ_ax.set_xlim(start-12,end-17)
    occ_ax.set_xticks(np.arange(360,end,120))
    occ_ax.xaxis.set_major_formatter(FuncFormatter(clock))
    occ_ax.set_ylabel("Mean occupied plugs",labelpad=7)
    occ_ax.set_xlabel("Half-hour start time",labelpad=5)
    occ_ax.set_axisbelow(True)
    occ_ax.grid(axis="y",color="#dfe7ed",linewidth=.49)
    occ_ax.tick_params(axis="both",length=0,pad=4)
    occ_ax.legend(loc="center right",bbox_to_anchor=(.86,.13),ncols=2,frameon=False,
                  fontsize=7.15,handlelength=1.45,handletextpad=.52,columnspacing=1.2,
                  borderaxespad=0,borderpad=0)
    export_pdf(fig,"jurong-occupancy",
               "Half-hour plug occupancy at Jurong East")

    fig = plt.figure(figsize=(6.24,2.74),facecolor="white")
    opp_ax = fig.add_axes([.112,.170,.326,.709])
    bat_ax = fig.add_axes([.476,.170,.326,.709],sharey=opp_ax)
    opp_ax.set_title("(a)",fontsize=8.8,pad=8)
    bat_ax.set_title("(b)",fontsize=8.8,pad=8)
    for axis in (opp_ax,bat_ax):
        axis.axhspan(.56,1.44,facecolor="#f0f5f8",linewidth=0,zorder=0)
        for border in rows[:-1]+.5:
            axis.axhline(border,color="#eef2f5",linewidth=.42,zorder=1)
        axis.tick_params(axis="both",length=0,pad=4)
        axis.set_axisbelow(True)
        axis.grid(axis="x",color="#dfe7ed",linewidth=.48)
    opp_ax.set_ylim(len(rows)-.45,-.55)
    opp_ax.set_yticks(rows,routes)
    opp_ax.get_yticklabels()[1].set_fontweight("bold")
    opp_ax.set_ylabel("Bus route",labelpad=6)
    bat_ax.tick_params(axis="y",labelleft=False)

    plug_bars = opp_ax.barh(rows,plug,height=.52,facecolor=plug_fill,label="Plug-in",zorder=3)
    has_dwc = dwc>0
    dwc_bars = opp_ax.barh(rows[has_dwc],dwc[has_dwc],left=plug[has_dwc],height=.52,
                           facecolor=dwc_fill,edgecolor=hatch,linewidth=.34,hatch="///",
                           label="DWC",zorder=3)
    opp_ax.set_xlim(0,475)
    opp_ax.set_xticks(np.arange(0,401,100))
    opp_ax.set_xlabel("Grid-side kWh per bus-day",labelpad=5)
    for row,p,d in zip(rows,plug,dwc,strict=True):
        opp_ax.text(p/2,row,f"{p:.0f}",ha="center",va="center",fontsize=6.8,zorder=4)
        if d>=36:
            opp_ax.text(p+d/2,row,f"{d:.0f}",ha="center",va="center",fontsize=6.6,color="white",
                        zorder=4,bbox={"facecolor":dwc_fill,"edgecolor":"none","pad":.12})
        else:
            opp_ax.annotate(f"{d:.0f}",(p+d,row),xytext=(3.4,0),textcoords="offset points",
                            ha="left",va="center",fontsize=6.65,color=dwc_fill)

    bat_ax.set_xlim(0,416)
    bat_ax.set_xticks(np.arange(0,401,100))
    bat_ax.set_xlabel("kWh per bus",labelpad=5)
    bat_ax.hlines(rows,battery_enabled,battery_without,color="#8d9ba8",linewidth=1.05,zorder=2)
    for values,(label,color,marker,face),size,z in zip(
        (battery_without,battery_enabled),plans,(21,9),(4,5),strict=True):
        bat_ax.scatter(values,rows,marker=marker,s=size,facecolor=face,edgecolor=color,
                       linewidth=.8 if marker=="o" else .5,zorder=z,label=label)
    for row,route,b0,b1 in zip(rows,routes,battery_without,battery_enabled,strict=True):
        weight="bold" if route=="49" else "normal"
        bat_ax.annotate(f"{b0:.0f}",(b0,row),textcoords="offset points",xytext=(4.1,0),
                        ha="left",va="center",fontsize=6.9,color=blue,fontweight=weight)
        if b0!=b1:
            bat_ax.annotate(f"{b1:.0f}",(b1,row),textcoords="offset points",xytext=(-4.1,0),
                            ha="right",va="center",fontsize=6.9,color=orange,fontweight=weight)

    legend_frame = Rectangle((.820,.454),.167,.427,transform=fig.transFigure,
                             facecolor="white",edgecolor=rule,linewidth=.55,zorder=2)
    fig.add_artist(legend_frame)
    legend_style = dict(loc="upper left",frameon=False,borderaxespad=0,borderpad=.25,
                        fontsize=7.15,title_fontsize=7.25,alignment="left",
                        handlelength=1.45,handletextpad=.53,labelspacing=.52)
    fig.legend(handles=(plug_bars,dwc_bars),title="Charging mode",
               bbox_to_anchor=(.830,.868),**legend_style)
    battery_handles,_ = bat_ax.get_legend_handles_labels()
    fig.legend(handles=battery_handles,title="Network plan",markerscale=1.13,
               bbox_to_anchor=(.830,.652),**legend_style)
    export_pdf(fig,"jurong-opportunities-batteries",
               "Charging opportunities and battery capacity changes for Jurong East routes")
