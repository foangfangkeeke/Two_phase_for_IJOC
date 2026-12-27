"""Read the Table 4 logs, Jurong East figure inputs and F50 battery certificate.
Run with Python 3.10+ from the root of the experiments checkout. No solver needed.
"""
import csv
import json
import re
from collections import Counter
from itertools import pairwise
from math import ceil, isclose
from pathlib import Path

PLANS = Path("experiments/section53_2026-11-09")
DATA = Path("data/R28_N5_data")
FIGURES = Path("manuscript/data/figure_inputs")


def read(path):
    return path.read_text(encoding="utf-8-sig")


def check(condition, message):
    if not condition:
        raise ValueError(message)


def rows(path, cast=str):
    lines = (line for line in read(path).splitlines() if line.strip() and not line.startswith("#"))
    return [[cast(x.strip()) for x in row] for row in csv.reader(lines)]


def audit(record):
    log = read(Path(record["audit_log"]))
    check("Plan audit status: COMPLETE_OPTIMAL_RECOURSE" in log, record["id"])
    return {name: [json.loads(item) for item in re.findall("^Plan audit " + name + ": (.+)", log, re.M)]
            for name in ("total", "scenario", "route")}


def table4(records, off, on):
    # Only the EF incumbent needs its cost breakdown from the fixed-design audit.
    logs = [read(Path(r["optimization_log"])) for r in records]
    ub = [float(re.search(r"^Algorithm termination: .*?UB=([\d.]+)", log, re.M)[1]) for log in logs]
    ef = off["total"][0]
    full = re.findall(r"^Incumbent cost distribution: (.+)", logs[1], re.M)[-1]
    costs = {k: float(v) for k, v in re.findall(r"(\w+)=([\d.]+)", full)}
    before = [ef[k] for k in ("battery_cost", "day_energy_cost", "night_energy_cost", "facility_cost")]
    after = [costs[k] for k in ("battery", "daytime_energy", "overnight_energy", "facility")]
    for plan, value, parts in zip((off, on), ub, (before, after)):
        check(isclose(value, plan["total"][0]["source_ub"], abs_tol=1e-5), "Audit source mismatch")
        check(isclose(value, sum(parts), abs_tol=1e-5), "Table 4 components do not sum to UB")
    print("Table 4 (USD/day)             No DWC       DWC    Change")
    labels = ("Batteries", "Daytime charging", "Overnight charging", "DWC installation", "Total cost")
    for name, a, b in zip(labels, before + ub[:1], after + ub[1:], strict=True):
        print(f"{name:26} {a:9.2f} {b:9.2f} {b-a:9.2f}")
    bill = sum(after[1:3]) - sum(before[1:3])
    print(f"Cost reduction {1-ub[1]/ub[0]:.2%}, extra electricity {bill:.2f} USD/day")
    print(f"DWC incumbent {ub[1]:.6f}, separate fixed-design audit {on['total'][0]['total']:.6f}")


def jurong(off, on, cfg):
    def mean_battery(plan):
        mean = 0
        for s in plan["scenario"]:
            routes = [r for r in plan["route"] if r["scenario"] == s["scenario"]]
            mean += s["probability"] * sum(r["buses"] * r["battery_kwh"] for r in routes) / sum(
                r["buses"] for r in routes)
        return mean

    a, b = map(mean_battery, (off, on))
    print(f"Fleet mean {a:.2f} to {b:.2f} kWh/bus, reduction {1-b/a:.2%}")
    # These two snapshots describe one feasible dispatch. The audit logs give energy totals.
    bins = json.loads(read(FIGURES / "jurong-occupancy-bins.json"))
    means = [sum(s["probability"] * sum(bins[s["scenario"]][i]) / (30 * len(bins[s["scenario"]][i]))
                 for s in on["scenario"]) for i in range(2)]
    print(f"Jurong East mean occupied plugs {means[0]:.2f} to {means[1]:.2f}")
    # A half-hour with m occupied plug-minutes has between max(0, m-90)
    # and floor(m/4) minutes at full capacity. Bins begin at 05:00.
    on_min = sum(max(0, m - 90) for s in bins for m in s[1][14:38])
    off_max = sum(m // 4 for s in bins for m in s[0][14:38])
    check(on_min > off_max, "Full occupancy from noon to midnight")
    snapshot = json.loads(read(FIGURES / "jurong-reallocation.json"))
    route = next(r for r in off["route"] if r["scenario"] == 0 and r["route"] == "49")
    cap = next(r["battery_kwh"] for r in on["route"] if r["scenario"] == 0 and r["route"] == "49")
    usable = (cfg[0][3] - cfg[0][4]) * cap * route["buses"]
    required = route["plug_grid_kwh"] + route["night_grid_kwh"] - usable / cfg[5][0]
    available = [cfg[4][0] * x for x in snapshot["baseCase"]["available_minute_slots"]]
    check(available[0] < required <= available[1], "Route 49 plug availability")
    print(f"Route 49 base at {cap} kWh/bus needs {required:.3f} grid kWh, available {available}")
    example = snapshot["example"]
    # The two dispatches cover the same Route 333 duty. Energy here is battery-side.
    folder = DATA / example["folder"]
    duty = rows(folder / "scenarioMiscCfg.txt")
    bus = example["buses"][0]
    stations = rows(folder / "tripStations.txt", int)
    km = {(int(i), int(j)): float(d) for i, j, d in rows(DATA / "linkDistance.txt")}
    distance = float(duty[0][bus]) + float(duty[1][bus]) + sum(
        km[edge] for t in duty[5 + bus] for edge in pairwise(stations[int(t)]))
    before, after = example["energy"]
    check(all(isclose(sum(x), distance * cfg[2][0], abs_tol=1e-4) for x in (before, after))
          and before[1] == 0 < after[1] and before[0] > after[0], "Route 333 charging shift")
    scenario = next(i for i, row in enumerate(rows(DATA / "scenarioCfg.txt")[1:]) if row[0] == folder.name)
    for route_id, battery in zip(("333", "49"), example["battery_kwh"], strict=True):
        check(any(r["scenario"] == scenario and r["route"] == route_id and r["battery_kwh"] == battery
                  for r in on["route"]), f"Battery size of Route {route_id}")
    first, last = example["timeline"]
    start, end = example["swap"]
    old, new = [list(zip(*stack, strict=True)) for stack in example["stacks"]]
    check(len(old) == len(new) == last-first and all(sum(x) == 4 for x in new), "Plug timeline")
    for t in range(start-first, end-first):
        check(old[t] == (0, 1, 3) and new[t] == (1, 0, 3), "Route 333 to 49 swap")


def battery_floor(cfg):
    # Equip all F50 links and ignore plug contention. Greedy maximum charging
    # minimizes the deficit after every link, so its peak gives a necessary capacity.
    km = {(int(i), int(j)): float(x) for i, j, x in rows(DATA / "linkDistance.txt")}
    plugs = {int(r[0]) for r in cfg[8:]}
    per_km = cfg[2][0]
    plug, dwc = (cfg[4][i] * cfg[5][i] for i in (0, 2))
    scores, cases = Counter(), []
    for name, _ in rows(DATA / "scenarioCfg.txt")[1:]:
        base = DATA / name
        stops, arr, dep = (rows(base / f"trip{k}.txt", int) for k in ("Stations", "ArrTimes", "DepTimes"))
        for route, a, d in zip(stops, arr, dep, strict=True):
            for k, edge in enumerate(pairwise(route)):
                scores[edge] += a[k+1] - d[k]
        cases.append((rows(base / "scenarioMiscCfg.txt"), stops, arr, dep))
    links = set(sorted(scores, key=lambda e: (-scores[e], e))[:50])
    step = 50
    usable_step = step * (cfg[0][3] - cfg[0][4])
    floor = {}
    for w, (c, stops, arr, dep) in enumerate(cases):
        for bus in range(int(c[2][0])):
            key = w, int(c[-1][bus])
            peak = deficit = float(c[0][bus]) * per_km
            for t in map(int, c[5+bus]):
                if stops[t][0] in plugs:
                    deficit = max(0, deficit - plug * (dep[t][0] - arr[t][0]))
                for k, edge in enumerate(pairwise(stops[t])):
                    supply = dwc * (arr[t][k+1] - dep[t][k]) if edge in links else 0
                    deficit = max(0, deficit + km[edge] * per_km - supply)
                    peak = max(peak, deficit)
            peak = max(peak, deficit + float(c[1][bus]) * per_km)
            floor[key] = max(floor.get(key, cfg[0][5]), step * ceil(peak / usable_step - 1e-9))
    plan = read(PLANS / "plans/C4_battery1p5_DWC.plan")
    selected = {(int(w), int(r)): int(k) for w, r, k in re.findall(r"^battery (\d+) (\d+) (\d+)", plan, re.M)}
    check(selected == floor, "The 150% plan does not attain all F50 capacity floors")
    design = {s for s in plan.splitlines() if s.startswith(("facility ", "battery "))}
    extension = Path("experiments/sensitivity_extension_2026-11-26/runs")
    for price in (175, 200):
        other = read(extension / f"battery_{price}_full/final.plan")
        check(design == {s for s in other.splitlines() if s.startswith(("facility ", "battery "))},
              f"Layout or capacity changed at {price}%")
    print(f"Battery price 150% attains F50 capacity floors for all {len(floor)} scenario-route pairs")


def main():
    source = json.loads(read(PLANS / "manifest.json"))["records"]
    records = [next(r for r in source if r["id"] == name) for name in ("C4_noDWC_EF", "C4_DWC")]
    off, on = map(audit, records)
    cfg = rows(DATA / "globalCfg.txt", float)
    table4(records, off, on)
    jurong(off, on, cfg)
    battery_floor(cfg)


if __name__ == "__main__":
    main()
