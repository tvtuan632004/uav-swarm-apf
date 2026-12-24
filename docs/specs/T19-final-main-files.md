# T19 — Final main experiment files

- Spec, tests and configuration: Claude (user permission in chat) · Review: Codex
- Tests: `tests/test_t19_final_main_files.py` (new), plus the snapshot edits allowed in §5
- Done when: the five `main-*.yaml` files load with 16000 planned runs and the seven hashes
  below, and `--dry-run --final` on the clean committed tree reports the same counts.

## 1. Scope

This is the last change to the main experiment before the one and only main run (D021, D022).
It adds apf-13-cap (D022) and the tuned B2 (D023) to the five files frozen in
[T18](T18-freeze-main-experiment.md) and records the final set in D024.

Out of scope: every file under `src/`, every control law, default, preset and frozen
parameter, the search files and the other experiment files. No run at a seed ≥ 1000.
`--final` is used only with `--dry-run`.

## 2. Methods

All APF configurations use base `proposed`. B1, B2 and B4 use base `defaults`. apf-13's
parameters are `attraction_cap 2.621, eta 0.1537, goal_cap 2.216, kd 1.69, kg 0.4496,
kr 0.07063, rho0 2.723` (D021).

| Name | Method | Parameters | Hash |
|---|---|---|---|
| apf-13-cap | apf | apf-13 + `saturation_cap: auto` (D022) | `69716de551560b20` |
| apf-13 | apf | as frozen (D021) | `c85adca1ad9f0842` |
| b1-48 | b1 | as frozen (D021) | `19de63396dc55949` |
| b2-28 | b2 | `c1_alpha 0.8136, c1_beta 258.8, c1_gamma 1.507, d_obs 0.4413` (D023 tuning) | `4129e57011f9bfcb` |
| b4-17 | b4 | as frozen (D021) | `74667b54203b58f9` |
| apf-13-cap-no-gyro | apf | apf-13-cap with `kg: 0` | `45040d3bc0ebe958` |
| apf-13-cap-no-hessian-damping | apf | apf-13-cap with `kr: 0` | `b28064149e87ccc3` |

The six existing apf-13 ablations keep their parameters and hashes (T18).

## 3. Files

Seeds 1000–1099 and the cells of every file are unchanged from T18.

| File | Configurations, in this order | Cells | Runs |
|---|---|---:|---:|
| main-core | apf-13-cap, apf-13, b1-48, b2-28, b4-17 | 9 | 4500 |
| main-amax | same five | 8 | 4000 |
| main-scale | same five | 4 | 2000 |
| main-ablation | apf-13-cap, apf-13, the six apf-13 ablations in their T18 order, apf-13-cap-no-gyro, apf-13-cap-no-hessian-damping | 5 | 5000 |
| main-unsat | apf-13 (unchanged) | 5 | 500 |
| Total | | | 16000 |

main-unsat keeps only apf-13. Its description states that the caps are off at unlimited
a_max (`runner.simulate_job` computes caps only for finite `a_max`), so the file covers both
apf-13 and apf-13-cap. Descriptions cite D024.

## 4. Acceptance criteria

1. Each file loads, uses seeds 1000–1099, lists its configurations in the order of §3 and
   plans the run count of §3. The five files plan 16000 runs together.
2. Every configuration named in §2 has the listed hash in every file where it appears.
3. The five main methods (apf-13-cap, apf-13, b1-48, b2-28, b4-17) have identical method,
   base, parameters and hash in every file where they appear.
4. Every ablation variant differs from its parent in exactly one parameter. The parent of
   `apf-13-cap-<x>` is apf-13-cap; the parent of every other `apf-13-<x>` is apf-13.
   apf-13-cap itself differs from apf-13 only in `saturation_cap`.
5. Within each file, every run key (config, cell, seed) is unique.
6. At unlimited a_max the runner builds apf-13-cap and apf-13 controllers that return
   identical commands. At a finite a_max they differ.
7. Every file still refuses seeds ≥ 1000 without `--final` and writes nothing (T18 test).
8. The legacy hash snapshots of the other experiment and search files are unchanged.

## 5. Allowed edits to existing tests

Only the expected names, counts and hash snapshots of the main files may change, in
`tests/test_t18_freeze_report.py` and `tests/test_t13h_saturation_cap.py`. Any other edit
needed in an existing test is named to the user before it is made.

## 6. Trial and dry run (manual, recorded in the handoff)

- Temporary renamed copies of the five files with seed 33 only, outside the repo, results in
  a temporary `UAVAPF_RESULTS` folder: 45 + 50 + 40 + 20 + 5 = 160 runs. Report outcomes per
  file and method, any error row, the slowest wall time per file and an estimate of the full
  run time with 16 workers.
- `--dry-run --final` on the five real files from the clean committed tree.

## 7. Notes for the reviewer

- Check that no parameter of apf-13, b1-48 or b4-17 changed (hashes) and that b2-28 matches
  the D023 tuning result digit for digit.
- Check that the configuration order matches §3: the report and the primary test refer to
  configurations by name, but the order fixes the job order of the run.
