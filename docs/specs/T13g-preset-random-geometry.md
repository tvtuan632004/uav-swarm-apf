# T13g — "proposed" law preset, random S3/S4 geometry, arrived fraction

- Spec + tests + code: Claude (user authorization for this task only) · Review: Codex
- Tests: `tests/test_t13g_preset_random_geometry.py`. No default, gain, existing test or
  `paper/main.tex` changes. Decision: D016 (PROPOSED, random geometry). D012–D015 stay
  PROPOSED.
- Done when: all tests pass, ruff clean, the 48-run pilot below is reported.

## 1. Law preset (`uavapf.control.presets`, the only place it is defined)

```python
@dataclass(frozen=True, slots=True)
class LawPreset:
    goal_cap: float  # m, R of D013
    attraction_cap: float  # m/s², F of D015
    obstacle_damping: str  # D012
    gyro_frame: str  # D014

    def config(
        self, base: APFConfig | None = None
    ) -> APFConfig: ...  # replace goal_cap, attraction_cap
    def tracking_options(self) -> dict[str, str]: ...  # obstacle_damping, gyro_frame


PRESETS: Mapping[str, LawPreset]  # read-only; exactly {"proposed": ...}


def law_preset(name: str) -> LawPreset: ...  # unknown name -> ValueError
```

`"proposed"` = goal_cap 1.5, attraction_cap 2.0, obstacle_damping "absolute", gyro_frame
"absolute". `config(base)` keeps every other field of `base` (default `APFConfig()`).
Defaults of `APFConfig` and `TrackingController` do not change.

`scripts/pilot.py --preset proposed` uses these four values. Giving `--preset` together with
any of `--goal-cap`, `--attraction-cap`, `--obstacle-damping`, `--gyro-frame` is a usage
error (argparse exit code 2, before any run). Without `--preset` the old defaults apply
(absolute, inf, relative, inf). CSV gains column `preset` ("" without one).

## 2. Random geometry (`GeneratorParams.random_geometry: bool = False`)

False: every scenario S1–S5 is bit-for-bit unchanged (no extra rng draw). True: only S3 and
S4 change; S1, S2, S5 are identical to False. The draws use the existing scenario rng,
after the fixed layout and before the start noise, in exactly this order (U = rng.uniform,
metres; ranges are new `GeneratorParams` fields with these defaults):

| case | draws, in order |
|---|---|
| S3-line | radius U(1, 2), dx U(−3, 3), dy U(−1, 1) |
| S3-u | depth U(3, 5), extra width U(2, 4), dx U(−2, 2), dy U(−0.5, 0.5) |
| S4 | corridor width U(max(3, 0.5 W), 0.8 W), length U(4, 10), dx U(−2, 2), dy U(−1, 1) |

W = formation width = ptp(slots_y) (as in the fixed S4). The obstacles are built by the
existing S3/S4 builders with these values in place of `s3_sphere_radius`, `u_depth`,
`u_extra_width`, the corridor width and `corridor_length`, then every obstacle is shifted by
(dx, dy) (cylinders keep z_min, z_max).

- S3: if no agent's straight path (nominal start → slot, `blocked_paths`) hits the obstacles,
  draw the whole S3 tuple again; at most `rg_max_draws` = 200 tuples, else `ValueError`.
- S4: `ValueError` (message contains "corridor") if 0.8 W ≤ max(3, 0.5 W), before any draw.
  No redraw.

`scripts/pilot.py --random-geometry` sets the flag; CSV gains column `random_geometry`.

## 3. Pilot column `arrived_fraction`

Share of agents whose distance to their FINAL slot at the last stored step is ≤ EPS_P
(0.3 m, the same comparison as success). `RunMetrics` is not changed.

## 4. Acceptance (tests)

1. Golden digests (geometry, starts, slots, sim, reference; floats rounded to 1e-9) of all
   23 (scenario, variant, formation) cases × N ∈ {5, 10} × seeds {0, 3, 7}, taken at commit
   881515e, are reproduced with default params and with `random_geometry=False`.
2. Random geometry: same seed → same scenario; S1 (3 variants), S2, S5 (2 variants)
   identical to the fixed ones; S3/S4 differ from the fixed ones.
3. Over seeds 0–199, formations wedge/line/grid, N ∈ {5, 10, 20}, for S3-line, S3-u, S4:
   obstacle sets pairwise different between seeds; starts and slots ≥ `keep_clear` (1 m)
   from every obstacle; at least one straight path blocked from the nominal start (the
   generator's criterion) and, in at least 99 % of seeds per case, from the actual start (the
   start noise can clear a grazing hit; seen in 3 of the 5400 cases, all S3-line with the
   line formation);
   S4 corridor width in [max(3, 0.5 W), 0.8 W] and < W; drawn values inside their ranges.
4. Draw order: an independent re-implementation of the draws from the same rng reproduces
   the obstacles and the start state p0 (so no draw sits between geometry and start noise).
5. S4 with 3 m < W ≤ 3.75 m (line, N = 3, spacing 1.8 m): fixed works, random raises.
6. The preset gives the same control output as the explicit options (tracking and static).
7. Pilot CLI: `--preset` with a law flag exits with code 2; `arrived_fraction` helper.
