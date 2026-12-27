"""Replay archived paper results from the repository root without solving the MILPs."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]

EXP = Path("experiments")
ALGO = EXP / "final_2026-11-07"
PLANNING = EXP / "section53_2026-11-09"
EVSP = EXP / "evsp_2026-12-25"


def require(condition, name):
    if not condition:
        raise ValueError(f"Evidence mismatch: {name}")


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def check_archive():
    manifest = read(ALGO / "manifest.json")
    for folder, key in ((ALGO, "package_files_sha256"), (Path("."), "repository_input_files_sha256")):
        for name, expected in manifest[key].items():
            require(digest(folder / name) == expected, name)
    records = read(PLANNING / "manifest.json")["records"]
    require(len(records) == len({r["id"] for r in records}) == 14, "planning records")
    logs = {ALGO / name for name in manifest["package_files_sha256"] if name.endswith(".log")}
    require(len(logs) == 57, "algorithm logs")
    plans = {}
    for record in records:
        baseline = record["id"] in {"C4_DWC", "C4_noDWC_EF"}
        require(("audit_log" in record) == baseline, record["id"])
        for key in ["optimization_log", "plan"] + (["audit_log"] if baseline else []):
            path = Path(record[key])
            require(digest(path) == record[key + "_sha256"], path)
            if key.endswith("_log"):
                logs.add(path)
        plans[Path(record["plan"])] = Path(record["optimization_log"])
    require(len(logs) == 57 + 15, "shared C4 run and planning logs")

    run("analysis/tariff_spread_experiment", "verify")
    run("analysis/run_sensitivity_extension", "verify")
    tariff = EXP / "tariff_spread_2026-11-10"
    extension = EXP / "sensitivity_extension_2026-11-26"
    for folder, names in [
            (tariff, read(tariff / "published_manifest.json")["runs"]),
            (extension, [x["name"] for x in read(extension / "runset.json")["tasks"]])]:
        for name in names:
            subdir = folder / "runs" / name
            logs.add(subdir / "raw.log")
            plans[subdir / "final.plan"] = subdir / "raw.log"

    groups = (ALGO, PLANNING, tariff, extension, EVSP)
    for pattern, expected in (("*.log", logs), ("*.plan", set(plans))):
        actual = {p for folder in groups for p in folder.rglob(pattern)}
        require(actual == expected, f"unmatched files {actual ^ expected}")
    require(len(plans) == len(set(plans.values())) == 39, "distinct plan sources")
    with TemporaryDirectory() as folder:
        target = Path(folder) / "replayed.plan"
        for plan, log in plans.items():
            run("analysis/prepare_fixed_plan", str(log), str(target))
            require(target.read_text(encoding="utf-8") == plan.read_text(encoding="utf-8"), plan)
    print(f"Reconstructed {len(plans)} road and battery plans from the original logs.")

    seen = {}

    def register(name, data):
        key = sha256(data.replace(b"\r\n", b"\n")).hexdigest()
        require(key not in seen, f"duplicate logs {seen.get(key)} and {name}")
        seen[key] = name

    for path in sorted(logs):
        register(path, path.read_bytes())
    runs = EVSP / "runs.zip"
    require(digest(runs) == "3d2f694a21a2b2bcbed7b3a53805db349fd18d27dda5c56b87a742a8d8f10cd3", runs)
    with ZipFile(runs) as z:
        names = [k for k in z.namelist() if k.endswith("/solver.log")]
        require(len(z.namelist()) == 54 and len(names) == 27, runs)
        for name in names:
            register(name, z.read(name))
    require(len(seen) == 124, "log count")
    print(f"Verified {len(seen)} distinct solver logs, including 27 in runs.zip.")


def run(script, *arguments):
    result = subprocess.run([sys.executable, "-B", "scripts/" + script + ".py", *arguments],
                            stdout=subprocess.PIPE, text=True, check=True)
    if script not in ("analysis/export_section53", "analysis/prepare_fixed_plan"):
        print(result.stdout, end="")


def verify_exports():
    tables = read(PLANNING / "exports/export_manifest.json")["tables"]
    with TemporaryDirectory() as folder:
        run("analysis/export_section53", "--output-dir", folder)
        require(read(Path(folder) / "export_manifest.json") == read(PLANNING / "exports/export_manifest.json"),
                "planning export manifest")
        for name, info in tables.items():
            require(digest(Path(folder) / name) == info["sha256"] ==
                    digest(PLANNING / "exports" / name), name)
    print(f"Regenerated {len(tables)} planning tables from the logs.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ec6", action="store_true", help="Recompute S1/S5 bounds with out/timetable.exe")
    args = parser.parse_args()
    require(Path.cwd() == ROOT, "run from the repository root")
    check_archive()
    verify_exports()
    run("analysis/check_inputs")
    run("analysis/check_algorithm")
    run("evsp/verify_table3")
    run("analysis/check_planning")
    if args.ec6:
        for flags in ([], ["--s5"]):
            subprocess.run([ROOT / "out/timetable.exe", *flags], check=True)
        run("evsp/reproduce_ec6")
        for name in ("H_by_route.csv", "comparison.csv", "comparison_S5.csv"):
            generated = Path(name) if name == "H_by_route.csv" else Path("outputs/evsp_ec6") / name
            require(generated.read_text(encoding="utf-8-sig") ==
                    (EVSP / name).read_text(encoding="utf-8-sig"), name)
        print("Recomputed the S1 route bounds and all 18 S1/S5 analytical loss bounds.")
    print("All requested checks passed.")


if __name__ == "__main__":
    main()
