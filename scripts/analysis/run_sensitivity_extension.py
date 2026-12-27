"""Verify the retained sweep and prepare or rerun it in an isolated directory."""

import argparse
import csv
import json
from pathlib import Path
import shutil
import subprocess
import sys

import tariff_spread_experiment as solver


ROOT = solver.ROOT
ARCHIVE = ROOT / "experiments/sensitivity_extension_2026-11-26"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def verify_archive():
    solver.verify_base()
    runset = read_json(ARCHIVE / "runset.json")
    baseline = solver.selected_baseline()["ef"]
    if any(baseline[key] != value for key, value in runset["baseline_no_dwc"].items()):
        raise ValueError("Baseline EF evidence differs from the sweep baseline")
    levels = {"dwc": (25, 175, 200), "battery": (25, 175, 200), "tariff": (25, 75, 125, 175)}
    variants = {f"{family}_{level:03}": (family, level / 100)
                for family, values in levels.items() for level in values}
    variants_in_archive = runset["variants"]
    if variants.keys() != variants_in_archive.keys():
        raise ValueError("Unexpected variant coverage")
    for name, variant in variants_in_archive.items():
        config = ARCHIVE / "inputs" / f"{variant['data']}_data" / "globalCfg.txt"
        if (variant["family"], float(variant["factor"])) != variants[name] or solver.sha(config) != variant["global_sha256"]:
            raise ValueError(f"Input mismatch: {config}")
    if solver.sha(ROOT / "solverCfg.txt") != runset["solver_config_sha256"]:
        raise ValueError("Solver configuration changed")
    for binary in runset["binaries"].values():
        if solver.sha(ROOT / binary["path"]) != binary["sha256"]:
            raise ValueError(f"Executable hash mismatch: {binary['path']}")

    names = {f"{name}_{arm}" for name, (family, _) in variants.items()
             for arm in (("full",) if family == "dwc" else ("full", "ef"))}
    if len(runset["tasks"]) != len(names) or {t["name"] for t in runset["tasks"]} != names:
        raise ValueError("Missing, duplicated or unexpected solver run")
    paths = {f"{name}/{file}" for name in names for file in ("raw.log", "final.plan")}
    runs = ARCHIVE / "runs"
    if {p.relative_to(runs).as_posix() for p in runs.rglob("*") if p.is_file()} != paths:
        raise ValueError("Run files do not match the sensitivity manifest")
    results = {}
    for task in runset["tasks"]:
        key, arm = task["name"].rsplit("_", 1)
        variant = variants_in_archive[key]
        wireless = int(arm == "full")
        args = [arg.format(data=task["data"]) for arg in runset["arguments"][arm]]
        if (task["arm"] != arm or task["input_sha256"] != variant["global_sha256"]
                or any(task[k] != variant[k] for k in ("family", "factor", "data"))
                or args != solver.args(arm, task["data"], wireless)):
            raise ValueError(f"Incorrect run configuration: {task['name']}")
        folder = runs / task["name"]
        raw, plan = folder / "raw.log", folder / "final.plan"
        if solver.sha(raw) != task["raw_sha256"] or solver.sha(plan) != task["plan_sha256"]:
            raise ValueError(f"Log or plan checksum mismatch: {folder}")
        result = solver.terminal(raw, task["data"], arm, wireless)
        lines = plan.read_text(encoding="utf-8").splitlines()
        if not result["has_solution"] or lines[:2] != [
                f"source_log_sha256 {task['raw_sha256']}", f"source_ub {result['ub']:.6f}"]:
            raise ValueError(f"Plan differs from its solver result: {folder}")
        result["selected_links"] = sum(s.startswith("facility ") for s in lines)
        results[task["name"]] = result

    with (ARCHIVE / "paired-results.csv").open(encoding="utf-8", newline="") as stream:
        pairs = list(csv.DictReader(stream))
    expected = {(task["family"], task["factor"]): task["name"].removesuffix("_full")
                for task in runset["tasks"] if task["arm"] == "full"}
    for row in pairs:
        case = expected.pop((row["family"], row["factor"]))
        on = results[f"{case}_full"]
        off = (runset["baseline_no_dwc"] if row["family"] == "dwc"
               else results[f"{case}_ef"])
        if (float(row["dwc_incumbent"]) != on["ub"]
                or float(row["no_dwc_incumbent"]) != off["ub"]
                or float(row["no_dwc_minus_dwc"]) != round(off["ub"] - on["ub"], 6)
                or row["dwc_status"] != on["status"] or row["no_dwc_status"] != off["status"]
                or int(row["selected_dwc_links"]) != on["selected_links"]):
            raise ValueError(f"Paired incumbent mismatch: {case}")
    if expected:
        raise ValueError(f"Missing paired results: {list(expected)}")
    print(f"Verified {len(results)} solver records and {len(pairs)} paired results.")
    return runset


def prepare(folder):
    runset = verify_archive()
    folder.mkdir(parents=True)
    sources = [
        "solverCfg.txt",
        "experiments/final_2026-11-07/cases.json",
        "experiments/section53_2026-11-09/manifest.json",
        "scripts/analysis/tariff_spread_experiment.py",
        "scripts/analysis/prepare_fixed_plan.py",
    ]
    for binary in runset["binaries"].values():
        sources.extend((binary["path"], binary.get("source_archive") or binary["source_snapshot"]))
    for relative in sources:
        target = folder / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / relative, target)
    for name in ("runset.json", "controller.py", "resume.py"):
        shutil.copyfile(ARCHIVE / name, folder / name)

    baseline = folder / "data/R28_N5_data"
    shutil.copytree(solver.BASE, baseline)
    for variant in runset["variants"].values():
        name = f"{variant['data']}_data"
        target = folder / "data" / name
        shutil.copytree(baseline, target)
        shutil.copyfile(ARCHIVE / "inputs" / name / "globalCfg.txt", target / "globalCfg.txt")
    solver.write_json(folder / "state.json", {
        "status": "PREPARED", "current": None, "completed": [],
        "pending": [task["name"] for task in runset["tasks"]],
    })
    print(f"Prepared {folder}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("verify")
    for name in ("prepare", "run", "resume"):
        commands.add_parser(name).add_argument("directory", type=Path)
    args = parser.parse_args()
    if args.command == "verify":
        verify_archive()
    elif args.command == "prepare":
        prepare(args.directory.resolve())
    else:
        folder = args.directory.resolve()
        entry = "controller.py" if args.command == "run" else "resume.py"
        subprocess.run([sys.executable, str(folder / entry)], cwd=folder, check=True)


if __name__ == "__main__":
    main()
