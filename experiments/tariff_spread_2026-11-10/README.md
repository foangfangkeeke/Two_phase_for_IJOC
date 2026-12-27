# Day and night electricity prices

The sensitivity figure uses five price spreads from this archive. For each
spread the two prices have the same mean. The baseline uses the existing
Section 5.3 plans and logs. The other four pairs each contain one Full run
with DWC and one EF run without DWC. The [additional four spreads](../sensitivity_extension_2026-11-26/)
complete the series.

Each input stores only the changed price configuration and its source
information. The remaining files come from R28_N5. The published manifest
records the launch arguments, executable hashes and original start times.
The plot reads the original objective values from paired_results_portable.csv
and the battery choices from the corresponding plans.

Run `python -B scripts/analysis/tariff_spread_experiment.py verify` in the repository
root to check all five pairs. For a fresh run use the same command with
`prepare` in a clean checkout. Then use `run <package directory>` with the
printed path and a valid COPT license.
