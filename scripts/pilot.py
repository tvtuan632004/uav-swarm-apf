"""Pilot comparison APF (T1-T4 + reset) vs B1 (Khatib) on generated S1-S5 scenarios.

NOT the paper experiment (that is T16-T18 with 500 runs per cell and tuned gains). This
is a quick sanity check with untuned Table-4 gains on a few seeds, in both saturation
regimes of D006. S1-S4 use the moving formation centre (T13b, D009) unless --static.
Writes one CSV row per run to $UAVAPF_RESULTS/pilot/pilot.csv (pilot_static.csv,
pilot_relative.csv). Each row has outcome = success | collision | timeout (T13c).
--obstacle-damping relative restores the pre-T13c law (ablation, D012). --goal-cap and
--gyro-frame select the T13e options (D013, D014); --scenarios, --methods and --a-max
restrict the grid; --tag is appended to the CSV name so runs do not overwrite each other.
--attraction-cap (T13f, D015), --seed-start and --dt (step-size override) refine it further.
--preset NAME sets all four law options at once (T13g, uavapf.control.presets; it cannot be
combined with --obstacle-damping, --goal-cap, --gyro-frame or --attraction-cap);
--random-geometry draws the S3/S4 geometry from the seed (T13g, D016).
--methods b4 adds baseline B4, the centralised HOCBF-QP (T15a, D017); --deadlock-gain and
--barrier set its k_p and barrier. Its CSV columns solver_failures, solver_inaccurate,
max_slack and call_ms_swarm (mean time of one controller call for the whole swarm, ms)
are empty for the other methods.

Run: uv run python scripts/pilot.py [--seeds 3] [--n 5 10] [--workers 2] [--static]
        [--obstacle-damping absolute|relative] [--goal-cap inf] [--gyro-frame relative]
        [--scenarios S1-medium S2 ...] [--methods apf b1] [--a-max 5 inf] [--tag NAME]
        [--attraction-cap inf] [--seed-start 0] [--dt 0.01] [--preset proposed]
        [--random-geometry] [--deadlock-gain 0] [--barrier hocbf|braking]
"""

from __future__ import annotations

import argparse
import csv
import dataclasses
import math
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from uavapf.baselines import HOCBFConfig, HOCBFController, KhatibController
from uavapf.control import PRESETS, APFController, StallReset, TrackingController, law_preset
from uavapf.metrics import collision_mask, evaluate_run, run_outcome
from uavapf.paths import ensure_dir, results_root
from uavapf.scenarios import GeneratorParams, make_scenario
from uavapf.sim import simulate

CASES = [
    ("S1", "medium"),
    ("S2", None),
    ("S3", "line"),
    ("S3", "u"),
    ("S4", None),
    ("S5", "groups"),
    ("S5", "swap"),
]
CASE_NAMES = [sid if var is None else f"{sid}-{var}" for sid, var in CASES]
EPS_P = 0.3  # m, Table 4
# law flags and their values without --preset (T13c-T13f defaults, unchanged)
LAW_DEFAULTS = {
    "obstacle_damping": "absolute",
    "goal_cap": math.inf,
    "gyro_frame": "relative",
    "attraction_cap": math.inf,
}


def arrived_fraction(p_last: np.ndarray, slots: np.ndarray, eps_p: float = EPS_P) -> float:
    """Share of agents within ``eps_p`` m of their final slot (same comparison as success)."""
    return float(np.mean(np.linalg.norm(p_last - slots, axis=1) <= eps_p))


def one_run(job: tuple) -> dict:
    (sid, variant, method, n, seed, a_max, static, damping, goal_cap, gyro, att_cap, dt) = job[:12]
    preset, random_geometry, deadlock_gain, barrier = job[12:]
    params = dataclasses.replace(GeneratorParams(), a_max=a_max, random_geometry=random_geometry)
    if static:
        params = dataclasses.replace(params, ref_speed=None)
    scn = make_scenario(sid, n, seed, variant=variant, formation="wedge", params=params)
    geo = scn.obstacle_set()
    d_min = scn.controller.d_min
    cfg = dataclasses.replace(scn.controller, goal_cap=goal_cap, attraction_cap=att_cap)
    sim = scn.sim if dt is None else dataclasses.replace(scn.sim, dt=dt)
    if method == "apf" and scn.reference is not None:
        ctrl = TrackingController(
            scn.slots,
            scn.edges,
            scn.obstacles,
            scn.reference,
            cfg,
            obstacle_damping=damping,
            gyro_frame=gyro,
        )
        reset = StallReset(ctrl)
    elif method == "apf":
        ctrl = APFController(scn.slots, scn.edges, scn.obstacles, cfg)
        reset = StallReset(ctrl)
    elif method == "b4":  # T15a / D017: centralised HOCBF-QP, no reset
        b4_cfg = HOCBFConfig(d_min=d_min, deadlock_gain=deadlock_gain, barrier=barrier)
        ctrl = HOCBFController(scn.slots, scn.obstacles, b4_cfg, scn.reference, a_max=a_max)
        reset = None
    else:
        ctrl = KhatibController(scn.slots, scn.obstacles, path=scn.reference)
        reset = None

    def stop(t, p, v):
        if bool(collision_mask(p, geo, d_min)):
            return True
        done = np.linalg.norm(p - scn.slots, axis=1).max() <= EPS_P
        return done and np.linalg.norm(v, axis=1).max() < 0.05

    t0 = time.perf_counter()
    traj = simulate(ctrl, scn.p0, scn.v0, sim, stop=stop, reset=reset)
    wall = time.perf_counter() - t0
    slots_t = ctrl.slots_at(traj.t)  # (K, N, 3) moving, (N, 3) static
    m = evaluate_run(
        traj, slots_t, geo, d_min=d_min, eps_p=EPS_P, a_max=a_max, final_slots=scn.slots
    )
    row = {
        "scenario": sid if variant is None else f"{sid}-{variant}",
        "method": method,
        "n": n,
        "seed": seed,
        "a_max": "inf" if a_max is None else a_max,
        "outcome": run_outcome(m),  # T13c: success | collision | timeout
        "goal_cap": goal_cap if method == "apf" else "",
        "gyro_frame": gyro if method == "apf" and scn.reference is not None else "",
        "attraction_cap": att_cap if method == "apf" else "",
        "dt": sim.dt,
        "preset": preset if method == "apf" else "",
        "random_geometry": random_geometry,
        "arrived_fraction": arrived_fraction(traj.p[-1], scn.slots),  # T13g
        "deadlock_gain": deadlock_gain if method == "b4" else "",
        "barrier": barrier if method == "b4" else "",
        "solver_failures": ctrl.failures if method == "b4" else "",
        "solver_inaccurate": ctrl.inaccurate if method == "b4" else "",
        "max_slack": ctrl.max_slack if method == "b4" else "",
        # mean wall time of ONE controller call for the WHOLE swarm (build + solve), ms
        "call_ms_swarm": 1e3 * ctrl.call_time / max(ctrl.calls, 1) if method == "b4" else "",
        **m.as_dict(),
        "max_speed": float(np.linalg.norm(traj.v, axis=-1).max()),
        "wall_s": wall,
    }
    return row


def build_parser() -> argparse.ArgumentParser:
    """Command-line interface; the four law flags default to None (see resolve_law)."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=3)
    ap.add_argument("--n", type=int, nargs="+", default=[5, 10])
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--static", action="store_true", help="static slots (pre-T13b)")
    ap.add_argument(
        "--obstacle-damping",
        choices=("absolute", "relative"),
        default=None,
        help="velocity in the obstacle block of D under tracking (T13c; default absolute; "
        "relative = old law)",
    )
    ap.add_argument("--goal-cap", type=float, default=None, help="R in m (T13e, D013; inf)")
    ap.add_argument(
        "--gyro-frame",
        choices=("relative", "absolute"),
        default=None,
        help="omega x e (relative, default) or omega x v (absolute) under tracking (D014)",
    )
    ap.add_argument("--scenarios", nargs="+", choices=CASE_NAMES, default=CASE_NAMES)
    ap.add_argument("--methods", nargs="+", choices=("apf", "b1", "b4"), default=["apf", "b1"])
    ap.add_argument("--a-max", nargs="+", default=["5", "inf"], help="m/s², or inf")
    ap.add_argument("--tag", default="", help="suffix of the CSV file name")
    ap.add_argument("--attraction-cap", type=float, default=None, help="F in m/s² (D015; inf)")
    ap.add_argument("--seed-start", type=int, default=0, help="first seed (then --seeds seeds)")
    ap.add_argument("--dt", type=float, default=None, help="override the step size in s")
    ap.add_argument("--preset", choices=sorted(PRESETS), default=None, help="law preset (T13g)")
    ap.add_argument(
        "--random-geometry", action="store_true", help="seeded random S3/S4 geometry (D016)"
    )
    ap.add_argument("--deadlock-gain", type=float, default=0.0, help="B4 k_p (T15a)")
    ap.add_argument("--barrier", choices=("hocbf", "braking"), default="hocbf", help="B4 barrier")
    return ap


def resolve_law(ap: argparse.ArgumentParser, args: argparse.Namespace) -> dict:
    """The four law options: from --preset, else from the flags, else LAW_DEFAULTS.

    --preset together with any individual law flag is a usage error (exit code 2).
    """
    given = [k for k in LAW_DEFAULTS if getattr(args, k) is not None]
    if args.preset is not None:
        if given:
            flags = ", ".join("--" + k.replace("_", "-") for k in given)
            ap.error(f"--preset cannot be combined with {flags}")
        p = law_preset(args.preset)
        return {
            "obstacle_damping": p.obstacle_damping,
            "goal_cap": p.goal_cap,
            "gyro_frame": p.gyro_frame,
            "attraction_cap": p.attraction_cap,
        }
    values = {k: getattr(args, k) for k in LAW_DEFAULTS}
    return {k: (LAW_DEFAULTS[k] if v is None else v) for k, v in values.items()}


def main() -> None:
    ap = build_parser()
    args = ap.parse_args()
    law = resolve_law(ap, args)
    a_maxes = [None if a == "inf" else float(a) for a in args.a_max]
    cases = [c for c, name in zip(CASES, CASE_NAMES, strict=True) if name in args.scenarios]

    jobs = [
        (
            sid,
            var,
            method,
            n,
            seed,
            a_max,
            args.static,
            law["obstacle_damping"],
            law["goal_cap"],
            law["gyro_frame"],
            law["attraction_cap"],
            args.dt,
            args.preset or "",
            args.random_geometry,
            args.deadlock_gain,
            args.barrier,
        )
        for sid, var in cases
        for method in args.methods
        for n in args.n
        for seed in range(args.seed_start, args.seed_start + args.seeds)
        for a_max in a_maxes
    ]
    name = "pilot_static.csv" if args.static else "pilot.csv"
    if args.preset is not None:
        name = name.replace(".csv", f"_{args.preset}.csv")
    else:
        if law["obstacle_damping"] != "absolute":
            name = name.replace(".csv", f"_{law['obstacle_damping']}.csv")
        if math.isfinite(law["goal_cap"]):
            name = name.replace(".csv", f"_cap{law['goal_cap']:g}.csv")
        if law["gyro_frame"] != "relative":
            name = name.replace(".csv", f"_gyro{law['gyro_frame']}.csv")
        if math.isfinite(law["attraction_cap"]):
            name = name.replace(".csv", f"_acap{law['attraction_cap']:g}.csv")
    if args.random_geometry:
        name = name.replace(".csv", "_randgeo.csv")
    if "b4" in args.methods and args.deadlock_gain != 0:
        name = name.replace(".csv", f"_kp{args.deadlock_gain:g}.csv")
    if "b4" in args.methods and args.barrier != "hocbf":
        name = name.replace(".csv", f"_{args.barrier}.csv")
    if args.dt is not None:
        name = name.replace(".csv", f"_dt{args.dt:g}.csv")
    if args.tag:
        name = name.replace(".csv", f"_{args.tag}.csv")
    out = ensure_dir(results_root() / "pilot") / name
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        rows = list(pool.map(one_run, jobs, chunksize=2))
    with Path(out).open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    print(f"{len(rows)} runs -> {out}\n")
    head = " | ".join(
        f"{m.upper() + ' succ':>8} {'coll':>5} {'tout':>5} {'e_F':>6} {'v_max':>6}"
        for m in args.methods
    )
    print(f"{'scenario':<11} {'a_max':>5} | {head}")
    for sid, var in cases:
        name = sid if var is None else f"{sid}-{var}"
        for a_max in ("inf" if a is None else str(a) for a in a_maxes):
            cells = []
            for method in args.methods:
                sel = [
                    r
                    for r in rows
                    if r["scenario"] == name and r["method"] == method and str(r["a_max"]) == a_max
                ]
                if not sel:
                    cells.append(f"{'-':>8} {'-':>5} {'-':>5} {'-':>6} {'-':>6}")
                    continue
                clean = [r for r in sel if not r["collided"]]  # metrics after a crash are void
                succ = np.mean([r["outcome"] == "success" for r in sel])
                coll = np.mean([r["outcome"] == "collision" for r in sel])
                tout = np.mean([r["outcome"] == "timeout" for r in sel])
                ef = np.mean([r["formation_error"] for r in clean]) if clean else float("nan")
                vmax = np.median([r["max_speed"] for r in clean]) if clean else float("nan")
                cells.append(f"{succ:>8.0%} {coll:>5.0%} {tout:>5.0%} {ef:>6.2f} {vmax:>6.1f}")
            print(f"{name:<11} {a_max:>5} | {' | '.join(cells)}")
    print("\ne_F (m) and v_max (median, m/s) over collision-free runs only.")


if __name__ == "__main__":
    main()
