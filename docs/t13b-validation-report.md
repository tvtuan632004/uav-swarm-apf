# T13b validation — 2026-11-16

## Verdict

**Not complete.** The 17 tracking tests and all 312 tests pass without failures or skips,
and lint and formatting pass. The fresh pilot has an APF collision in S1 at 5 m/s²,
contrary to the T13b acceptance criterion. The paper and D010 also disagree. The pilot
is a small, untuned sample, not the final experiment.

## Scope and findings

- `control/reference.py`: minimum-jerk position, derivatives, speed/acceleration
  duration bounds, endpoints and zero-distance case match the specification; the
  tracking suite exercises these, including finite differences.
- `control/tracking.py` and `control/apf.py`: moving attraction and gyro goal,
  feed-forward acceleration, velocity error, final-slot T1 factor and final-slot Morse
  distances match D009/D010 and the spec. Static-path equivalence and obstacle cases
  pass. The T1 choice conflicts with the paper, as described below.
- `control/reset.py`: position and reset direction use the current slot, the speed
  criterion uses absolute velocity. `baselines/khatib.py` uses the same path and
  feed-forward/relative velocity for B1. The tracking tests pass.
- `scenarios/io.py` and `scenarios/generate.py`: strict reference block, round trip,
  S1–S4 moving centre, S5 static slots and duration-plus-settling rule are implemented.
- `metrics/run.py:102`: the last *logged* moving slot is not necessarily the final
  destination when a run stops early. Added optional `final_slots` to measure completion
  against the actual destination; callers without it retain the specified last-sample
  convention. `scripts/pilot.py:66` passes the final slots. A synthetic early-stop
  check confirms that staying at the moving slot does not count as reaching a distant
  final slot.
- `scenarios/run.py:90`: the runner previously never evaluated tracking metrics as the
  T13b spec requests. It now returns `RunResult.metrics`, evaluating the sampled moving
  slots and the actual final slots. The reproduced S1 run exercises this path.
- No existing tests, dependencies, lockfile, paper, or decisions were edited.

## Tests

- `uv sync --locked`: passed.
- `uv run --locked pytest -q tests/test_t13b_tracking.py`: 17 passed, 0 failed, 0 skipped.
- `uv run --locked pytest -q`: 312 passed, 0 failed, 0 skipped after changes.
- `uv run --locked ruff check .` and `uv run --locked ruff format --check .`: passed.
- Initial sandboxed full suite: 294 passed, 18 setup errors, due to Windows denying
  access to `.pytest_tmp/codex/pytest-of-Admin`; rerun with approved access passed.
  All uv/test commands used the isolated `.venv-codex` and Codex temp root.

## Fresh pilot

`uv run --locked python scripts/pilot.py --seeds 3 --n 5 10 --workers 2` after the
changes produced 168 distinct rows in
`C:\Setup\UAV-T13b-validation-final-20261116\pilot\pilot.csv`. There are six runs
per cell (N=5,10 × seeds 0,1,2). Success and collision are fractions of all runs;
formation error is the mean time-averaged tracking error over collision-free runs;
maximum speed is the maximum over **all** runs, including numerical blow-ups. `—`
means no collision-free runs. `inf` means no acceleration cap.

| Scenario | a_max (m/s²) | Method | Runs | Success | Collision | Formation error (m) | Max speed (m/s) |
|---|---:|---|---:|---:|---:|---:|---:|
| S1-medium | 5 | APF | 6 | 1/6 | 1/6 | 4.94 | 5.53 |
| S1-medium | 5 | B1 | 6 | 2/6 | 4/6 | 0.37 | 2.93 |
| S1-medium | ∞ | APF | 6 | 1/6 | 0/6 | 4.47 | 6.02 |
| S1-medium | ∞ | B1 | 6 | 2/6 | 4/6 | 0.36 | 2.85 |
| S2 | 5 | APF | 6 | 5/6 | 0/6 | 0.19 | 1.50 |
| S2 | 5 | B1 | 6 | 0/6 | 0/6 | 0.21 | 1.50 |
| S2 | ∞ | APF | 6 | 5/6 | 0/6 | 0.19 | 1.50 |
| S2 | ∞ | B1 | 6 | 0/6 | 0/6 | 0.21 | 1.50 |
| S3-line | 5 | APF | 6 | 6/6 | 0/6 | 0.44 | 5.16 |
| S3-line | 5 | B1 | 6 | 4/6 | 2/6 | 0.51 | 6.63 |
| S3-line | ∞ | APF | 6 | 6/6 | 0/6 | 0.44 | 5.16 |
| S3-line | ∞ | B1 | 6 | 5/6 | 1/6 | 0.47 | 6.97 |
| S3-u | 5 | APF | 6 | 0/6 | 0/6 | 7.20 | 1.93 |
| S3-u | 5 | B1 | 6 | 0/6 | 0/6 | 6.64 | 1.50 |
| S3-u | ∞ | APF | 6 | 0/6 | 0/6 | 7.20 | 1.93 |
| S3-u | ∞ | B1 | 6 | 0/6 | 0/6 | 6.64 | 1.50 |
| S4 | 5 | APF | 6 | 3/6 | 0/6 | 3.42 | 7.00 |
| S4 | 5 | B1 | 6 | 0/6 | 0/6 | 4.49 | 1.91 |
| S4 | ∞ | APF | 6 | 3/6 | 0/6 | 3.38 | 7.60 |
| S4 | ∞ | B1 | 6 | 0/6 | 0/6 | 4.49 | 1.91 |
| S5-groups | 5 | APF | 6 | 3/6 | 3/6 | 7.51 | 7.76 |
| S5-groups | 5 | B1 | 6 | 3/6 | 3/6 | 4.93 | 8.00 |
| S5-groups | ∞ | APF | 6 | 3/6 | 3/6 | 6.14 | 1.47e26 |
| S5-groups | ∞ | B1 | 6 | 3/6 | 3/6 | 3.97 | 8.96 |
| S5-swap | 5 | APF | 6 | 1/6 | 5/6 | 3.81 | 5.24 |
| S5-swap | 5 | B1 | 6 | 0/6 | 6/6 | — | 4.47 |
| S5-swap | ∞ | APF | 6 | 6/6 | 0/6 | 3.14 | 5.03 |
| S5-swap | ∞ | B1 | 6 | 0/6 | 6/6 | — | 4.57 |

## Failure diagnosis

- The **only APF S1–S4 collision at 5 m/s²** is S1-medium, N=10, seed=0.
  Independent `run_scenario` reproduction saves `trajectory.npz`, `xy.png`, and
  `diagnosis.json` under `C:\Setup\UAV-T13b-validation-final-20261116\s1-medium-n10-seed0`.
  The first logged contact is at 22.19 s: agent 9, obstacle 7 (zero-based), clearance
  −0.00423 m. Minimum pair distance at contact is 1.487 m; over the whole run it is
  1.058 m (> 0.5 m threshold). The contacting agent's speed is 1.986 m/s, with radial
  velocity −0.481 m/s; its logged acceleration is at the 5 m/s² cap. It is saturated
  throughout the last logged second and 7.25% of its logged samples overall; the
  swarm-average time-weighted saturation fraction is 0.93%. At contact the clamped
  raw command is approximately 2.90e15 m/s², so it is not a physically meaningful
  unconstrained post-contact estimate. The same seed and N without saturation has
  minimum clearance 0.931 m and no collision, although it still fails the mission.
  This supports a saturation/parameter limitation, not proof of a unique cause; the
  implementation review found no independent T13b controller formula bug, and the
  paper's safety guarantee is conditional on a sufficient acceleration bound.
- S3-u: all six APF runs at each cap avoid collision but none reaches the final
  formation; all are mission failures. B1 also fails all six at each cap.
- S5-groups, unsaturated APF, N=10, seeds 0,1,2: all collide with maximum speeds
  approximately 1.35e14, 1.81e21 and 1.47e26 m/s respectively. These are numerical
  blow-ups, not credible physical speeds; S5 is an additional static-slot check.

## Open paper/spec inconsistency and acceptance

`paper/main.tex:412` defines g_i using p_i* and the moving-formation remark at
`paper/main.tex:789`–`797` treats U_r as depending on moving slots. D010 and
`docs/specs/T13b-tracking.md` instead fix the T1 factor at the final slot; code does
so at `src/uavapf/control/apf.py:235`. Therefore the paper's stated moving-U_r cross
term is not the one for the implemented D010 potential. The paper and D010 were not
changed; reconcile them before claiming the paper formula covers this implementation.
Also the spec's prototype rationale claims 0% S1–S4 collisions while the detailed
prototype table in `docs/pilot-2026-10-11.md` reports S1 17%; the fresh run confirms
1/6, not zero.

Acceptance tests 1–9, including 3b and 3c: **passed** (17 tests). Static equivalence,
scenario/metrics integration and checks: **passed**, subject to the paper conflict.
Pilot criterion APF S1–S4, a_max=5, zero collisions: **not met** (1/30). The S3-u
mission failures remain open independently of collision safety. Next: have the paper
owner resolve D010 versus Remark 2 and investigate the S1 saturated case without
changing seeds, thresholds or scenario difficulty; algorithm redesign/tuning is T17.
