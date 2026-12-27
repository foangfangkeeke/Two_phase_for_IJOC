# Replaying the two baseline plans in Section 5.3

Each plan fixes the equipped roads and the battery capacities for the five
scenarios. The two audit logs report the corresponding operating costs and
charging opportunities. Table 4 uses the original optimization bounds. The
no-DWC audit recovers the cost components at the same objective. The DWC
audit can improve the operating cost for the fixed decisions.

The [planning archive](../experiments/section53_2026-11-09/) links both plans
to their optimization and audit logs. Run `python -B scripts/verify_paper.py`
to regenerate the plans, including those used in the sensitivity figure.
Only the two baseline designs require a separate operating audit.

## Recompute operating decisions

Use the archived executable with COPT 8.0.7 from the repository root.
The solver writes its new logs to the local run directory.

```powershell
$package = 'experiments/section53_2026-11-09'
$solver = "$package/versions/ef_audit/wireless.exe"
python -B scripts/analysis/verify_published_case_inputs.py R28-N5-F50-C4
& $solver --alg plan-audit --data R28_N5 --scenario-count 5 --scenario-start 0 --cap 4 --battery-step 50 --dwc-top-n 50 --energy-scale 1.0 --facility-cost-scale 1.0 --wireless-option 1 --analysis-plan "$package/plans/C4_DWC.plan"
& $solver --alg plan-audit --data R28_N5 --scenario-count 5 --scenario-start 0 --cap 4 --battery-step 50 --dwc-top-n 50 --energy-scale 1.0 --facility-cost-scale 1.0 --wireless-option 0 --analysis-plan "$package/plans/C4_noDWC_EF.plan"
```

## Log fields and extraction

Each `Plan audit ...: { ... }` line contains a JSON object. Read only lines with these prefixes and parse the text after the first `: ` as JSON. Require `Plan audit status: COMPLETE_OPTIMAL_RECOURSE` for the primary plan charts.

```python
import json
from pathlib import Path

labels = {"Plan audit source", "Plan audit facility", "Plan audit scenario",
          "Plan audit route", "Plan audit station", "Plan audit route_station",
          "Plan audit total"}
records = {label: [] for label in labels}
for line in Path("path/to/plan-audit.log").read_text(encoding="utf-8").splitlines():
    label, separator, payload = line.partition(": ")
    if separator and label in records:
        records[label].append(json.loads(payload))
```

| Prefix | Fields used |
| --- | --- |
| `Plan audit source` / `facility` | Optimization log SHA256 and UB, number and names of selected DWC links, link endpoints, battery and DWC construction prices, Plug-in rate and efficiency. |
| `Plan audit scenario` | Scenario index, folder, probability, fixed-plan operating status, objective and bound. |
| `Plan audit route` | Scenario, route name/index, number of buses, battery kWh, DWC and Plug-in **available minutes**, DWC/Plug-in/night **grid-input kWh**. |
| `Plan audit station` | Scenario, station, installed plugs, summed available bus minutes, actual Plug-in grid-input kWh, equivalent plug minutes (`grid kWh / charging rate`) and energy delivered to batteries (`grid kWh × efficiency`). |
| `Plan audit route_station` | Scenario, route and station: available minutes, Plug-in grid-input kWh and equivalent minutes. The log gives totals for the route at the station. |
| `Plan audit total` | Facility, battery, daytime and nighttime costs, recomputed total, source UB and difference. |

The availability fields count timetable opportunities. Shared plugs can
limit how much of that time buses actually use. The Jurong East plots use
[separate scheduling snapshots](../manuscript/data/figure_inputs/) for
occupancy and minute-by-minute allocations.
