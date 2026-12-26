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
sys.path.insert(0, str(ROOT))
from manuscript.reproduce_figures import verify_tariff_evidence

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
    require(len(records) == len({r["id"] for r in records}) == 16, "planning records")
    for record in records:
        for k in ("optimization_log", "audit_log", "plan"):
            require(digest(Path(record[k])) == record[k + "_sha256"], record[k])
    verify_tariff_evidence()

    # Launcher paths and empty stderr streams are not solver runs.
    groups = [(ALGO, "logs/*.log", 57), (PLANNING, "logs/*/*.log", 30),
              (EXP / "tariff_spread_2026-11-10", "runs/*/raw.log", 12),
              (EXP / "sensitivity_extension_2026-11-26", "runs/*/raw.log", 20)]
    seen = {}

    def register(name, data):
        key = sha256(data.replace(b"\r\n", b"\n")).hexdigest()
        require(key not in seen, f"duplicate logs {seen.get(key)} and {name}")
        seen[key] = name

    for root, pattern, count in groups:
        paths = sorted(root.glob(pattern))
        require(len(paths) == count, root)
        for path in paths:
            register(path, path.read_bytes())
    runs = EVSP / "runs.zip"
    require(digest(runs) == "3d2f694a21a2b2bcbed7b3a53805db349fd18d27dda5c56b87a742a8d8f10cd3", runs)
    with ZipFile(runs) as z:
        logs = [k for k in z.namelist() if k.endswith("/solver.log")]
        require(len(z.namelist()) == 54 and len(logs) == 27, runs)
        for name in logs:
            register(name, z.read(name))
    print(f"Verified {len(seen)} distinct solver logs, including 27 in runs.zip.")


def run(script, *arguments):
    result = subprocess.run([sys.executable, "-B", "scripts/" + script + ".py", *arguments],
                            stdout=subprocess.PIPE, text=True, check=True)
    if script != "analysis/export_section53":
        print(result.stdout, end="")


def verify_exports():
    tables = read(PLANNING / "exports/export_manifest.json")["tables"]
    with TemporaryDirectory() as folder:
        run("analysis/export_section53", "--output-dir", folder)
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
    run("analysis/run_sensitivity_extension", "verify")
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
