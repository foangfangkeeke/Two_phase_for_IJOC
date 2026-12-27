"""Export Section 5.3 tables from retained logs without launching a solver.

Usage: python scripts/analysis/export_section53.py
"""

import argparse
import csv
import hashlib
import json
import math
import re
from decimal import Decimal
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
PACKAGE = ROOT / "experiments/section53_2026-11-09"
OUTPUT = PACKAGE / "exports"
COST_TOLERANCE = 0.001
BASELINES = ("C4_DWC", "C4_noDWC_EF")
FACTORS = ("0p5", "0p75", "1", "1p25", "1p5")
EXPECTED_IDS = {
    "C4_DWC", "C4_noDWC_EF",
    *(f"C4_DWCcost{factor}" for factor in FACTORS if factor != "1"),
    *(f"C4_battery{factor}_{arm}" for factor in FACTORS if factor != "1"
      for arm in ("DWC", "noDWC_EF")),
}


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def field(line: str, key: str) -> str:
    match = re.search(rf"(?:^|[, ]){re.escape(key)}=([^, ]+)", line)
    if match is None:
        raise ValueError(f"Missing {key}: {line[:180]}")
    return match.group(1)


def json_records(lines: list[str], label: str) -> list[dict]:
    prefix = label + ": "
    return [json.loads(line[len(prefix):]) for line in lines if line.startswith(prefix)]


def one(records: list[dict], label: str) -> dict:
    if len(records) != 1:
        raise ValueError(f"Expected exactly one {label}, got {len(records)}")
    return records[0]


def parse_plan(path: Path) -> dict:
    header = {}
    facilities = []
    batteries = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        parts = line.split()
        if parts[0] == "facility":
            facilities.append(parts[1])
        elif parts[0] == "battery":
            key = (int(parts[1]), int(parts[2]))
            if key in batteries:
                raise ValueError(f"Duplicate plan battery {key}: {path}")
            batteries[key] = int(parts[3])
        else:
            if parts[0] in header:
                raise ValueError(f"Duplicate plan header {parts[0]}: {path}")
            header[parts[0]] = parts[1]
    if len(set(facilities)) != len(facilities) or len(batteries) != 140:
        raise ValueError(f"Incomplete fixed design: {path}")
    return {"header": header, "facilities": facilities, "batteries": batteries}


def parse_optimization(path: Path) -> dict:
    lines = path.read_text(encoding="utf-8").splitlines()
    runtime = next(line for line in lines if line.startswith("Runtime options: "))
    instance = next(line for line in lines if line.startswith("Instance: "))
    terminal = [line for line in lines if line.startswith("Algorithm termination: ")]
    if len(terminal) != 1:
        raise ValueError(f"Expected one final termination: {path}")
    master = None
    incumbent = None
    best = None
    for line in lines:
        if line.startswith("Search master: "):
            event = json.loads(line.split(": ", 1)[1])
            if event.get("has_solution"):
                master = event["design"]
        elif line.startswith("Search incumbent: "):
            incumbent = json.loads(line.split(": ", 1)[1])["design"]
        elif line.startswith("Incumbent cost distribution: "):
            kind = field(line, "source")
            if kind == "master":
                design = master
            elif kind in ("repair-exact", "repair-rsp", "ef"):
                design = incumbent
            else:
                raise ValueError(f"Unknown costed design source: {kind}")
            if design is None:
                raise ValueError(f"Costed record lacks an associated design: {path}")
            value = float(field(line, "total"))
            if best is None or value < best["total"]:
                best = {"total": value, "kind": kind, "design": design,
                        "line": line}
    if best is None:
        raise ValueError(f"No costed incumbent: {path}")
    final = terminal[0]
    if field(final, "status") != "OPTIMAL" or field(final, "has_solution") != "1":
        raise ValueError(f"Incomplete selected optimization: {path}")
    lb, ub = float(field(final, "LB")), float(field(final, "UB"))
    if abs(best["total"] - ub) > COST_TOLERANCE:
        raise ValueError(f"Final UB differs from selected costed incumbent: {path}")
    components = None
    if field(final, "algorithm") == "full":
        components = {
            "facility_cost": float(field(best["line"], "facility")),
            "battery_cost": float(field(best["line"], "battery")),
            "day_energy_cost": float(field(best["line"], "daytime_energy")),
            "night_energy_cost": float(field(best["line"], "overnight_energy")),
        }
        if abs(sum(components.values()) - ub) > COST_TOLERANCE:
            raise ValueError(f"Full incumbent components do not sum to UB: {path}")
    return {"runtime": runtime, "instance": instance, "terminal": final,
            "lb": lb, "ub": ub, "gap_percent": float(field(final, "gap_percent")),
            "status": field(final, "status"),
            "algorithm": field(final, "algorithm"), "best": best,
            "components": components}


def parse_audit(path: Path) -> dict:
    lines = path.read_text(encoding="utf-8").splitlines()
    source = one(json_records(lines, "Plan audit source"), "audit source")
    total = one(json_records(lines, "Plan audit total"), "audit total")
    scenarios = json_records(lines, "Plan audit scenario")
    routes = json_records(lines, "Plan audit route")
    stations = json_records(lines, "Plan audit station")
    facilities = json_records(lines, "Plan audit facility")
    statuses = [line for line in lines if line.startswith("Plan audit status: ")]
    if statuses != ["Plan audit status: COMPLETE_OPTIMAL_RECOURSE"]:
        raise ValueError(f"Incomplete fixed-design audit: {path}")
    if len(scenarios) != 5 or len(routes) != 140 or len(stations) != 25:
        raise ValueError(f"Incomplete audit detail: {path}")
    if any(row["status"] != "OPTIMAL" for row in scenarios):
        raise ValueError(f"Nonoptimal scenario audit: {path}")
    if abs(sum(row["probability"] for row in scenarios) - 1.0) > 1e-6:
        raise ValueError(f"Scenario probabilities do not sum to one: {path}")
    if abs(sum(total[key] for key in ("facility_cost", "battery_cost",
            "day_energy_cost", "night_energy_cost")) - total["total"]) > 1e-5:
        raise ValueError(f"Audit cost components do not sum to total: {path}")
    audit_bound = total["facility_cost"] + sum(row["bound"] for row in scenarios)
    objective = total["facility_cost"] + sum(row["objective"] for row in scenarios)
    if abs(objective - total["total"]) > 1e-5:
        raise ValueError(f"Audit scenario objectives do not reconcile: {path}")
    if audit_bound > objective + 1e-5:
        raise ValueError(f"Audit bound exceeds feasible objective: {path}")
    return {"source": source, "total": total, "scenarios": scenarios,
            "routes": routes, "stations": stations, "facilities": facilities,
            "bound": audit_bound}


def verify_variant(name: str, factor: str, kind: str) -> None:
    base = ROOT / "data/R28_N5_data"
    variant = PACKAGE / "inputs" / f"{name}_data"
    record = json.loads((variant / "cost_case_manifest.json").read_text(
        encoding="utf-8"))
    if record["data_name"] != name or record["kind"] != kind or \
            float(record["factor"]) != float(factor) or \
            record["changed_files"] != ["globalCfg.txt"] or \
            digest(base / "globalCfg.txt") != record["base_global_sha256"] or \
            digest(variant / "globalCfg.txt") != record["variant_global_sha256"]:
        raise ValueError(f"Variant manifest mismatch: {name}")
    # All variants read the same timetable. Only the price row varies.
    if record["base_dataset"] != "R28_N5":
        raise ValueError(f"Unexpected baseline: {name}")
    before = (base / "globalCfg.txt").read_text(encoding="utf-8").splitlines()
    after = (variant / "globalCfg.txt").read_text(encoding="utf-8").splitlines()
    label, changed_columns = (("# priceOfUnitCharger", (2, 3)) if kind == "dwc"
                              else ("# priceOfPowerDay", (2,)))
    targets = [index + 1 for index, line in enumerate(before)
               if line.startswith(label)]
    if len(targets) != 1 or len(before) != len(after):
        raise ValueError(f"Variant cost row mismatch: {name}")
    target = targets[0]
    if any(old != new for index, (old, new) in enumerate(zip(before, after))
           if index != target):
        raise ValueError(f"Extra cost row changed: {name}")
    original = before[target].split(",")
    revised = after[target].split(",")
    if len(original) != len(revised):
        raise ValueError(f"Variant cost column count mismatch: {name}")
    for index, (old, new) in enumerate(zip(original, revised)):
        if index in changed_columns:
            if Decimal(new) != Decimal(old) * Decimal(factor):
                raise ValueError(f"Wrong cost factor: {name}, column {index}")
        elif old != new:
            raise ValueError(f"Unrequested cost field changed: {name}, {index}")


def load_run(item: dict) -> dict:
    plan_path = ROOT / item["plan"]
    raw_path = ROOT / item["optimization_log"]
    for label, path in (("plan", plan_path), ("optimization_log", raw_path)):
        if digest(path) != item[label + "_sha256"]:
            raise ValueError(f"Published hash mismatch: {path}")
    plan = parse_plan(plan_path)
    opt = parse_optimization(raw_path)
    header = plan["header"]
    if header["data"] != item["data_name"] or int(header["scenarios"]) != 5 or \
            int(header["capacity"]) != 4 or int(header["candidate_count"]) != 50 or \
            int(header["battery_step"]) != 50 or \
            int(header["wireless"]) != item["wireless"] or \
            header["source_log_sha256"] != item["optimization_log_sha256"] or \
            abs(float(header["source_ub"]) - opt["ub"]) > 1e-5:
        raise ValueError(f"Plan header mismatch: {item['id']}")
    runtime = opt["runtime"]
    for key, expected in (("scenario_count", 5), ("scenario_start", 0),
                          ("cap", 4), ("dwc_top_n", 50),
                          ("battery_step", 50),
                          ("wireless_option", item["wireless"])):
        if int(field(runtime, key)) != expected:
            raise ValueError(f"Runtime option mismatch: {item['id']}, {key}")
    if field(opt["instance"], "data") != item["data_name"] or \
            opt["algorithm"] != ("full" if item["wireless"] else "ef"):
        raise ValueError(f"Selected case mismatch: {item['id']}")
    selected = opt["best"]["design"]
    by_scenario = [[plan["batteries"][(scenario, route)] for route in range(28)]
                   for scenario in range(5)]
    if set(selected["facilities"]) != set(plan["facilities"]) or \
            selected["batteries"] != by_scenario:
        raise ValueError(f"Plan is not the final costed incumbent: {item['id']}")
    for key in ("lb", "ub", "gap_percent"):
        if abs(opt[key] - item[key]) > 1e-6:
            raise ValueError(f"Manifest value mismatch: {item['id']}, {key}")
    if (len(plan["facilities"]) != item["selected_dwc_links"] or
            opt["algorithm"] != item["optimization_algorithm"] or
            opt["status"] != item["optimization_status"]):
        raise ValueError(f"Manifest design mismatch: {item['id']}")
    run = {"item": item, "plan": plan, "optimization": opt}
    if item["id"] not in BASELINES:
        return run

    audit_path = ROOT / item["audit_log"]
    if digest(audit_path) != item["audit_log_sha256"]:
        raise ValueError(f"Published hash mismatch: {audit_path}")
    audit = parse_audit(audit_path)
    if audit["source"]["sha256"] != item["optimization_log_sha256"] or \
            abs(audit["source"]["source_ub"] - opt["ub"]) > 1e-5 or \
            set(row["name"] for row in audit["facilities"]) != \
            set(plan["facilities"]):
        raise ValueError(f"Audit source mismatch: {item['id']}")
    route_keys = set()
    for route in audit["routes"]:
        key = (route["scenario"], route["route_index"])
        if key in route_keys or route["battery_kwh"] != plan["batteries"][key] or \
                route["buses"] <= 0:
            raise ValueError(f"Audit route/design mismatch: {item['id']}, {key}")
        route_keys.add(key)
    if route_keys != set(plan["batteries"]):
        raise ValueError(f"Missing route record: {item['id']}")
    if abs(audit["total"]["source_ub"] - opt["ub"]) > 1e-5 or \
            abs(audit["total"]["difference"] -
                (audit["total"]["total"] - opt["ub"])) > 1e-5:
        raise ValueError(f"Audit/original UB mismatch: {item['id']}")
    if not item["wireless"] and abs(audit["total"]["total"] - opt["ub"]) > COST_TOLERANCE:
        raise ValueError("No-DWC cost components do not reconcile with the original EF incumbent")
    run["audit"] = audit
    return run


def write_csv(output_dir: Path, name: str, fields: list[str], rows: list[dict]) -> str:
    path = output_dir / name
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            formatted = {}
            for key, value in row.items():
                if isinstance(value, float):
                    if not math.isfinite(value):
                        raise ValueError(f"Nonfinite CSV value: {name}, {key}")
                    if abs(value) < 0.0000005:
                        value = 0.0
                    formatted[key] = f"{value:.6f}"
                else:
                    formatted[key] = value
            writer.writerow(formatted)
    return digest(path)


def baseline_routes(runs: dict) -> list[dict]:
    rows = []
    measures = ("scenario", "route_index", "route", "buses", "battery_kwh",
                "plug_available_minutes", "dwc_available_minutes")
    for name in BASELINES:
        audit = runs[name]["audit"]
        probabilities = {row["scenario"]: row["probability"] for row in audit["scenarios"]}
        for route in audit["routes"]:
            rows.append({"run_id": name, "scenario_probability": probabilities[route["scenario"]],
                         **{k: route[k] for k in measures}})
    return rows


def export_all(runs: dict, source_manifest_sha: str, output_dir: Path) -> None:
    routes = baseline_routes(runs)
    weights = {}
    for row in routes:
        key = row["scenario"], row["route_index"]
        weight = row["buses"] * row["scenario_probability"]
        if key in weights and weight != weights[key]:
            raise ValueError(f"Fleet weights differ at {key}")
        weights[key] = weight

    # Every cost variant uses the same timetable and fleet. Apply the recorded
    # unit price to the battery choices in each original optimization plan.
    tables = {"baseline_routes.csv": routes}
    for kind in ("battery", "dwc"):
        pairs = []
        for factor in FACTORS:
            with_dwc, without_dwc = BASELINES
            if factor != "1":
                if kind == "dwc":
                    with_dwc = f"C4_DWCcost{factor}"
                else:
                    with_dwc = f"C4_battery{factor}_DWC"
                    without_dwc = f"C4_battery{factor}_noDWC_EF"
            pair = {"factor": factor.replace("p", ".")}
            for arm, name in (("dwc", with_dwc), ("nodwc", without_dwc)):
                run = runs[name]
                folder = (ROOT / "data" if name in BASELINES else PACKAGE / "inputs")
                cfg = folder / (run["item"]["data_name"] + "_data") / "globalCfg.txt"
                lines = cfg.read_text(encoding="utf-8").splitlines()
                i = next(i for i, t in enumerate(lines) if t.startswith("# priceOfPowerDay"))
                price = float(lines[i + 1].split(",")[2])
                battery = price * sum(weights[k] * v for k, v in run["plan"]["batteries"].items())
                opt = run["optimization"]
                if opt["components"] and abs(opt["components"]["battery_cost"] - battery) > COST_TOLERANCE:
                    raise ValueError(f"Battery cost differs from the incumbent: {name}")
                pair[arm + "_run_id"] = name
                pair[arm + "_ub_original"] = opt["ub"]
                pair[arm + "_battery_cost"] = battery
            pairs.append(pair)
        tables[kind + "_cost_sensitivity.csv"] = pairs

    manifest = {"source_package_manifest_sha256": source_manifest_sha,
                "export_script_sha256": digest(Path(__file__)), "tables": {}}
    for name, rows in tables.items():
        manifest["tables"][name] = {
            "rows": len(rows), "sha256": write_csv(output_dir, name, list(rows[0]), rows)}
    (output_dir / "export_manifest.json").write_bytes(
        (json.dumps(manifest, indent=2) + "\n").encode("utf-8"))
    print(f"Verified {len(runs)} plans and both baseline audits. Wrote {len(tables)} tables.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=OUTPUT)
    args = parser.parse_args()
    manifest_path = PACKAGE / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    records = {item["id"]: item for item in manifest["records"]}
    if (set(records) != EXPECTED_IDS or len(records) != len(manifest["records"]) or
            any(item["capacity"] != 4 for item in records.values())):
        raise ValueError("Section 5.3 C4 run coverage mismatch")
    for version in ("full_executable", "ef_audit_executable"):
        entry = manifest[version]
        if digest(ROOT / entry["path"]) != entry["sha256"]:
            raise ValueError(f"Executable hash mismatch: {version}")
    snapshot = manifest["ef_audit_executable"]
    if digest(ROOT / snapshot["source_snapshot"]) != \
            snapshot["source_snapshot_sha256"]:
        raise ValueError("Audit source snapshot hash mismatch")
    case = json.loads((ROOT / manifest["base_case_manifest"]).read_text(
        encoding="utf-8"))["cases"]["R28-N5-F50-C4"]
    for relative, expected in case["dataset_files_sha256"].items():
        if digest(ROOT / relative) != expected:
            raise ValueError(f"Base dataset changed: {relative}")
    if digest(ROOT / "solverCfg.txt") != case["solver_config_sha256"]:
        raise ValueError("Solver configuration changed")
    for kind in ("dwc", "battery"):
        for factor in FACTORS:
            if factor != "1":
                verify_variant(f"R28_N5_{kind}{factor}",
                               factor.replace("p", "."), kind)
    runs = {name: load_run(item) for name, item in records.items()}
    output_dir = args.output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    export_all(runs, digest(manifest_path), output_dir)


if __name__ == "__main__":
    main()
