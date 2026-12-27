# Planning and cost sensitivity for R28-S5-F50-C4

The two baseline plans and twelve cost variants supply Table 4, the Jurong East
figures and the planning cost sensitivity figure. The manifest links each plan
to one optimization log. The DWC baseline reuses the R-TPILS run in
[the algorithm archive](../final_2026-11-07/logs/R28-N5-F50-C4_full.log).
Each plan contains the chosen roads and five sets of 28 route battery sizes.
The optimization stopping target is a 1% relative gap.

## Cost comparison

Table 4 uses the original upper bounds. The last incumbent cost distribution in
the R-TPILS log gives the DWC cost components. The EF log gives the no-DWC
total. The fixed-plan audit of the EF solution recovers its components at
the same total. The two baseline audits also supply fleet counts, battery
capacities and charging opportunities by route. Reoptimizing the operation
of the DWC plan can change its operating cost. The audit objective does not
replace the original incumbent in the comparison.

## Reproduce the figure inputs

Run the following commands in the repository root.

```powershell
python -B scripts/analysis/export_section53.py
python -B scripts/analysis/check_planning.py
```

The exporter verifies each logged objective and design against the selected
plan. It writes `baseline_routes.csv`, `battery_cost_sensitivity.csv` and
`dwc_cost_sensitivity.csv` to `exports/` and records their checksums in
`export_manifest.json`. Use `--output-dir` to write elsewhere.

The two cost series include 50%, 75%, 100%, 125% and 150% of baseline prices.
The 100% observations reuse both baseline plans. Each installation cost
variant reuses the no-DWC EF plan. For each run, the battery cost equals
the daily battery price times the scenario-weighted sum of bus counts
multiplied by their selected route battery capacities. The sensitivity
figure also uses [the other price levels](../sensitivity_extension_2026-11-26/)
and [the electricity tariff runs](../tariff_spread_2026-11-10/).

## Inputs and versions

The shared R28-S5 timetable is in [the base dataset](../../data/R28_N5_data/).
Each directory in `inputs/` holds its price configuration and the manifest
of the price change. Run `python scripts/analysis/make_cost_case.py battery 0.75`
from the repository root to build the 75% battery price dataset, for example.
Use `dwc` to scale both the installation and inverter prices.
The optimization and audit executable paths and hashes are in `manifest.json`.
Use the archived Full executable for DWC and the archived EF/audit executable
for no-DWC optimization and fixed-plan audits.
