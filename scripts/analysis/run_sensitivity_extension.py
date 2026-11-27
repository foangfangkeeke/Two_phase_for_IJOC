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
    for variant in runset["variants"].values():
        config = ARCHIVE / "inputs" / f"{variant['data']}_data" / "globalCfg.txt"
        if solver.sha(config) != variant["global_sha256"]:
            raise ValueError(f"Input hash mismatch: {config}")
    for binary in runset["binaries"].values():
        if solver.sha(ROOT / binary["path"]) != binary["sha256"]:
            raise ValueError(f"Executable hash mismatch: {binary['path']}")

    results = {}
    for task in runset["tasks"]:
        folder = ARCHIVE / "runs" / task["name"]
        result = read_json(folder / "result.json")
        launch = read_json(folder / "launch.json")
        raw = folder / result["raw_log"]
        wireless = int(task["arm"] == "full")
        observed = solver.terminal(raw, task["data"], task["arm"], wireless)
        if any(value != result[key] for key, value in observed.items()):
            raise ValueError(f"Terminal record mismatch: {raw}")
        if solver.sha(raw) != result["raw_sha256"]:
            raise ValueError(f"Raw log hash mismatch: {raw}")
        plan = (folder / result["plan"]).read_text(encoding="utf-8").splitlines()
        if plan[:2] != [f"source_log_sha256 {result['raw_sha256']}",
                        f"source_ub {result['ub']:.6f}"]:
            raise ValueError(f"Plan differs from its solver result: {folder}")
        if sum(line.startswith("facility ") for line in plan) != result["selected_links"]:
            raise ValueError(f"Facility count mismatch: {folder}")
        if (launch["arguments"] != solver.args(task["arm"], task["data"], wireless)
                or launch["data_global_sha256"] != task["input_sha256"]
                or launch["solver_config_sha256"] != solver.sha(ROOT / "solverCfg.txt")
                or launch["binary_sha256"] != runset["binaries"][task["arm"]]["sha256"]):
            raise ValueError(f"Launch record mismatch: {folder}")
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
