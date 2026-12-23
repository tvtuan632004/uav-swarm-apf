# T17 — S4 "closed", S4 passage columns, setup of the second and last tuning round

- Spec + tests + code: Claude (user authorization for this task only) · Review: Codex
- Tests: `tests/test_t17_s4_closed.py`
- Files: `scenarios/generate.py` (variant), `metrics/passage.py` (new), `experiments/runner.py`
  (columns), `configs/tuning/search2.yaml`, `configs/experiments/t17-trial.yaml`.
- No change to controllers, gains, defaults, the existing S4, the score, existing tests,
  `configs/tuning/search.yaml`, `scripts/pilot.py` or `paper/main.tex`.
- Decision: D020 (PROPOSED). D019 stays reserved for T13h.
- Done when: all tests pass, ruff clean, the 48-run trial (§4) is reported.

Background: in tuning round one (D018) the tuned B4, b4-17, reached S4 success partly by
flying around the end of the entrance wall, which extends only 6 m beyond the formation.
main.tex (Table "Evaluation scenarios") defines S4 as a corridor narrower than the formation,
probing squeezing. The current S4 stays; a closed variant is added and both are reported.

## 1. Scenario S4, variant "closed"

- `VARIANTS["S4"] = (None, "closed")`. The default stays `None`. With it, every S4 scenario
  (fixed and random geometry) is bit-for-bit unchanged.
- Same rng stream: the scenario rng of `("S4", "closed")` is keyed exactly as `("S4", None)`.
  The draws are therefore identical: none before the start noise for fixed geometry; width,
  length, dx, dy for random geometry; then the start noise. Same seed means same corridor,
  starts and slots.
- Only difference: each side of the entrance wall gets an extension, appended after the S4
  obstacles and shifted with them by (dx, dy). Its cylinders run, at the entrance-wall x
  with spacing ≤ `wall_pitch`, from `y_out + pitch` to `max(y) + closed_wall_extent` on the
  +y side, and from `−y_out − pitch` to `min(y) − closed_wall_extent` on the −y side.
  - `y_out` is the end of the open wall: half the y-spread of the nominal starts and slots,
    plus `wall_extent`.
  - max(y) and min(y) are taken over the nominal starts and slots.
  - The new `GeneratorParams.closed_wall_extent` is 30 m.
  - So the S4 obstacle list is a prefix of the S4-closed list, and before the shift the wall
    reaches 30 m beyond the outermost agent on each side. An even-N wedge is asymmetric in y,
    so the wall is measured from the outermost agent, not from the half-width.
  - `ValueError` if an extension would be shorter than one pitch.
- The extension lies at the entrance-wall x, which is ≥ 2.5 m from every nominal start
  (T13g). The start-noise loop therefore accepts the same draws, and p0 is identical (tested).
- Name `S4-closed-<formation>-N<n>-s<seed>`; cell id `S4-closed/N5/wedge/a5/rg`.
- `scripts/pilot.py` is not changed. Its cases, including the default S4, stay as they are.
  S4-closed runs through the runner (`variant: closed` in a cell).

## 2. S4 passage columns (`uavapf.metrics.passage`)

Entrance wall from the obstacles, `entrance_wall(obstacles) -> EntranceWall`:
- `x`: the smallest cylinder axis x. Every entrance-wall cylinder, and the first cylinder of
  each corridor wall, lies at that x (within 1e-9 m).
- In that plane, sort the axis y values. The opening is the largest gap between neighbours:
  the corridor, w + 2r ≥ 4 m, while every other gap is ≤ pitch = 0.8 m < 2r.
  - `y_centre` is the middle of that gap.
  - `half_opening` is half the gap minus r. This is w/2, the free half-width.
  - `y_low` and `y_high` are the outermost axis values ∓ r, the outer surfaces of the wall
    ends.
- `ValueError` unless the obstacles are cylinders of one radius with ≥ 4 in that plane.

Per agent, `passage_labels(p, wall)` with p of shape (K, N, 3):
- side_k = (x_k ≥ wall.x). A crossing is a step k → k+1 where the side changes, in either
  direction. y at the crossing is linear between the two samples:
  y_k + (wall.x − x_k)(y_{k+1} − y_k)/(x_{k+1} − x_k).
- No crossing: "never". Otherwise the last crossing decides:
  - |y − y_centre| < half_opening: "through";
  - y < y_low or y > y_high: "around";
  - otherwise "inside", which means in the wall material.
- Direction is not used. For example, an agent whose last crossing goes back through the
  opening to the start side is "through".
- "inside" would need the agent to reach the wall's axis plane inside an obstacle. A clearance
  ≤ 0 is a collision and stops the run, and the material between the surface and the plane
  is ≥ 0.3 m deep. That takes a step longer than 0.3 m, which the scenario step sizes do not
  allow. "inside" is counted in no column.
- `passage_counts(p, wall)` → `{"through", "around", "never"}` agent counts.

Runner rows get three columns, `s4_through`, `s4_around` and `s4_never`:
- int agent counts for every S4 cell (both variants, fixed or random geometry), computed on
  the stored trajectory (every step);
- null for other scenarios and in error rows.

`RunMetrics` is not changed.

## 3. Search file of round two (`configs/tuning/search2.yaml`)

It is a copy of `search.yaml`: same methods, ranges, `sobol_seed`, `configs_per_method`, keep
values (8, 1) and score. Only these change:
- name `tuning2` and the description;
- cells for stages 1–2: S1-medium, S2, random S4 and random S4-closed, each with N = 5 and 10,
  wedge, a_max = 5;
- validation adds random S3-line with N = 10, as before;
- seeds: stage 1 116–119, stage 2 120–131, validation 300–331. None of them was used in
  round one (100–115, 200–231).

Stage 1 therefore has the same 192 configurations as round one, with the same names and
hashes. Budget per method:
- stage 1: 64 × 8 × 4 = 2048 runs;
- stage 2: 8 × 8 × 12 = 768 runs;
- validation: 9 cells × 32 seeds = 288 runs per configuration.

Stage files go to `results_root()/tuning/tuning2/`, rows to `tuning2-stage1.jsonl` and so on.
`search.yaml` is not changed.

## 4. Trial (`configs/experiments/t17-trial.yaml`)

- Configurations: apf-13 and b4-17, exactly as stage 1 of `search.yaml` generates them (same
  config hashes).
- Cells: random S4-closed with N = 5 and N = 10, and random S4 with N = 5; wedge, a_max = 5.
- Seeds 0–7, so 48 runs.
- The result is compared with the user's independent run (handoff). Nothing is tuned.

## 5. Acceptance (tests)

1. Default S4 is unchanged:
   - digests of fixed and random S4, 3 formations, taken at commit `ea3e55e`, are
     reproduced;
   - `VARIANTS["S4"][0]` is None, and `pilot.CASES` is unchanged.
2. Same seed gives the same corridor, starts and slots: p0, v0, slots, edges, sim and
   reference are equal, and the S4 obstacles are a prefix of the S4-closed ones. Checked
   over seeds 0–19, fixed and random geometry, 3 formations, N ∈ {5, 10, 20}. The extra
   cylinders lie in the entrance plane. Centre and opening are equal; the ends are > 20 m
   further out.
3. The closed wall covers every actual start and every slot by ≥ 29 m on both sides,
   measured to the outer surface of the wall ends (seeds 0–49, the same cases).
   - Exactly: 30 m + r ± dy beyond the outermost nominal start or slot, with |dy| < 1 m.
   - In the plane, only the opening is a gap ≥ 2r; elsewhere the cylinders overlap.
4. `entrance_wall` equals the generator's construction:
   - fixed geometry: x, centre, opening and both ends;
   - random geometry: centre = dy and opening = w/2, read from the two exit cylinders.
   - It refuses spheres, mixed radii and fewer than 4 cylinders in the plane.
5. Labels on hand-made trajectories:
   - through, around on each side, never;
   - back and forth: around then through, through twice, through back to the start side,
     through then around, around twice;
   - inside the wall, and a start on the far side;
   - interpolation: the same step shifted so that the crossing lies in the opening or in
     the wall, where using either sample would be wrong;
   - a sample exactly on the plane, and K = 1;
   - each agent alone gives the same label as in the batch.
6. Runner:
   - an S4-closed row's counts equal `passage_counts` on the run's trajectory and wall, and
     sum to N;
   - an S2 run (not an error) and an error row have null columns.
7. `search2.yaml` differs from `search.yaml` only in name, description, cells and seeds:
   - same stage-1 configurations (names, hashes);
   - cells and seeds as in §3.
   The trial file's configurations have the stage-1 hashes.
