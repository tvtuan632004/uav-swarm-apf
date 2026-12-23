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

Run: uv run python scripts/pilot.py [--seeds 3] [--n 5 10] [--workers 2] [--static]
        [--obstacle-damping absolute|relative] [--goal-cap inf] [--gyro-frame relative]
        [--scenarios S1-medium S2 ...] [--methods apf b1] [--a-max 5 inf] [--tag NAME]
        [--attraction-cap inf] [--seed-start 0] [--dt 0.01]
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

from uavapf.baselines import KhatibController
from uavapf.control import APFController, StallReset, TrackingController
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


def one_run(job: tuple) -> dict:
    sid, variant, method, n, seed, a_max, static, damping, goal_cap, gyro, att_cap, dt = job
    params = dataclasses.replace(GeneratorParams(), a_max=a_max)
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
        **m.as_dict(),
        "max_speed": float(np.linalg.norm(traj.v, axis=-1).max()),
        "wall_s": wall,
    }
    return row


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=3)
    ap.add_argument("--n", type=int, nargs="+", default=[5, 10])
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--static", action="store_true", help="static slots (pre-T13b)")
    ap.add_argument(
        "--obstacle-damping",
        choices=("absolute", "relative"),
        default="absolute",
        help="velocity in the obstacle block of D under tracking (T13c; relative = old law)",
    )
    ap.add_argument("--goal-cap", type=float, default=math.inf, help="R in m (T13e, D013)")
    ap.add_argument(
        "--gyro-frame",
        choices=("relative", "absolute"),
        default="relative",
        help="omega x e (relative) or omega x v (absolute) under tracking (T13e, D014)",
    )
    ap.add_argument("--scenarios", nargs="+", choices=CASE_NAMES, default=CASE_NAMES)
    ap.add_argument("--methods", nargs="+", choices=("apf", "b1"), default=["apf", "b1"])
    ap.add_argument("--a-max", nargs="+", default=["5", "inf"], help="m/s², or inf")
    ap.add_argument("--tag", default="", help="suffix of the CSV file name")
    ap.add_argument("--attraction-cap", type=float, default=math.inf, help="F in m/s² (T13f, D015)")
    ap.add_argument("--seed-start", type=int, default=0, help="first seed (then --seeds seeds)")
    ap.add_argument("--dt", type=float, default=None, help="override the step size in s")
    args = ap.parse_args()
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
            args.obstacle_damping,
            args.goal_cap,
            args.gyro_frame,
            args.attraction_cap,
            args.dt,
        )
        for sid, var in cases
        for method in args.methods
        for n in args.n
        for seed in range(args.seed_start, args.seed_start + args.seeds)
        for a_max in a_maxes
    ]
    name = "pilot_static.csv" if args.static else "pilot.csv"
    if args.obstacle_damping != "absolute":
        name = name.replace(".csv", f"_{args.obstacle_damping}.csv")
    if math.isfinite(args.goal_cap):
        name = name.replace(".csv", f"_cap{args.goal_cap:g}.csv")
    if args.gyro_frame != "relative":
        name = name.replace(".csv", f"_gyro{args.gyro_frame}.csv")
    if math.isfinite(args.attraction_cap):
        name = name.replace(".csv", f"_acap{args.attraction_cap:g}.csv")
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
    print(
        f"{'scenario':<11} {'a_max':>5} | {'APF succ':>8} {'coll':>5} {'tout':>5} {'e_F':>6}"
        f" {'v_max':>6} | {'B1 succ':>7} {'coll':>5} {'tout':>5} {'e_F':>6} {'v_max':>6}"
    )
    for sid, var in cases:
        name = sid if var is None else f"{sid}-{var}"
        for a_max in ("inf" if a is None else str(a) for a in a_maxes):
            cells = []
            for method in ("apf", "b1"):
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
            print(f"{name:<11} {a_max:>5} | {cells[0]} | {cells[1]}")
    print("\ne_F (m) and v_max (median, m/s) over collision-free runs only.")


if __name__ == "__main__":
    main()
