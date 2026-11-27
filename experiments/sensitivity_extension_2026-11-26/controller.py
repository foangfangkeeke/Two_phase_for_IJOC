"""Run the additional sensitivity cases using the archived solver launch protocol."""
import csv
import json
import os
from pathlib import Path
import sys
import time

import psutil

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "scripts" / "analysis"))
import tariff_spread_experiment as archived

# The archived EF jobs used up to 11,584,299,008 bytes of private memory.
# Leave the original 4 GiB reserve and round the admission threshold up.
EF_MIN_AVAILABLE = 15 * 2**30


def summarize(tasks, completed, baseline_no_dwc):
    results = {item["name"]: item for item in completed}
    rows = []
    for task in tasks:
        if task["arm"] != "full" or task["name"] not in results:
            continue
        full = results[task["name"]]
        if task["family"] == "dwc":
            no_dwc = baseline_no_dwc
        else:
            ef_name = task["name"].removesuffix("_full") + "_ef"
            if ef_name not in results:
                continue
            no_dwc = results[ef_name]
        dwc_cost = full["ub"] if full["has_solution"] else None
        no_dwc_cost = no_dwc["ub"] if no_dwc["has_solution"] else None
        rows.append({
            "family": task["family"], "factor": task["factor"],
            "no_dwc_incumbent": no_dwc_cost, "dwc_incumbent": dwc_cost,
            "no_dwc_minus_dwc": round(no_dwc_cost - dwc_cost, 6)
            if dwc_cost is not None and no_dwc_cost is not None else None,
            "selected_dwc_links": full.get("selected_links"),
            "no_dwc_status": no_dwc["status"], "dwc_status": full["status"],
        })
    fields = ("family", "factor", "no_dwc_incumbent", "dwc_incumbent", "no_dwc_minus_dwc",
              "selected_dwc_links", "no_dwc_status", "dwc_status")
    temporary = ROOT / "paired-results.tmp"
    with temporary.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    os.replace(temporary, ROOT / "paired-results.csv")


def main():
    plan = json.loads((ROOT / "runset.json").read_text(encoding="utf-8"))
    state = json.loads((ROOT / "state.json").read_text(encoding="utf-8"))
    if state["status"] != "PREPARED":
        raise RuntimeError(f"Unexpected initial state: {state['status']}")
    with (ROOT / "controller.lock").open("x", encoding="utf-8") as lock:
        lock.write(str(os.getpid()) + "\n")
    state["controller"] = {"pid": os.getpid(), "create_time": psutil.Process().create_time()}
    state["status"] = "RUNNING"
    archived.write_json(ROOT / "state.json", state)

    try:
        archived.verify_base()
        if any(process.info["name"] == "wireless.exe" for process in psutil.process_iter(["name"])):
            raise RuntimeError("A wireless solver is already running")
        tasks = plan["tasks"]
        done = {item["name"] for item in state["completed"]}
        pending = [task for task in tasks if task["name"] not in done]
        while pending:
            available = psutil.virtual_memory().available
            task = next((item for item in pending
                         if item["arm"] == "full" or available >= EF_MIN_AVAILABLE), None)
            if task is None:
                state["status"] = "WAITING_FOR_EF_MEMORY"
                state["available_bytes"] = available
                archived.write_json(ROOT / "state.json", state)
                time.sleep(30)
                continue

            state["status"] = "RUNNING"
            arm = task["arm"]
            data = task["data"]
            variant = ROOT / "data" / f"{data}_data" / "globalCfg.txt"
            if archived.sha(variant) != task["input_sha256"]:
                raise RuntimeError(f"Variant configuration changed: {variant}")
            wireless = int(arm == "full")
            binary = ROOT / plan["binaries"][arm]["path"]
            result = archived.execute(
                ROOT, state, task["name"], binary,
                archived.args(arm, data, wireless), arm, data, wireless, memory_guard=arm == "ef",
            )
            if result["exit_code"] != 0 and not result["external_memory_guard"]:
                raise RuntimeError(f"{task['name']} exited with {result['exit_code']}")
            if result["status"] == "UNRECORDED":
                raise RuntimeError(f"{task['name']} did not record a terminal status")
            if result["has_solution"] and result["ub"] is not None:
                fixed = archived.make_plan(Path(result["raw_log"]), ROOT / "runs" / task["name"] / "final.plan")
                result["plan"] = str(fixed)
                result["selected_links"] = sum(
                    line.startswith("facility ") for line in fixed.read_text(encoding="utf-8").splitlines()
                )
                archived.write_json(ROOT / "runs" / task["name"] / "result.json", result)
            pending.remove(task)
            state["pending"] = [item["name"] for item in pending]
            archived.write_json(ROOT / "state.json", state)
            summarize(tasks, state["completed"], plan["baseline_no_dwc"])

        state["status"] = "FINISHED" if all(row["has_solution"] for row in state["completed"]) else "FINISHED_WITH_INCOMPLETE_PAIRS"
        state["finished_utc"] = archived.utc()
        archived.write_json(ROOT / "state.json", state)
    except Exception as error:
        state["status"] = "FAILED"
        state["error"] = str(error)
        archived.write_json(ROOT / "state.json", state)
        raise


if __name__ == "__main__":
    main()
