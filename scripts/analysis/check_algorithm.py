"""Reconstruct Table 2 and the algorithmic appendix from the archived solver runs.

Run from the repository root with Python 3.10+. No solver, Git, or paper files needed.
"""
from collections import Counter
from hashlib import sha256
import json
import math
import re
import statistics
from pathlib import Path

PACKAGE = Path("experiments/final_2026-11-07")
METHODS = ("ef", "natural-ils", "lifted-ils", "lifted-two-phase", "full")
CASES = [f"R{r}-N5-F{f}-C4" for r in (3, 12, 28) for f in (10, 20, 50)]
R28_CASES = CASES[-3:] + [f"R28-N{n}-F50-C{c}" for n, c in ((5, 3), (5, 2), (10, 4), (20, 4), (40, 4))]


def check(ok, run):
    if not ok:
        raise ValueError(f"Inconsistent algorithm record: {run}")


def load(name):
    return json.loads((PACKAGE / name).read_text(encoding="utf-8-sig"))


def fields(line):
    return dict(re.findall(r"(\w+)=([^\s,%]+)", line))


def sec(row):
    return float(row["elapsed_ms"]) / 1000


def fmt(value, digits=1):
    return f"{value:.{digits}f}" if math.isfinite(value) else "--"


class Run:
    def __init__(self, name):
        self.name = name
        record = load(f"records/{name}.json")
        result = record["execution_result"]
        check(record["run_id"] == result["run_id"] == name, name)
        self.wall = result["actual_wall_seconds"]
        self.status = result["status"]
        self.version = record["source_commit"], record["executable_sha256"]
        review = record["raw_review"]
        check(self.wall == review["actual_wall_seconds"] and self.status == review["status"], name)
        check(record["log"] == f"logs/{name}.log", name)
        raw = (PACKAGE / record["log"]).read_bytes()
        check(sha256(raw).hexdigest() == record["raw_log_sha256"] == result["raw_log_sha256"], name)
        self.lines = raw.decode("utf-8-sig").splitlines()
        solver = self.one("Solver options:")
        check([float(solver[k]) for k in ("mip_gap", "global_gap", "time_limit", "threads")]
              == [1e-4, .01, 7200, 12], name)
        routes, scenarios, links, plugs, method = re.fullmatch(
            r"R(\d+)-N(\d+)-F(\d+)-C(\d+)_(.+)", name).groups()
        opts = self.one("Runtime options:")
        check(self.one("Instance:")["data"] == f"R{routes}_N{scenarios}", name)
        check([opts[k] for k in ("scenario_count", "dwc_top_n", "cap", "valid_inequality")]
              == [scenarios, links, plugs, "0" if method.endswith("_noVI") else "1"], name)
        if self.status == "MEMORY_LIMIT_EXTERNAL":
            # The controller recorded the stop before EF could emit its summary.
            check(method == "ef" and not self.rows("UB:"), name)
            self.lb = self.ub = self.gap = math.inf
        elif method == "ef":
            check(f"EF status: {self.status}" in self.lines, name)
            row, = (s for s in self.lines if s.startswith("UB:"))
            self.ub, self.lb, self.gap = map(float, re.fullmatch(
                r"UB: (\S+), LB: (\S+), gap=(\S+)%", row).groups())
        else:
            end = self.one("Algorithm termination:")
            check(end["algorithm"] == method.removesuffix("_noVI") and end["status"] == self.status, name)
            self.lb, self.ub, self.gap = (float(end[k]) for k in ("LB", "UB", "gap_percent"))
            self.elapsed = float(end["reported_seconds"])
        # The R28 no-VI controller stored its terminal fields directly.
        summary = result["summary"] if "summary" in result else result
        bounds = [float(summary[k] or "inf") for k in ("lb", "ub", "gap_percent")]
        check(bounds == [self.lb, self.ub, self.gap], name)
        if math.isfinite(self.ub):
            check(abs((1 - self.lb / self.ub) * 100 - self.gap) < 1e-5, name)

    def rows(self, prefix):
        return [fields(line) for line in self.lines if line.startswith(prefix)]

    def one(self, prefix):
        row, = self.rows(prefix)
        return row

    def iterations(self, prefix):
        return [r for r in self.rows(prefix + " iter ") if "elapsed_ms" in r]

    def time(self):
        if self.status == "TIME_LIMIT":
            return f"TL ({self.gap:.3f}%)" if math.isfinite(self.gap) else "TL"
        return "ML" if self.status == "MEMORY_LIMIT_EXTERNAL" else fmt(self.wall)


def read_runs():
    # Table 2 and the appendix share two VI runs and six Phase 2 runs.
    slots = [f"{case}_{method}" for case in CASES for method in METHODS]
    slots += [f"R{r}-N5-F50-C4_lifted-ils{suffix}" for r in (12, 28) for suffix in ("", "_noVI")]
    slots += [f"{case}_{method}" for case in R28_CASES for method in ("lifted-two-phase", "full")]
    names = set(slots)
    manifest = load("manifest.json")
    check(len(slots) == manifest["record_slots"] == 65 and len(names) == manifest["logs"] == 57,
          "paper coverage")
    for folder, pattern in (("records", "*.json"), ("logs", "*.log")):
        check({p.stem for p in (PACKAGE / folder).glob(pattern)} == names, folder)
    runs = {name: Run(name) for name in sorted(names)}
    counts = Counter(a.version for a in runs.values())
    versions = manifest["source_versions"]
    check(counts == {(v["source_commit"], v["executable_sha256"]): v["used_unique_runs"]
                     for v in versions}, "source and executable provenance")
    for v in versions:
        for key in ("source_archive", "executable"):
            path = PACKAGE / v[key]
            check(sha256(path.read_bytes()).hexdigest() == v[key + "_sha256"], path)
    return runs


def phase_one(rows, ref):
    for i, r in enumerate(rows, 1):
        if float(r["LB"]) >= .99 * ref:
            return i, fmt(sec(r))
    return "--", "--"


def report(runs):
    print("Table 2 | LB, UB, wall seconds or status | EF | Nat-ILS | Lifted-ILS | TPILS | R-TPILS")
    for case in CASES:
        group = [runs[f"{case}_{m}"] for m in METHODS]
        print(case, *(f"{fmt(a.lb, 2)} {fmt(a.ub, 2)} {a.time()}" for a in group), sep=" | ")

    print("VI | first LB, elapsed | final LB, UB, time/status | excluded/visited")
    for r in (12, 28):
        for suffix in ("", "_noVI"):
            a = runs[f"R{r}-N5-F50-C4_lifted-ils{suffix}"]
            first = a.one("Lifted ILS iter 0,")
            count = "--"
            if suffix:
                # The audit includes the candidate from the interrupted final iteration.
                audit = a.one("Lifted ILS VI audit:")
                count = f"{audit['excluded_visits']}/{audit['visited_points']}"
            print(a.name, fmt(float(first["LB"]), 2), fmt(sec(first)), fmt(a.lb, 2),
                  fmt(a.ub, 2), a.time(), count)

    print("Phase 1 | TPILS to 1% | final gap (%), elapsed | Lifted-ILS to 1%")
    for case in CASES:
        ref = min(runs[f"{case}_{m}"].ub for m in METHODS)
        tp = runs[case + "_lifted-two-phase"]
        end = tp.one("Phase 1 completed:")
        gap = max(0, 100 * (1 - float(end["LB"]) / ref))
        lifted = runs[case + "_lifted-ils"]
        print(case, *phase_one(tp.iterations("Phase 1"), ref),
              "<0.01" if 0 < gap < .01 else fmt(gap, 2), fmt(sec(end)),
              *phase_one(lifted.iterations("Lifted ILS"), ref))

    print("Phase 2 | first verified UB, wall time/status (TPILS then R-TPILS) | repair (s), share (%)")
    for case in R28_CASES:
        output = [case]
        tp, full = runs[case + "_lifted-two-phase"], runs[case + "_full"]
        check(tp.one("Phase 1 completed:")["LB"] == full.one("Phase 1 completed:")["LB"], case)
        for a in (tp, full):
            rows = a.iterations("Phase 2")
            first = next((sec(r) for r in rows if math.isfinite(float(r["UB"]))), math.inf)
            output.extend([fmt(first), a.time()])
        repair = sum(float(r["repair_ms"]) for r in full.iterations("Phase 2")) / 1000
        duration = full.elapsed - sec(full.one("Phase 1 completed:"))
        print(*output, fmt(repair), fmt(100 * repair / duration))


def c3_figure(runs):
    """Use the same master return times as chapter5_progress.py."""
    case = "R28-N5-F50-C3_"
    tp, full = runs[case + "lifted-two-phase"], runs[case + "full"]
    cutoff = full.elapsed - sec(full.one("Phase 1 completed:"))
    for a in (tp, full):
        masters = [json.loads(s.removeprefix("Search master: ")) for s in a.lines
                   if s.startswith("Search master: ")]
        masters = [m for m in masters if m["phase"] == 2]
        origin = sec(a.one("Phase 1 completed:"))
        rows = a.iterations("Phase 2")
        times = [sec(r) - origin - sum(float(r[k]) for k in
                 ("rsp_ms", "repair_ms", "subproblem_ms")) / 1000 for r in rows]
        if len(masters) == len(times) + 1:
            times.append(a.elapsed - origin)
        bound = max(m["bound"] for m, t in zip(masters, times, strict=True) if t <= cutoff)
        if a is tp:
            tp_lb = bound
        # Compare only master solutions with completed evaluations.
        designs = [m["design"] for m in masters[:len(rows)]]
        changes = []
        for x, y in zip(designs, designs[1:]):
            roads = len(set(x["facilities"]) ^ set(y["facilities"]))
            batteries = sum(i != j for s, t in zip(x["batteries"], y["batteries"], strict=True)
                            for i, j in zip(s, t, strict=True))
            changes.append(roads + batteries)
        print(a.name, "median changes", statistics.median(changes))
    print(f"C3 relative LB gain at {cutoff:.1f} s of Phase 2: {100 * (full.lb / tp_lb - 1):.3f}%")


if __name__ == "__main__":
    archive = read_runs()
    report(archive)
    c3_figure(archive)
