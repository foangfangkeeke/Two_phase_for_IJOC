"""Reconstruct Table 3 from archived COPT results and replay each returned plan."""
import csv
import json
import math
import re
from collections import defaultdict
from zipfile import ZipFile

from check_solution import ROOT, audit, facility_set, require


DATA = ROOT / "experiments/evsp_2026-12-25"


def read_run(archive, n, f, mode):
    key = f"R{n}-F{f}/{mode}"
    log = archive.read(f"{key}/solver.log").decode()
    incumbent = float(re.search(r"Best solution\s*:\s*(\S+)", log)[1])
    lower = float(re.search(r"Best bound\s*:\s*(\S+)", log)[1])
    name = "solution.json" if math.isfinite(incumbent) else "result.json"
    job = json.loads(archive.read(f"{key}/{name}"))
    require((job["network"], job["F"], job["mode"], job["scenario"], job["C"])
            == (n, f, mode, "base", 4), key)
    require(job["target_gap"] == job["target_abs_gap"] == 0 and not job["mip_start"]
            and job["threads"] == 12 and job["seconds"] == 7200, key)
    require(abs(lower - job["lower"]) < 1e-6, f"{key}: logged bound")
    if math.isfinite(incumbent):
        require(abs(incumbent - job["objective"]) < 1e-6, f"{key}: logged cost")
        replay = audit(job)
        require(len(job["routes"]) == n and replay["valid"], f"{key}: schedule")
        job["replayed_costs"] = replay["costs"]
    else:
        require(job["status"] == 8 and job["objective"] is None and mode != "ea", key)
    return job


def loss(cost, benchmark):
    return max(0.0, 100 * (cost / benchmark - 1))


def interval(lo, hi):
    # Round outwards at 0.01 percentage points, ignoring floating-point noise.
    return f"[{math.floor(lo*100 + 1e-8)/100:.2f}, {math.ceil(hi*100 - 1e-8)/100:.2f}]"


def check_source(row, prefix, job, plans, upper, layout=None):
    source = row[prefix + "_source"]
    native = row[prefix + "_native_UB"]
    plan = plans[source]
    require(abs(plan["objective"] - upper) < 1e-6, f"{source}: borrowed cost")
    if layout is not None:
        require(facility_set(plan["facilities"]) == layout, f"{source}: different layout")
    if job["objective"] is None:
        require(not native, f"{source}: unexpected native bound")
    else:
        require(abs(float(native) - job["objective"]) < 1e-6, f"{source}: native bound")
    key = row["case"] + "/" + job["mode"]
    return "" if source == key else "*"


def main():
    with (DATA / "comparison.csv").open(encoding="utf-8-sig") as stream:
        records = list(csv.DictReader(stream))
    rows = {r["case"]: r for r in records}
    require(len(rows) == len(records) == 9, "Expected nine unique S1 cases")
    bounds = defaultdict(dict)
    with (DATA / "H_by_route.csv").open(encoding="utf-8-sig") as stream:
        for r in csv.DictReader(stream):
            require(r["route"] not in bounds[r["case"]], "Duplicate route")
            bounds[r["case"]][r["route"]] = float(r["H_r"])

    require(rows.keys() == bounds.keys(), "Unexpected capacity bound cases")
    print("Table 3 | EA LB UB | EVSP LB UB | Integrated LB UB | Total (%) | Layout (%) | EC.6 UB (%)")
    savings = []
    with ZipFile(DATA / "runs.zip") as archive:
        for n in (3, 12, 28):
            plans = {}
            for f in (10, 20, 50):
                case = f"R{n}-F{f}"
                ea, fixed, full = (read_run(archive, n, f, mode) for mode in ("ea", "fixed", "full"))
                layout = facility_set(ea["facilities"])
                require(facility_set(fixed["fixed_facilities"]) == layout, case)
                for job in (fixed, full):
                    require(job["cost_cap"] == ea["objective"] and
                            job["candidates"] == ea["candidates"], case)
                for job in (ea, fixed, full):
                    if job["objective"] is not None:
                        plans[case + "/" + job["mode"]] = job
                for job in plans.values():
                    require(job["candidates"] == ea["candidates"][:job["F"]], "Non-nested roads")

                row = rows[case]
                require(set(bounds[case]) == set(ea["routes"]), case)
                h = sum(bounds[case].values())
                u = ea["objective"]
                fu = min(j["objective"] for j in plans.values() if facility_set(j["facilities"]) == layout)
                iu = min(j["objective"] for j in plans.values())
                il = full["lower"]
                total = loss(ea["lower"], iu), loss(u, il)
                retained = loss(fixed["lower"], iu), loss(fu, il)
                analytical = loss(u, h)
                values = dict(EA_LB=ea["lower"], EA_UB=u, EVSP_LB=fixed["lower"], EVSP_UB=fu,
                              INT_LB=il, INT_UB=iu, H=h, EC6_pct=analytical,
                              Total_lo_pct=total[0], Total_hi_pct=total[1],
                              Layout_lo_pct=retained[0], Layout_hi_pct=retained[1])
                for field, value in values.items():
                    require(abs(value - float(row[field])) < 1e-6, f"{case}: {field}")
                fs = check_source(row, "EVSP", fixed, plans, fu, layout)
                ins = check_source(row, "INT", full, plans, iu)
                require(abs(u - fu - float(row["Savings_vs_EA"])) < 1e-6, f"{case}: savings")
                require(row["EVSP_below_EA_LB"] == str(fu < ea["lower"] - 1e-6), case)
                print(f"{case:<8} | {ea['lower']:.2f} {u:.2f} | {fixed['lower']:.2f} {fu:.2f}{fs} | "
                      f"{il:.2f} {iu:.2f}{ins} | {interval(*total)} | {interval(*retained)} | "
                      f"{math.ceil(analytical*100 - 1e-8)/100:.2f}")
                if u - fu > 1e-6:
                    a = ea["replayed_costs"]
                    b = plans[row["EVSP_source"]]["replayed_costs"]
                    savings.append((case, u - fu, a["batteries"] - b["batteries"]))
    print("* Upper bound from another run. EVSP savings (USD/day):")
    for case, amount, battery in savings:
        print(f"{case}: {amount:.2f} total, {battery:.2f} batteries, {amount-battery:.2f} electricity")


if __name__ == "__main__":
    main()
