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
        require(len(job["routes"]) == n and audit(job)["valid"], f"{key}: schedule")
    else:
        require(job["status"] == 8 and job["objective"] is None and mode != "ea", key)
    return job


def loss(cost, benchmark):
    return max(0.0, 100 * (cost / benchmark - 1))


def interval(lo, hi):
    # Round outwards at 0.01 percentage points, ignoring floating-point noise.
    return f"[{math.floor(lo*100 + 1e-8)/100:.2f}, {math.ceil(hi*100 - 1e-8)/100:.2f}]"


def main():
    with (DATA / "comparison.csv").open(encoding="utf-8-sig") as stream:
        rows = {r["case"]: r for r in csv.DictReader(stream)}
    bounds = defaultdict(dict)
    with (DATA / "H_by_route.csv").open(encoding="utf-8-sig") as stream:
        for r in csv.DictReader(stream):
            require(r["route"] not in bounds[r["case"]], "Duplicate route")
            bounds[r["case"]][r["route"]] = float(r["H_r"])

    print("Case     Total (%)       Layout (%)      EC.6 UB (%)")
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
                print(f"{case:<9}{interval(*total):<16}{interval(*retained):<16}"
                      f"{math.ceil(analytical*100 - 1e-8)/100:.2f}")


if __name__ == "__main__":
    main()
