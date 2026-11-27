"""Continue the parameter sweep after an interrupted process."""
from datetime import datetime
import json
from pathlib import Path
import shutil

import psutil

from controller import ROOT, archived, main


def same_process(record):
    try:
        proc = psutil.Process(record["pid"])
        return abs(proc.create_time() - record["create_time"]) < 0.01 and proc.is_running()
    except psutil.NoSuchProcess:
        return False


def resume():
    path = ROOT / "state.json"
    state = json.loads(path.read_text(encoding="utf-8"))
    assert state["status"] == "RUNNING" and state["current"]["phase"] == "RUNNING"
    assert not same_process(state["controller"]) and not same_process(state["current"])
    archived.verify_base()
    completed = {item["name"] for item in state["completed"]}
    for entry in state["completed"]:
        log = Path(entry["raw_log"])
        plan = Path(entry["plan"])
        assert entry["has_solution"] and archived.sha(log) == entry["raw_sha256"]
        assert plan.read_text(encoding="utf-8").startswith(f"source_log_sha256 {entry['raw_sha256']}\n")
    pending = [name for name in state["pending"] if name not in completed]
    name = state["current"]["name"]
    assert name == pending[0] and name not in completed
    interrupted = (ROOT / "runs" / name).resolve()
    assert interrupted.parent == (ROOT / "runs").resolve()
    stdout = (interrupted / "stdout.txt").read_text(encoding="utf-8", errors="replace")
    native, = [line.removeprefix("Log file: ").strip() for line in stdout.splitlines()
               if line.startswith("Log file: ")]
    native_log = ROOT / native
    assert not any(line.startswith("Algorithm termination: ") for line in
                   native_log.read_text(encoding="utf-8", errors="replace").splitlines()), native_log
    backup = ROOT / "interrupted" / datetime.now().strftime("%Y%m%d-%H%M%S")
    backup.mkdir(parents=True)
    shutil.copy2(path, backup / "state.json")
    shutil.copy2(native_log, backup / "native.log")
    shutil.move(str(interrupted), str(backup / name))
    (ROOT / "controller.lock").replace(backup / "controller.lock")
    state.update(current=None, controller=None, status="PREPARED", pending=pending)
    archived.write_json(path, state)
    main()


if __name__ == "__main__":
    resume()
