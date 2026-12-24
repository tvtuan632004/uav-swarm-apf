# T16 — Experiment runner, equal-budget tuning setup, statistics report

- Spec + tests + code: Claude (user authorization for this task only) · Review: Codex
- Tests: `tests/test_t16_runner.py`, `tests/test_t16_tuning_stats.py`; T16a fixes:
  `tests/test_t16a_fixes.py` (§6).
- Files: `src/uavapf/experiments/` (spec, runner, tuning, stats, report);
  `scripts/run_experiment.py`, `scripts/make_tuning.py` and `scripts/report_experiment.py`;
  `configs/tuning/search.yaml` (the search file); `configs/experiments/t16-trial.yaml`
  (the step-6 trial).
- No change to `paper/main.tex`, existing tests, gains, defaults or `scripts/pilot.py`.
- Decision: D018 (PROPOSED): seed split, budget, ranges, score.
- Done when: all tests pass, ruff clean, the 48-run trial is reported with an interruption
  and a resume, and wall times of the tuning stages are estimated (not run).

## 1. Experiment file (YAML)

```yaml
name: t16-trial              # [A-Za-z0-9][A-Za-z0-9_.+-]*, also the output file name
description: free text       # optional
search_digest: 8b8a28408654700f  # optional; written by make_tuning.py (T16a, §6)
seeds: {first: 0, last: 15}  # inclusive, 0 <= first <= last
configs:
  - name: proposed           # same pattern, unique
    method: apf              # apf | b1 | b2 | b4 (b2: T14)
    base: proposed           # apf: defaults | any key of control.PRESETS; b1, b4: defaults
    params: {eta: 0.5}       # overrides, optional
cells:
  - {scenario: S4, n: 5, formation: wedge, a_max: 5, random_geometry: true}
```

- Cell keys: `scenario` (S1–S5), `n` (int ≥ 1) and `a_max` (number > 0 or `inf`/`.inf`,
  meaning unsaturated) are required. `variant` (default: the scenario's first variant,
  `scenarios.generate.VARIANTS`), `formation` (default `wedge`), `random_geometry` (default
  false) and `dt` (step-size override in s, default null = scenario value; like
  `pilot.py --dt`) are optional. Cells must be unique by their id.
- Cell id: `S4/N5/wedge/a5/rg`. It is built from the pilot scenario name (`S1-medium`,
  `S2`, `S3-line`, …), then `N{n}`, the formation and `a{a_max:g}` (`ainf` when unsaturated).
  `/rg` is added for random geometry and `/dt{dt:g}` when `dt` is given.
- Unknown keys at any level are errors. So are unknown parameter names and parameters given
  to the wrong method.
- Parameters per method (the "full parameters" stored in every row):
  - apf: every `APFConfig` field, plus `obstacle_damping` and `gyro_frame`. The base
    "defaults" is `APFConfig()` with obstacle damping "absolute" and gyro "relative" (the
    pilot defaults). A preset base uses `LawPreset.config` and `LawPreset.tracking_options`.
  - b1: every `KhatibConfig` field.
  - b2: every `OlfatiSaberConfig` field (T14, base "defaults" only).
  - b4: every `HOCBFConfig` field.
- `d_min` cannot be overridden. It is the scenario's collision distance (0.5 m), used by
  both the controller and the collision metric, as in the pilot.
- Values are coerced to the field type: a float field takes int or float (and the string
  `inf`); an int field takes only int; a str field takes only str. Booleans are rejected.
  Every configuration is built once while parsing, so invalid values (for example
  rho1 ≥ rho0) are errors before any run.
- Config hash: the first 16 hex digits of
  `sha256(json.dumps({"method": m, "params": full_params}, sort_keys=True, separators=(",", ":")))`.
  It does not depend on the name, the base or the YAML spelling (`eta: 1` = `eta: 1.0`).

## 2. Runner (`uavapf.experiments.runner`)

One job = (config, cell, seed). A run reproduces `scripts/pilot.py::one_run` exactly:
- The scenario is `make_scenario(scenario, n, seed, variant, formation, params)`, with
  `GeneratorParams(a_max, random_geometry)` and the default controller. The geometry
  therefore does not depend on the configuration.
- apf: `TrackingController` when there is a reference, else `APFController`, with
  `StallReset`.
- b1: `KhatibController(config, path)`, no reset.
- b4: `HOCBFController(HOCBFConfig(d_min=scenario d_min, …), path, a_max)`, no reset.
- The stop rule is collision, or all agents within EPS_P = 0.3 m with every speed below
  0.05 m/s. The metrics are `evaluate_run` with `final_slots`, plus `arrived_fraction`,
  `max_speed` and the B4 solver counters.

Row (one JSON object per line, file `results_root()/experiments/<name>.jsonl`):
- Identity: `experiment, config, config_hash, method, base, cell, scenario, variant, n,
  formation, a_max` (number or "inf"), `random_geometry, dt, seed`.
- Outcome: `outcome` (success | collision | timeout | error), `error` (message, "" if
  none), `arrived_fraction`, every `RunMetrics` field, `max_speed`.
- B4 only: `solver_failures, solver_inaccurate, max_slack, call_ms_swarm`. They are null
  for other methods.
- Timing: `wall_s` and `call_ms_swarm`. These are the only fields allowed to differ
  between repeats.
- Provenance: `params` (full, as in §1), `git_commit`, `git_dirty` (tracked or untracked
  changes, from `git status --porcelain`), `package_version`, `dependency_versions`
  (numpy, scipy, osqp).
- An exception inside a run becomes a row with outcome "error" and
  `error = "<Type>: <message>"`. In that row `success` is false and every metric is null.
  The batch continues. Error rows count as finished (the code is deterministic), as
  failures in the success rate, and as −1 in the score.
- If a worker process dies (`BrokenProcessPool`), every job that was in flight is rerun
  alone in a fresh one-worker pool. A job that kills that pool too gets the error row
  "WorkerCrash: …". At most `workers` jobs are in flight at a time.

Appending and resuming:
- Each finished row is written in the parent, then flushed and fsynced.
- On start, the existing file is read. A partial last line (from a hard kill) is dropped,
  and the file is truncated to the last newline before appending. A corrupt line anywhere
  else is an error.
- A job is finished if a stored row has the same (config, config_hash, cell, seed).
  Finished jobs are skipped.
- Refusal (`DirtyTreeError`, nothing is run; T16a) if the source tree is not clean
  (`git_dirty` true, or unknown because git failed), or if any stored row was written from
  such a tree, unless `allow_dirty` (`--allow-dirty`). `--allow-dirty` does not lift the
  commit and hash checks below.
- Refusal (`MixedResultsError`, nothing is run) if any stored row has another
  `git_commit`, or another `config_hash` for a configuration name in the file. With
  `allow_mixed`, the stored rows are kept and the jobs missing for the current
  (config_hash, cell, seed) are run. A changed configuration should get a new name.
- Seeds ≥ 1000 are refused without `final=True` (`--final`), before anything runs.
- Output goes only under `results_root()`, never to a user-given path.

Workers and threads:
- The BLAS variables (`OMP_NUM_THREADS`, `OPENBLAS_NUM_THREADS`, `MKL_NUM_THREADS`,
  `BLIS_NUM_THREADS`, `VECLIB_MAXIMUM_THREADS`, `NUMEXPR_NUM_THREADS`) are set to "1" before
  numpy is imported by the CLI, and before the pool starts.
- Workers use the "spawn" context on every OS. workers = 1 runs in the calling process.
- The rows are identical for 1 and N workers, except for timing fields and file order.

CLI: `uv run python scripts/run_experiment.py FILE.yaml [--workers N] [--dry-run]
[--allow-mixed] [--allow-dirty] [--final]`.
- `--dry-run` validates the file and prints the jobs, finished and remaining counts per
  method, and the output path. It writes nothing.
- Exit codes: 0 done, 1 refused or invalid, 130 interrupted. Rows already on disk are
  kept; rerun the same command to continue.

## 3. Tuning setup (`uavapf.experiments.tuning`, `scripts/make_tuning.py`)

Search file `configs/tuning/search.yaml`:
- `name`, `sobol_seed` (int), `configs_per_method` (a power of 2; 64);
- `methods: {apf|b1|b4: {base, space}}`. A space entry is `{low, high[, log: true]}`,
  `{choices: [...]}` or `{same_as: other}`;
- `cells`, `validation_extra_cells`;
- `stages: {stage1: {seeds, keep}, stage2: {seeds, keep}, validation: {seeds, keep}}`.

All tuning seeds must be < 1000, and the three seed ranges must be disjoint.

Sampling, per method:
- d = the number of sampled parameters (`same_as` excluded), in sorted name order.
- `qmc.Sobol(d, scramble=True, rng=np.random.default_rng([sobol_seed, crc32(method)]))`,
  then `random_base2(log2(64))` points u ∈ [0, 1)^d.
- Config k = 1…63 uses point k. Point 0 is discarded, and config 0 is the base with no
  overrides (the current default: preset "proposed", B4 defaults, B1 defaults).
- Mapping: linear low + u(high − low); log exp(ln low + u(ln high − ln low)); choices
  choices[⌊u·K⌋]; `same_as` copies the value. Values are rounded to 4 significant digits.
- Names are `<method>-<kk>` (`apf-00` … `apf-63`).

Stages (stage files and rankings go to `results_root()/tuning/<name>/`):
- Stage 1: all 64 configs per method, `cells`, seeds 100–103.
- Stage 2: the best 8 per method from the complete stage-1 rows, `cells`, seeds 104–115.
- Validation: the best 1 per method from stage 2, plus the three defaults (deduplicated),
  on `cells + validation_extra_cells`, seeds 200–231.
- Stage 2 and validation refuse an incomplete previous stage. The missing count is printed.
  They also refuse (T16a) duplicate rows for one (config, cell, seed), rows from more
  than one commit or from a dirty or unknown tree, and a previous stage file whose
  `search_digest` differs from the search file's digest (or is missing).
- Cells (stages 1–2), all wedge with a_max = 5: S1-medium, S2 and random S4, each with
  N = 5 and N = 10. Validation adds random S3-line with N = 10.
- Budget per method: stage 1 64 × 6 × 4 = 1536 runs, stage 2 8 × 6 × 12 = 576 runs.
  Validation is 7 × 32 = 224 runs per configuration.

Score, fixed in advance and the same for every method:
- per run: −1 if outcome is collision or error, else 0.5·success + 0.5·arrived_fraction;
- per configuration: the mean over cells of the mean over seeds;
- scores are compared rounded to 9 decimals (T16a): equal results summed in another seed
  order differ in the last bits, while distinct scores differ by at least 1/(20·32·7) ≈ 2e-4.
  The ranking stores the rounded score;
- ties: lower median formation error, over success and timeout runs (inf if none). After
  that, the earlier config in the stage file wins (config 00 first).

CLI: `uv run python scripts/make_tuning.py configs/tuning/search.yaml --stage 1|2|validation`.

## 4. Statistics and report (`uavapf.experiments.stats`, `.report`)

Statistics:
- Wilson 95 % interval for k successes in n runs (z = 1.959963984540054):
  - centre = (p̂ + z²/2n)/(1 + z²/n);
  - half-width = z/(1 + z²/n)·√(p̂(1 − p̂)/n + z²/4n²);
  - n = 0 gives (nan, nan).
- Exact McNemar test:
  - b = number of seeds where the reference has the event and the other config does not;
    c = the reverse;
  - p = min(1, 2·Σ_{i ≤ min(b,c)} C(b+c, i)/2^{b+c}), and p = 1 when b + c = 0.
- Holm correction for m p-values: sort them ascending, p_(i) ← min(1, max_{j ≤ i}
  (m − j + 1) p_(j)), then restore the original order.
- Paired bootstrap for the mean of d_s = af_config − af_ref over common seeds:
  - B = 10 000 resamples with replacement, `default_rng(0)`, percentile 2.5 / 97.5 %;
  - one pair gives (d, d); no pair gives (nan, nan).

Report (`scripts/report_experiment.py RESULTS.jsonl --reference NAME [--out-dir DIR]`):
- Cell table (CSV), one row per (cell, config): n, success, collision, timeout, error,
  success rate with its Wilson CI, mean arrived fraction (an error run counts as 0, T16a),
  median formation error (success and timeout runs), and the minimum clearance and
  separation over non-error runs.
- Paired table (CSV), per (cell, config ≠ reference), on the seeds present for both:
  - McNemar for success and for collision, with Holm correction within each of the two
    families, over every (cell, config). In the success test an error counts as "not
    success" (T16a); the collision test leaves pairs with an error out;
  - the arrived-fraction difference with its bootstrap CI, an error counting as 0 (T16a).
- Pair accounting: `n_pairs` (every common seed); `n_missing` (seeds present on one side
  only, from either side); `n_error_pairs` (an error on either side; left out of the
  collision test only, and counted). Nothing is dropped silently.
- The Markdown report shows both tables, plus provenance (commits, dirty flag, hashes).
- Duplicate (config, cell, seed) rows are an error.
- Output goes next to the results file, unless `--out-dir` is given.

## 5. Acceptance (tests)

1. For one apf (preset "proposed"), one b1 and one b4 job, the runner row equals
   `pilot.one_run` field by field. This covers outcome, arrived fraction, every metric,
   max speed, dt and the B4 counters; timing fields are excluded.
2. An interrupted batch (KeyboardInterrupt after 2 rows, plus a partial line) resumed with
   the same file gives the same rows as an uninterrupted batch, and skips the finished
   rows.
3. Error row: random S4 with N = 2 (the corridor is infeasible) gives outcome "error" with
   the message. The next job in the same batch still runs.
4. Refusals: another commit, and a changed config hash, without `allow_mixed`. Seeds
   ≥ 1000 without `final`. Unknown keys and unknown parameter names.
5. Workers 1 vs 2: identical rows. The workers see BLAS variables equal to "1".
6. The same search file and seed give a byte-identical stage-1 file; another seed gives a
   different file. Config 0 is the default for each method. Every value is within its
   range. Each 1-D projection of the unit points hits 63 distinct strata of width 1/64.
   Budgets per method are equal in stages 1 and 2.
7. Score, Wilson, McNemar, Holm and the paired accounting match hand-computed values.

## 6. T16a (2026-12-23): fixes before tuning

Spec + tests + code: Claude (user authorization for this task only). No change to
controllers, gains, defaults, `configs/tuning/search.yaml`, the score formula,
`scripts/pilot.py` or `paper/main.tex`.

1. Ranking compares `round(score, 9)`, then the lower median formation error, then the
   config order (§3).
2. `rank_stage` refuses duplicate rows for one (config, cell, seed), whatever their hash.
3. The runner refuses a dirty or unknown source tree, and stored rows written from one,
   unless `--allow-dirty` (§2). The commit and hash checks are unchanged.
4. Report: an error is "not success" in the success test and arrived fraction 0 in the
   cell mean and the paired difference; the error count stays in both tables (§4).
5. Stage files carry `search_digest`. `make_tuning.py --stage 2|validation` refuses a
   previous stage written from another digest (or without one), or whose rows come from
   more than one commit or from a dirty or unknown tree (§3).

Acceptance (`tests/test_t16a_fixes.py`):
1. Two configurations with equal exact scores but different float sums (same runs in
   another seed order) and different formation errors: the lower formation error ranks
   first, although float order and config order both favour the other one. A real score
   difference still wins over formation error.
2. A repeated row, and a repeated row with another hash, are refused by `rank_stage`.
3. A dirty and an unknown tree are refused (library and CLI); `--allow-dirty` runs and the
   rows record `git_dirty`. Stored dirty rows are refused on a clean tree. `--allow-dirty`
   with another commit still raises `MixedResultsError`.
4. For apf, b1 and b4, a configuration that changes every searched parameter (and, for apf,
   both law options) reaches the controller field for field: `simulate_job` is stopped
   before the first step and the controller's config equals the full parameters. The test
   fails if the b1 or b4 parameters are dropped.
5. `make_tuning.py`: a dirty row, an unknown-tree row, two commits, an edited search file
   and a stage file without `search_digest` are refused at stage 2; two commits are refused
   at validation; the clean case writes both files, each with the digest.
6. Report: an error paired with a collision is left out of the collision test, counts as
   "not success" and as arrived 0.
