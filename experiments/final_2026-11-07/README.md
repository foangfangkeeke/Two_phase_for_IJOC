# Algorithm experiments

Run `python -B scripts/analysis/check_algorithm.py` from the repository root
to reconstruct Table 2 and the algorithmic appendix.

The 45 main comparisons, four VI comparisons and 16 Phase 2 comparisons
reuse eight runs. Each of the 57 runs has one solver log under `logs/` and
one original controller record under `records/`. Total runtimes use the
controller's `actual_wall_seconds`. Iteration and phase times use the solver
clock. Four EF runs reached the external memory limit before reporting
bounds. The corresponding entries remain blank.

`cases.json` identifies the 14 cases. Each record gives the original
`arguments`, source commit and executable hash. Use the repository-relative
binary and matching source snapshot in `manifest.json` under `source_versions`.
The historical paths in controller records refer to the original runs.
The archived builds are 7d932b9 (33 runs) and c29cdc5 (24 runs). The latter
adds search logging for R28 TPILS and R-TPILS. Both builds use COPT 8.0.7.

Each source archive contains the original src directory, CMakeLists.txt
and solverCfg.txt from the indicated commit. Packaging excludes preliminary
experiment lists. The binaries and the files used to build them are unchanged.
