"""Join the timetable bounds to the archived S1 EA and S5 R-TPILS costs."""
import csv
import math
import re
from zipfile import ZipFile

from check_solution import ROOT, require
from verify_table3 import DATA, loss, read_run


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def table2_cost(case):
    # The original Table 2 logs call R-TPILS "full" and use N for scenario count.
    log = ROOT / "experiments/final_2026-11-07/logs" / (case.replace("-S5-", "-N5-") + "_full.log")
    values = re.findall(r"^Algorithm termination: algorithm=full, status=OPTIMAL, has_solution=1, UB=([\d.]+),",
                        log.read_text(encoding="utf-8"), re.MULTILINE)
    require(len(values) == 1, f"{log}: expected one final feasible cost")
    return float(values[0])


def bound(case, u, h):
    # S5 costs are logged to six decimals. Ignore only the resulting roundoff.
    require(0 < h <= u + 0.5e-6, f"{case}: inconsistent bounds")
    pct = 0.0 if abs(u-h) < 1e-9 else loss(u, h)
    print(f"{case:<16}{u:16.6f}{h:16.6f}{math.ceil(pct*100 - 1e-8)/100:12.2f}")
    return pct


def main():
    rows = read_csv(DATA / "comparison.csv")
    s1 = read_csv(ROOT / "H.csv")
    s5 = read_csv(ROOT / "H_S5.csv")
    cases = [(n, f) for n in (3, 12, 28) for f in (10, 20, 50)]
    print(f"{'Case':<16}{'U':>16}{'H':>16}{'EC.6 (%)':>12}")
    with ZipFile(DATA / "runs.zip") as archive:
        for (n, f), row, entry in zip(cases, rows, s1, strict=True):
            case = f"R{n}-F{f}"
            require(case == row["case"] == entry["case"], case)
            u = read_run(archive, n, f, "ea")["objective"]
            h = float(entry["H"])
            row["H"] = format(h, ".15g")
            row["EC6_pct"] = format(bound(case, u, h), ".15g")
    for (n, f), entry in zip(cases, s5, strict=True):
        case = f"R{n}-S5-F{f}-C4"
        require(entry["case"] == case, case)
        u = table2_cost(case)
        entry["R_TPILS_UB"] = u
        entry["EC6_pct"] = bound(case, u, float(entry["H"]))

    output = ROOT / "outputs/evsp_ec6"
    output.mkdir(parents=True, exist_ok=True)
    for name, records in (("comparison.csv", rows), ("comparison_S5.csv", s5)):
        with (output / name).open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=records[0], quoting=csv.QUOTE_ALL)
            writer.writeheader()
            writer.writerows(records)


if __name__ == "__main__":
    main()
