"""Replay an EA, integrated or fixed-layout schedule on the raw base timetable.

Usage: python scripts/evsp/check_solution.py path/to/solution.json
No optimizer, presolved graph or solver-side input reader is used.
"""
from __future__ import annotations

import argparse
import json
import math
from collections import Counter
from itertools import pairwise
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ENERGY_TOL = 1e-4  # kWh, including accumulated row residuals within a duty
COST_TOL = 1e-4    # USD/day
BATTERY_STEP = 50  # published experiment setting


def require(ok, message):
    if not ok:
        raise ValueError(message)


def number(value, label):
    require(type(value) in (int, float) and math.isfinite(value), f"{label}: invalid number {value}")
    require(value >= -ENERGY_TOL, f"{label}: negative amount {value}")
    return value


def rows(path, cast=str):
    return [[cast(field.strip()) for field in line.split(",")]
            for line in path.read_text(encoding="utf-8-sig").splitlines()
            if line.strip() and not line.lstrip().startswith("#")]


def facility_set(entries):
    require(all(len(edge) == 2 and all(type(v) is int for v in edge) for edge in entries),
            "Facilities must be directed station-ID pairs")
    edges = set(map(tuple, entries))
    require(len(edges) == len(entries), "Duplicate DWC installation")
    return edges


def audit(plan):
    mode, network = plan["mode"], plan["network"]
    require(mode in ("ea", "full", "fixed") and network in (3, 12, 28), "Invalid experiment")
    routes = set(plan["routes"])
    require(routes and len(routes) == len(plan["routes"]), "Missing or duplicate route")
    root = ROOT / "data" / f"R{network}_N5_data"
    base = root / "base"
    params = rows(root / "globalCfg.txt", float)
    day, night, bat_price, high, low, cap_min, cap_max = params[0]
    t0, t1, interval = params[1]
    require(interval == 1, "Expected one-minute slots")
    per_km = params[2][0]
    plug_rate, _, dwc_rate = params[4]
    plug_eff, _, dwc_eff = params[5]
    _, _, road_price, inverter_price = params[6]
    stations, arrivals, departures = (rows(base / f"trip{part}.txt", int)
                                      for part in ("Stations", "ArrTimes", "DepTimes"))
    km = {(int(i), int(j)): float(d) for i, j, d in rows(root / "linkDistance.txt")}
    cfg = rows(base / "scenarioMiscCfg.txt")
    count = int(cfg[2][0])
    plugs = {int(s) for s, _ in params[8:]} | {int(s) for s, _ in cfg[6+count:-3]}
    require(routes <= set(cfg[-2]), f"Unknown routes {routes - set(cfg[-2])}")
    C, F = plan["C"], plan["F"]
    require(type(C) is int and C > 0, "Invalid plug capacity")
    ea, owner, pullout, pullin = {}, {}, {}, {}
    for b in range(count):
        route = cfg[-2][int(cfg[-1][b])]
        if route not in routes:
            continue
        chain = tuple(map(int, cfg[5+b]))
        ea[chain] = route
        for t in chain:
            require(t not in owner, f"Duplicate raw trip {t}")
            owner[t] = route
        for side, table, terminal in ((0, pullout, stations[chain[0]][0]),
                                      (1, pullin, stations[chain[-1]][-1])):
            distance = float(cfg[side][b])
            require(table.setdefault((route, terminal), distance) == distance,
                    f"Inconsistent depot distance for {route} at {terminal}")

    scores = Counter()
    for t in owner:
        for k, edge in enumerate(pairwise(stations[t])):
            scores[edge] += arrivals[t][k+1] - departures[t][k]
    require(type(F) is int and 0 < F <= len(scores), f"Invalid candidate count {F}")
    candidates = set(sorted(scores, key=lambda e: (-scores[e], e))[:F])
    built = facility_set(plan["facilities"])
    require(built <= candidates, f"DWC outside the top {F}: {built - candidates}")
    if mode == "fixed":
        require(built == facility_set(plan["fixed_facilities"]), "Fixed layout changed")
    else:
        require(plan["fixed_facilities"] is None, "Unexpected fixed layout")

    capacities, duties, charges = plan["batteries"], plan["duties"], plan["charging"]
    require(set(capacities) == routes, "Battery route set mismatch")
    for route, value in capacities.items():
        cap = number(value, f"Battery {route}")
        require(cap_min <= cap <= cap_max and cap % BATTERY_STEP == 0, f"Invalid battery {route}: {cap}")
    require(set(charges) == {str(t) for t in owner}, "Charging records do not cover the selected trips")
    require(Counter(d["route"] for d in duties) == Counter(ea.values()), "Route fleet sizes changed")
    seen, occupancy = set(), Counter()
    max_soc_error = max_night_error = 0.0
    total_plug = total_dwc = total_night = total_traction = 0.0
    ea_arcs = {arc for chain in ea for arc in pairwise(chain)}
    changed_arcs = 0
    for b, duty in enumerate(duties):
        route, chain = duty["route"], tuple(duty["trips"])
        require(chain and all(type(t) is int and owner.get(t) == route for t in chain),
                f"Duty {b}: empty, unknown or cross-route trip")
        require(not seen.intersection(chain) and len(chain) == len(set(chain)), f"Duty {b}: duplicate trip")
        seen.update(chain)
        if mode == "ea":
            require(chain in ea, f"Duty {b}: EA assignment changed")
        changed_arcs += sum(arc not in ea_arcs for arc in pairwise(chain))
        lower, upper = low * capacities[route], high * capacities[route]

        def check_soc(energy, where):
            nonlocal max_soc_error
            max_soc_error = max(max_soc_error, lower - energy, energy - upper)
            require(lower - ENERGY_TOL <= energy <= upper + ENERGY_TOL,
                    f"Duty {b}, {where}: {energy} kWh outside [{lower}, {upper}]")

        start = pullout[route, stations[chain[0]][0]] * per_km
        end = pullin[route, stations[chain[-1]][-1]] * per_km
        total_traction += start + end
        energy = upper - start
        check_soc(energy, "after pullout")
        for pos, t in enumerate(chain):
            terminal, departure = stations[t][0], departures[t][0]
            # The incoming trip determines this visit's plug window. The raw
            # first arrival belongs only to the published EA permutation.
            window_start = departure - 5
            if pos:
                prev = chain[pos-1]
                ready = departures[prev][-1] + 5
                require(stations[prev][-1] == terminal and ready <= departure,
                        f"Incompatible connection {prev} -> {t}")
                window_start = max(ready, departure - 10)
            record = charges[str(t)]
            slots = record["slots"]
            require(not slots or terminal in plugs, f"Trip {t}: no plugs at {terminal}")
            require(len(set(slots)) == len(slots), f"Trip {t}: duplicate minute")
            for minute in slots:
                require(type(minute) is int and t0 <= minute < t1 and window_start <= minute < departure,
                        f"Trip {t}: minute {minute} outside [{window_start},{departure})")
                occupancy[terminal, minute] += 1
                require(occupancy[terminal, minute] <= C, f"Plug capacity exceeded at {terminal}, {minute}")
            plug = number(record["plug"], f"Trip {t} plug")
            require(plug <= plug_rate * len(slots) + ENERGY_TOL, f"Trip {t}: excessive plug energy")
            energy += plug_eff * plug
            total_plug += plug
            check_soc(energy, f"trip {t} departure")
            wireless = record["dwc"]
            require(set(wireless) <= {str(i) for i in range(len(stations[t])-1)}, f"Trip {t}: invalid arc")
            for k, edge in enumerate(pairwise(stations[t])):
                duration = arrivals[t][k+1] - departures[t][k]
                charge = number(wireless.get(str(k), 0), f"Trip {t} DWC {k}")
                limit = dwc_rate * duration if edge in built else 0
                require(0 <= duration and charge <= limit + ENERGY_TOL, f"Trip {t}, link {k}: excessive DWC")
                traction = km[edge] * per_km
                total_traction += traction
                total_dwc += charge
                energy += dwc_eff * charge - traction
                check_soc(energy, f"trip {t} arrival {k+1}")
        energy -= end
        check_soc(energy, "after pull-in")
        amount = number(duty["night"], f"Duty {b} night")
        error = abs(energy + plug_eff * amount - upper)
        require(error <= ENERGY_TOL, f"Duty {b}: overnight balance residual {error} kWh")
        max_night_error = max(max_night_error, error)
        total_night += amount
    require(seen == set(owner), f"Missing trips: {set(owner)-seen}")
    costs = {
        "facilities": sum(km[e] * road_price + 60 * dwc_rate * inverter_price for e in built),
        "batteries": sum(capacities[d["route"]] * bat_price for d in duties),
        "day": day * (total_plug + total_dwc),
        "night": night * total_night,
    }
    value = sum(costs.values())
    delta = abs(number(plan["objective"], "Objective") - value)
    require(delta <= COST_TOL, f"Objective mismatch: {plan['objective']} vs replay {value}")
    return {
        "valid": True, "network": network, "routes": plan["routes"], "mode": mode, "F": F, "C": C,
        "trips": len(seen), "duties": len(duties), "fleet": dict(Counter(ea.values())),
        "changed_connections": changed_arcs, "installed_links": len(built),
        "peak_plugs": {str(s): max((n for (k, _), n in occupancy.items() if s == k), default=0)
                       for s in sorted(plugs)},
        "grid_kwh": {"plug": total_plug, "dwc": total_dwc, "night": total_night},
        "traction_kwh": total_traction, "costs": costs, "objective": value, "objective_error": delta,
        "max_soc_violation_kwh": max_soc_error, "max_overnight_residual_kwh": max_night_error,
    }


def check_solution(path):
    path = Path(path)
    result = audit(json.loads(path.read_text(encoding="utf-8-sig")))
    path.with_name("audit.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n",
                                            encoding="utf-8")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("solution", type=Path)
    args = parser.parse_args()
    print(json.dumps(check_solution(args.solution), indent=2, allow_nan=False))
