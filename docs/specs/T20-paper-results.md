# T20 — Paper tables and figures from the main results

- Spec, script and tests: Claude (user permission in chat) · Review: Codex
- Tests: `tests/test_t20_paper_results.py` (synthetic files only)
- Done when: `scripts/make_paper_results.py` validates the five stored main files, reproduces
  every acceptance number of §4 and writes the tables and figures; a second run gives
  byte-identical `.tex` files.

## 1. Scope

Input (read only): `DIR/main-{core,ablation,amax,scale,unsat}.jsonl` from the main run of D024.
Output: `OUT/tables/*.tex`, `OUT/figures/*.pdf` and one `OUT/figures/*.tex` float per figure.
Out of scope: `src/`, every config, `paper/main.tex`, any experiment. The only simulation is
the re-simulation of two development-seed runs for the trajectory figure (§3).

`uv run python scripts/make_paper_results.py --results DIR --out paper`

(T23: the trajectory runs of §3 are simulated only with `--trajectories`; without it the
trajectory figure is left as it is.)

## 2. Validation (stop with exit code 1 before writing anything)

1. Row counts 4500, 5000, 4000, 2000 and 500, every line valid JSON.
2. Every row has commit `c7b4e17…` and `git_dirty` false.
3. Each file holds exactly the (config, cell) pairs of its frozen YAML, each with seeds
   1000–1099.
4. Every config name has its frozen hash (seven D024 hashes plus the six apf-13 ablations).
5. No duplicate (config, cell, seed) in a file.
6. The 1000 (config, hash, cell, seed) keys that appear in two files have identical rows,
   ignoring `experiment`, `wall_s` and `call_ms_swarm`.
7. The acceptance numbers of §4 are reproduced exactly (p and CI to the shown digits).

## 3. Outputs

Paper names: apf-13-cap Proposed, apf-13 Proposed w/o cap, b4-17 CBF-QP, b2-28 Flocking,
b1-48 Khatib APF, in this order. Tables use booktabs, no colour, and fit one IEEE column
(3.5 in) at `\footnotesize`. Cells show success/collision per 100 runs; timeouts are the rest.

| File | Content |
|---|---|
| `tables/main.tex` | 9 core cells × 5 methods, plus totals of 900 |
| `tables/tests.tex` | primary test and S1+S2 cost (D022), D021 comparison as secondary |
| `tables/amax.tex` | 8 cells × 5 methods, totals of 400 per a_max |
| `tables/scale.tex` | 4 N20 cells × 5 methods |
| `tables/ablation.tex` | 10 variants × 5 cells |
| `tables/secondary.tex` | Proposed vs CBF-QP on S1+S2 pairs where both succeed: medians of formation error, completion time, minimum obstacle clearance, control effort, RMS jerk |
| `figures/amax.pdf` | success and collision rate vs a_max (2, 3, 5) with 95% Wilson intervals, S1 N10 and S4-closed N5, five methods |
| `figures/ablation.pdf` | success and collision with Wilson intervals, S1 N10 a_max 5 and S4-closed N5, ten variants |
| `figures/trajectories.pdf` | top view of S4-closed N5 a_max 5, Proposed next to CBF-QP |

Figures: vector PDF, 3.5 in wide, all text ≥ 7 pt, Okabe–Ito colours, methods also told
apart by marker and line style. The trajectory seed is the lowest development seed ≥ 32
(D018: 0–99) at which Proposed succeeds and CBF-QP times out, found by simulating seeds in
increasing order through the runner's own `simulate_job`. Its caption calls the figure
illustrative and gives the seed.

## 4. Acceptance numbers (from the main run; stop if one differs)

- Primary, S4-closed N5 a_max 5: Proposed 88/100 vs CBF-QP 12/100, discordant 76 and 0,
  raw exact McNemar p = 2.6e-23.
- S1+S2 cost: 373/400 vs 400/400, −6.75 points, bootstrap 95% CI −9.25 to −4.25.
- D021: Proposed w/o cap 67 vs CBF-QP 12, discordant 58 and 3.
- Core totals of 900, success/collision: Proposed 661/0, w/o cap 611/0, CBF-QP 709/0,
  Flocking 449/3, Khatib 450/35.
- a_max 2 totals of 400 (same order): 372/0, 293/61, 313/0, 97/268, 113/239; a_max 3:
  377/0, 348/8, 312/0, 168/113, 204/88.
- Ablation, S1 N10 a_max 5 / S4-closed N5: relative obstacle damping 5/95 and 0/100;
  apf-13-cap-no-gyro 98/0 and 44/0; apf-13-cap-no-hessian-damping 95/0 and 91/0.
- RMS jerk, S1 N10 a_max 5, 95 pairs where both succeed: medians 2.80 with and 4.14 without
  Hessian damping, lower with it in 95 of 95.
- main-unsat: 0 collisions in 500. Proposed: 0 collisions in 2100 distinct runs.

## 5. Tests

Synthetic files only: each validation rule rejects a broken file, table content for known
counts, byte-identical output for shuffled rows, acceptance checker, figure size and minimum
font size, trajectory seed search with a fake simulator.
