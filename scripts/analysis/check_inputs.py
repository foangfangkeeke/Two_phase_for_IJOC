"""Check method settings, EA duties, EC.3 visits and figure inputs from the repository root."""

from collections import Counter, defaultdict
import csv
import heapq
import json
from pathlib import Path
import re
from statistics import mean

LOGS = Path("experiments/final_2026-11-07/logs")
FIG = Path("manuscript/data/figure_inputs")
EXPORTS = Path("experiments/section53_2026-11-09/exports")


def check(ok, source):
    if not ok:
        raise ValueError(f"Inconsistent input: {source}")


def read(path):
    return path.read_text(encoding="utf-8-sig")


def rows(path):
    return [s.split(",") for s in read(path).splitlines() if s and not s.startswith("#")]


def table(path):
    return list(csv.DictReader(read(path).splitlines()))


def methods():
    # Table 1 describes enabled components. A repair need not run on an easy case.
    markers = {"ef": "DWC candidate screening:", "natural-ils": "battery_decisions=subproblem, RSP=on",
               "lifted-ils": "RSP=on, valid_inequality=on", "lifted-two-phase": "Lifted Two-Phase status=",
               "full": "Full status="}
    for method, marker in markers.items():
        repaired = False
        for r in (3, 12, 28):
            for f in (10, 20, 50):
                path = LOGS / f"R{r}-N5-F{f}-C4_{method}.log"
                log = read(path)
                check(marker in log and f"rsp={int(method != 'ef')}," in log, path)
                phases = method in ("lifted-two-phase", "full")
                check(("Phase 1 initialized:" in log) == ("Phase 2 initialized:" in log) == phases, path)
                if phases:
                    check("valid_inequality=1" in log and "RSP=on" in log, path)
                    repaired |= bool(re.search(r"repair_probes=[1-9]|strengthened_cuts=[1-9]", log))
        check(repaired == (method == "full"), method)
    print("Table 1: method settings in 45 logs. Only R-TPILS records positive repair activity.")


def scenarios(folder, n):
    count, *cases = rows(folder / "scenarioCfg.txt")
    check(int(count[0]) == len(cases) == n and all(float(p) == 1/n for _, p in cases), folder)
    return [name for name, _ in cases]


def duties(path, plugs):
    cfg = rows(path / "scenarioMiscCfg.txt")
    n = int(cfg[2][0])
    chains = [list(map(int, c)) for c in cfg[5:5+n]]
    check([len(c) for c in chains] == list(map(int, cfg[4])), path)
    stations, arrival, departure = (rows(path / f"trip{x}.txt") for x in ("Stations", "ArrTimes", "DepTimes"))
    names = cfg[-2]
    bus_route = [names[int(x)] for x in cfg[-1]]
    trips = {t: (b, chain[i-1] if i else None) for b, chain in enumerate(chains) for i, t in enumerate(chain)}
    check(sum(map(len, chains)) == len(stations) == len(arrival) == len(departure)
          and set(trips) == set(range(len(stations))), path)
    # Compare ready times, so ties between equally early buses are interchangeable.
    ready = defaultdict(list)
    visits, dwell, windows = Counter(), Counter(), defaultdict(list)
    for t in sorted(trips, key=lambda i: (int(departure[i][0]), i)):
        bus, prev = trips[t]
        route, start = bus_route[bus], stations[t][0]
        a, d = int(arrival[t][0]), int(departure[t][0])
        queue = ready[route, start]
        earliest = heapq.heappop(queue) if queue and queue[0] <= d else None
        check((prev is None) == (earliest is None), (path, t))
        if prev is not None:
            check(start == stations[prev][-1] and int(departure[prev][-1])+5 == earliest, (path, t))
        heapq.heappush(ready[route, stations[t][-1]], int(departure[t][-1])+5)
        if start in plugs:
            check(d-a == (5 if prev is None else min(10, d-earliest)), (path, t))
            visits[start] += 1
            dwell[start] += d-a
            if start == "304":
                windows[route, bus].append([a, d])
    return set(names), visits, dwell, windows, len(trips), n


def timetables():
    root = Path("data/R28_N40_data")
    names = scenarios(root, 40)
    for n in (5, 10, 20):
        subset = Path(f"data/R28_N{n}_data")
        check(scenarios(subset, n) == names[:n], subset)
        for s in names[:n]:
            for file in ("tripStations", "tripArrTimes", "tripDepTimes", "scenarioMiscCfg"):
                key = Path(s) / f"{file}.txt"
                check(read(subset/key) == read(root/key), subset/key)
    source = table(FIG / "charger_visits_by_station_r28_n40.csv")
    cells = {(int(c["scenario_number"]), c["station_id"]): c for c in source}
    check(len(source) == len(cells) == 200, "station-visit table")
    labels = {code: name for name, code in rows(root / "map.txt")}
    totals, windows, previous = [], {}, set()
    trips = buses = 0
    for r, n in ((3, 5), (12, 5), (28, 40)):
        data = Path(f"data/R{r}_N{n}_data")
        ports = rows(data / "globalCfg.txt")[8:]
        check(all(count == "4" for _, count in ports), data)
        plugs = {code for code, _ in ports}
        for index, name in enumerate(scenarios(data, n), 1):
            routes, visits, dwell, schedule, count, fleet = duties(data/name, plugs)
            check(len(routes) == r and previous < routes, data/name)
            trips += count
            buses += fleet
            if r == 28:
                if index == 1:
                    base = visits
                for code in plugs:
                    cell = cells[index, code]
                    check((cell["scenario"], cell["station"]) == (name, labels[code])
                          and int(cell["visits"]) == visits[code]
                          and int(cell["scheduled_dwell_minutes"]) == dwell[code]
                          and int(cell["change_from_base"]) == visits[code]-base[code], cell)
                check({k for k, _ in visits.most_common(2)} == {"255", "304"}, name)
                totals.append(visits.total())
                windows[name] = schedule
        previous = routes
    network = json.loads(read(FIG / "busrouter-r28-2026-11-06.geojson"))
    check({f["properties"]["number"] for f in network["features"]} == previous, "network map")
    check((totals[0], min(totals), max(totals)) == (2763, 2491, 3309), totals)
    print(f"EA: {trips} trips in {buses} duties across 50 timetables. Nested routes and R28 scenario sets.")
    print(f"EC.3: 200 station counts and dwell times. Base {totals[0]}, range {min(totals)} to {max(totals)}.")
    return windows


def jurong(windows):
    example = json.loads(read(FIG / "jurong-reallocation.json"))["example"]
    for route, bus, times in zip(("333", "49"), example["buses"], example["dwell"], strict=True):
        check(times in windows[example["folder"]][route, bus], (route, bus))
    routes = {route for route, _ in windows["base"]}
    by_route = table(EXPORTS / "baseline_routes.csv")
    means = {}
    for route in routes:
        records = [row for row in by_route if row["route"] == route]
        off, on = [[x for x in records if x["run_id"] == plan] for plan in ("C4_noDWC_EF", "C4_DWC")]
        check(len(off) == len(on) == 5, route)
        check(any(float(x["dwc_available_minutes"]) > 0 for x in on) == (route != "49"), route)
        means[route] = tuple(mean(int(x["battery_kwh"]) for x in plan) for plan in (off, on))
    check(len(means) == 9 and means["333"] == (50, 50) and means["49"] == (360, 300)
          and sum(a > b for a, b in means.values()) == 8, means)
    print("Jurong East: 8 of 9 routes with DWC access. Battery means 360 to 300 (49), 50 to 50 (333).")


def main():
    methods()
    jurong(timetables())


if __name__ == "__main__":
    main()
