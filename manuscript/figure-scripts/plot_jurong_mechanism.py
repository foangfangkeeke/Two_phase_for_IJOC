"""Plot the verified Route 49 energy check and the 13:30–13:45 charging example."""

import argparse
import csv
import io
import json
from pathlib import Path
from subprocess import check_output

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
import numpy as np

data = json.loads((Path(__file__).resolve().parents[1] / "data/figure_inputs/jurong-reallocation.json").read_text(
    encoding="utf-8"))
parser = argparse.ArgumentParser(description="Plot Route 49 energy availability and Jurong East plug reallocation.")
parser.add_argument("--output-dir", required=True, type=Path)
out = parser.parse_args().output_dir
out.mkdir(parents=True, exist_ok=True)

ink, blue, green, gray, rust = "#233247", "#254E72", "#386F62", "#C1CDD6", "#9B4729"
axis, grid = "#8498A6", "#DFE7ED"
style = {
    "font.family": "DejaVu Sans", "font.size": 8.1, "text.color": ink,
    "axes.labelcolor": ink, "xtick.color": ink, "ytick.color": ink,
    "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False,
    "axes.edgecolor": axis, "axes.linewidth": .65, "pdf.fonttype": 42,
    "figure.facecolor": "white", "axes.facecolor": "white",
}
audit_path = "experiments/section53_2026-11-09/exports/baseline_routes.csv"
audit = check_output(["git","show","cd6bcbd:"+audit_path], encoding="utf-8-sig")
rows = {row["run_id"]:row for row in csv.DictReader(io.StringIO(audit))
        if row["scenario"]=="0" and row["route"]=="49"}
before, after = rows["C4_noDWC_EF"], rows["C4_DWC"]
assert before["buses"] == after["buses"] == "12"
assert float(before["dwc_grid_kwh"]) == float(after["dwc_grid_kwh"]) == 0.0
assert [int(row["battery_kwh"]) for row in (before,after)] == [400,300]
charge_rate, efficiency = 2.5, .90
available = [charge_rate * x for x in data["baseCase"]["available_minute_slots"]]
max_night = 12 * (0.8 - 0.2) * 300 / efficiency
required = float(before["plug_grid_kwh"]) + float(before["night_grid_kwh"]) - max_night
assert abs(required - float(after["plug_grid_kwh"])) < 1e-6
assert available[0] < required < available[1]

with plt.rc_context(style):
    fig, ax = plt.subplots(figsize=(6.24,2.05))
    fig.subplots_adjust(left=.157,right=.963,bottom=.271,top=.829)
    ax.barh([1,0],available,height=.49,color=[gray,blue],linewidth=0,zorder=2)
    dash = (0,(4,2))
    ax.axvline(required,color=rust,linestyle=dash,linewidth=1.15,zorder=4)
    ax.hlines(1,available[0],required,color=rust,linestyle=dash,linewidth=.8,zorder=3)
    ax.text((available[0]+required)/2,1.16,f"{required-available[0]:,.1f} kWh short",
            ha="center",va="bottom",fontsize=8,color=rust)
    ax.annotate(f"{available[0]:,.1f}",(available[0],1),xytext=(-6,0),
                textcoords="offset points",ha="right",va="center",fontsize=8.2)
    ax.annotate(f"{available[1]:,.1f}",(available[1],0),xytext=(6,0),
                textcoords="offset points",ha="left",va="center",fontsize=8.2,color=blue)
    ax.set(xlim=(0,1780),ylim=(-.54,1.57),xticks=[0,400,800,1200,1600])
    ax.set_yticks([1,0],["No DWC","DWC enabled"])
    ax.set_xlabel("Grid-side plug-in energy (kWh per day)",labelpad=5)
    ax.tick_params(axis="y",length=0,pad=6)
    ax.tick_params(axis="x",length=3,width=.65,pad=3.5)
    ax.grid(axis="x",color=grid,linewidth=.53)
    ax.set_axisbelow(True)
    label=f"{required:,.1f} kWh/day required at 300 kWh/bus"
    fig.legend(handles=[Line2D([0],[0],color=rust,linestyle=dash,linewidth=1.15,label=label)],
               loc="upper right",bbox_to_anchor=(.962,.947),frameon=False,
               handlelength=1.7,borderaxespad=0,fontsize=7.75)
    subject=("R28-S5-F50-C4 base service scenario. Route 49 is evaluated at 300 kWh per bus. "
             "Available grid-side energy is an upper bound obtained by applying the 2.5 kWh/min "
             "rate to feasible one-minute plug availability within the original Route 49 "
             "dwell windows after fixing other routes' occupied plugs separately in each plan. "
             "The requirement is a lower bound on total daytime energy given the battery's "
             "usable state-of-charge range. Both the archived plans and the audited route "
             "totals are from commit cd6bcbd at "+audit_path+". ")
    fig.savefig(out/"route49-energy-gap.pdf",metadata={
        "Title":"Route 49 plug-in energy availability and requirement",
        "Subject":subject+json.dumps({"available_slots":data["baseCase"]["available_minute_slots"],
                                       "rate_kwh_per_min":charge_rate,"available_kwh":available,
                                       "required_kwh":required},separators=(",",":")),
    })
    plt.close(fig)

example=data["example"]
assert example["battery_kwh"] == [50,300] and example["buses"] == [260,293]
energy=np.asarray(example["energy"])
assert np.allclose(energy[0,0]-energy[1,0],energy[1,1],atol=1e-4)
assert np.allclose(energy[:,2],30,atol=1e-4)
assert np.allclose(energy.sum(axis=1),energy[0].sum(),atol=1e-4)
first,last=example["timeline"]
swap_start,swap_end=example["swap"]
window=slice(swap_start-first,swap_end-first)
stacks=np.asarray(example["stacks"])
assert stacks.shape==(2,3,last-first) and np.all(stacks>=0)
assert np.all(stacks.sum(axis=1)<=4)
assert np.all(stacks[0,:,window]==np.array([0,1,3])[:,None])
assert np.all(stacks[1,:,window]==np.array([1,0,3])[:,None])

def post_step(values):
    return np.r_[values,values[-1]]

def clock(t):
    return f"{t//60:02d}:{t%60:02d}"

with plt.rc_context(style):
    fig=plt.figure(figsize=(6.24,5.08))
    fig.text(.157,.951,"(a)",fontsize=9.1)
    energy_ax=fig.add_axes((.157,.725,.584,.187))
    charging_colors=(green,rust,gray)
    for y,row in zip([1,0],energy):
        left=0.
        for k,(amount,color) in enumerate(zip(row,charging_colors)):
            if amount>1e-6:
                energy_ax.barh(y,amount,left=left,height=.45,color=color,
                               linewidth=0,zorder=2)
                energy_ax.text(left+amount/2,y,f"{amount:.1f}",ha="center",va="center",
                               fontsize=7.8,color=ink if k==2 else "white")
            left+=amount
    energy_ax.set(xlim=(0,310),ylim=(-.50,1.50),xticks=np.arange(0,301,50))
    energy_ax.set_yticks([1,0],["No DWC","DWC enabled"])
    energy_ax.tick_params(axis="y",length=0,pad=6)
    energy_ax.tick_params(axis="x",length=3,width=.65,pad=3.5)
    energy_ax.grid(axis="x",color=grid,linewidth=.54)
    energy_ax.set_axisbelow(True)
    energy_ax.set_xlabel("Energy delivered to the battery (kWh)",labelpad=4.5)
    fig.legend(handles=[Patch(facecolor=color,label=label) for color,label in zip(
                   charging_colors,("Plug-in at Jurong East","DWC","Overnight"))],
               loc="upper left",bbox_to_anchor=(.765,.903),frameon=False,
               fontsize=7.35,handlelength=1.17,handletextpad=.53,
               labelspacing=.52,borderaxespad=0)

    fig.text(.157,.589,"(b)",fontsize=9.1)
    fig.legend(handles=[Patch(facecolor=color,label=label) for color,label in (
                   (green,"Route 333"),(blue,"Route 49"),(gray,"Other routes"),(rust,"333 to 49"))],
               loc="upper right",bbox_to_anchor=(.963,.610),ncols=2,frameon=False,
               fontsize=7.1,handlelength=1.20,columnspacing=1.02,
               borderaxespad=0,labelspacing=.47)
    gs=fig.add_gridspec(3,1,left=.157,right=.963,top=.534,bottom=.084,
                        height_ratios=[.32,1,1],hspace=.25)
    dwell=fig.add_subplot(gs[0])
    no=fig.add_subplot(gs[1],sharex=dwell)
    yes=fig.add_subplot(gs[2],sharex=dwell,sharey=no)
    for row,(a,b),label,color in zip([1,0],example["dwell"],["333 dwell","49 dwell"],[green,blue]):
        dwell.broken_barh([(a,b-a)],(row-.16,.32),facecolor=color,alpha=.74,edgecolor="none")
        dwell.text(-.046,row,label,transform=dwell.get_yaxis_transform(),
                   ha="right",va="center",fontsize=7.1,color=color)
    dwell.set(xlim=(first,last),ylim=(-.38,1.40))
    dwell.set_axis_off()
    edges=np.arange(first,last+1)
    for ax,uses,label,claim in zip((no,yes),stacks,("No DWC","DWC enabled"),("333","49")):
        low=np.zeros_like(uses[0])
        for count,color in zip(uses,(blue,green,gray)):
            ax.fill_between(edges,post_step(low),post_step(low+count),step="post",
                            color=color,linewidth=0,zorder=3)
            low+=count
        ax.axhline(4,color=axis,linewidth=.65,zorder=4)
        for y in (1,2,3):
            ax.axhline(y,color="white",alpha=.60,linewidth=.52,zorder=4)
        ax.broken_barh([(swap_start,swap_end-swap_start)],(4.08,.16),
                       facecolor=rust,edgecolor="none",zorder=5)
        ax.vlines([swap_start,swap_end],0,4.10,color=rust,linestyles=(0,(3,2)),
                  linewidth=.64,zorder=5)
        ax.text((swap_start+swap_end)/2,.48,claim,color="white",
                ha="center",va="center",fontsize=7.65,fontweight="bold",zorder=6)
        ax.text(-.046,.49,label,transform=ax.transAxes,ha="right",va="center",fontsize=7.65)
        ax.set(xlim=(first,last),ylim=(0,4.75),yticks=np.arange(5))
        ax.tick_params(axis="y",length=0,pad=4)
        ax.grid(axis="y",color=grid,linewidth=.47)
        ax.set_axisbelow(True)
    no.annotate(f"{clock(swap_start)}-{clock(swap_end)}",((swap_start+swap_end)/2,4.31),
                ha="center",va="bottom",fontsize=7.2,color=rust)
    labeled_ticks=list(range(first,last+1,3))
    yes.set_xticks(labeled_ticks,[clock(t) for t in labeled_ticks])
    yes.set_xticks([t for t in range(first,last+1) if t not in labeled_ticks],minor=True)
    yes.tick_params(axis="x",which="major",length=2.8,width=.65,pad=3.5)
    yes.tick_params(axis="x",which="minor",length=1.6,width=.55,color=axis)
    no.tick_params(axis="x",which="both",bottom=False,labelbottom=False)
    yes.set_xlabel("Time of day",labelpad=4)
    fig.savefig(out/"jurong-charging-reallocation.pdf",metadata={
        "Title":"Charging substitution and shared plug reallocation at Jurong East",
        "Subject":("Both panels use the same C4 Tengah service scenario and the same Route 333 bus. "
                    "Bus 260 on Route 333 has a 50 kWh battery and bus 293 on Route 49 has a 300 kWh "
                    "battery in both compared schedules. Panel (a) shows daily battery-side energy "
                    "including overnight charging. Panel (b) shows one-minute station occupancy; "
                    "the same three other buses are plugged in in both schedules at 13:36-13:39. "
                    "All data are feasible operating reconstructions matched to the archived fixed "
                    "plans and audited totals. Sources at cd6bcbd:experiments/section53_2026-11-09. "
                    +json.dumps(example,separators=(",",":"))),
    })
    plt.close(fig)
