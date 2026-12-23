"""Diagnose agents that end away from their final slot (specs: T13d-tracking-safety.md, T13f).

Runs each case like scripts/pilot.py (APF, moving centre, StallReset, same stop rule) and
writes one CSV row per agent whose final distance to its FINAL slot exceeds 0.3 m, to
$UAVAPF_RESULTS/diagnose_stuck/. Nothing is written into the repository.

Run: uv run python scripts/diagnose_stuck.py --scenario S1 --variant medium --n 5 10 \
        --seeds 0 1 2 [--a-max 5] [--obstacle-damping absolute|relative]
"""

from __future__ import annotations

import argparse
import csv
import dataclasses
import heapq
import math
from pathlib import Path

import numpy as np

from uavapf.control import StallReset, TrackingController
from uavapf.control.apf import goal_factor
from uavapf.metrics import collision_mask
from uavapf.paths import ensure_dir, results_root
from uavapf.scenarios import GeneratorParams, make_scenario
from uavapf.sim import simulate

EPS_P = 0.3  # m, Table 4
WINDOW = 1.9  # s, displacement window after a reset
GRID_STEP = 0.04  # m, escape-barrier grid (T13f)
GRID_CELLS = 125  # cells per side of the centre: ±5 m
H_HESS = 1e-5  # m


class RecordingReset:
    """Wraps StallReset (rule unchanged) and records (agent, time) of every reset."""

    def __init__(self, inner: StallReset) -> None:
        self.inner = inner
        self.events: list[tuple[int, float]] = []

    def __call__(self, t: float, p: np.ndarray, v: np.ndarray) -> np.ndarray:
        before = self.inner.count.copy()
        out = self.inner(t, p, v)
        for i in np.flatnonzero(self.inner.count > before):
            self.events.append((int(i), float(t)))
        return out


def potential(ctrl, p: np.ndarray, slots: np.ndarray) -> float:
    """Total potential U in m²/s² with attraction to ``slots``."""
    return ctrl.components(p, np.zeros_like(p), slots=slots).potential


def grad_i(ctrl, p: np.ndarray, slots: np.ndarray, i: int) -> np.ndarray:
    """∇_{p_i}U in m/s² (= −force_i; force does not depend on velocity)."""
    return -ctrl.components(p, np.zeros_like(p), slots=slots).force[i]


def hessian_i(ctrl, p: np.ndarray, slots: np.ndarray, i: int) -> np.ndarray:
    """3×3 block ∂²U/∂p_i² in 1/s², central differences of the gradient, symmetrised."""
    hess = np.empty((3, 3))
    for a in range(3):
        dp = np.zeros_like(p)
        dp[i, a] = H_HESS
        hess[:, a] = (grad_i(ctrl, p + dp, slots, i) - grad_i(ctrl, p - dp, slots, i)) / (
            2 * H_HESS
        )
    return 0.5 * (hess + hess.T)


def agent_potential(base, p: np.ndarray, slots: np.ndarray, i: int, pts: np.ndarray) -> np.ndarray:
    """Terms of U (m²/s²) that involve agent i, with agent i at each row of ``pts`` (M, 3).

    Mirrors APFController.components (attraction to ``slots``, T1 with the final slots and
    goal_cap, Morse + barrier pairs with the T11b clamp); checked against it at run time.
    """
    c = base.config
    x2 = np.einsum("ij,ij->i", pts - slots[i], pts - slots[i])
    if math.isinf(c.attraction_cap):
        u = 0.5 * c.ka * x2
    else:
        ell = c.attraction_cap / c.ka
        u = c.ka * x2 / (np.sqrt(1.0 + x2 / ell**2) + 1.0)
    if len(base.obstacles):
        g = np.linalg.norm(pts - base.slots[i], axis=1)
        h = g**c.n if math.isinf(c.goal_cap) else goal_factor(g, c.n, c.goal_cap)[0]
        rho = np.maximum(base.geometry.clearance(pts), c.contact_eps)
        z = np.where(rho <= c.rho0, 1.0 / rho - 1.0 / c.rho0, 0.0)
        u = u + (c.eta / c.m * z**c.m).sum(axis=1) * h
    index = {(int(a), int(b)): k for k, (a, b) in enumerate(zip(base.ii, base.jj, strict=True))}
    for j in range(len(p)):
        if j == i:
            continue
        k = index[(min(i, j), max(i, j))]
        r = np.maximum(np.linalg.norm(pts - p[j], axis=1), c.d_min + c.contact_eps)
        e = np.exp(-c.alpha * (r - base.desired_r[k]))
        u = u + base.edge_mask[k] * c.de * (1.0 - e) ** 2
        gap = np.where(r <= c.d_s, 1.0 / (r - c.d_min) - 1.0 / (c.d_s - c.d_min), 0.0)
        u = u + c.kb / c.m * gap**c.m
    return u


def escape_barrier(ctrl, p: np.ndarray, slots: np.ndarray, i: int) -> dict:
    """Minimax (bottleneck) path on a horizontal grid from p_i to the first point of lower U.

    Grid: GRID_STEP spacing within ±GRID_CELLS·GRID_STEP (5 m) in x and y at the height of
    p_i, other agents fixed, 8-connected. The escape barrier is max(U along the best path) − U(p_i).
    """
    base = getattr(ctrl, "base", ctrl)
    offs = np.arange(-GRID_CELLS, GRID_CELLS + 1) * GRID_STEP
    gx, gy = np.meshgrid(offs, offs, indexing="ij")
    pts = np.repeat(p[i][None], gx.size, axis=0)
    pts[:, 0] += gx.ravel()
    pts[:, 1] += gy.ravel()
    u = agent_potential(base, p, slots, i, pts)
    side = offs.size
    centre = GRID_CELLS * side + GRID_CELLS
    u0 = u[centre]
    # check the vectorised terms against the controller at a few grid points
    rng = np.random.default_rng(0)
    ref = potential(ctrl, p, slots)
    for k in rng.choice(u.size, 8, replace=False):
        q = p.copy()
        q[i] = pts[k]
        want = potential(ctrl, q, slots) - ref
        if not math.isclose(u[k] - u0, want, rel_tol=1e-7, abs_tol=1e-7 * (1.0 + abs(ref))):
            raise RuntimeError(f"grid potential mismatch: {u[k] - u0} vs {want}")
    best = np.full(u.size, np.inf)
    best[centre] = u0
    heap = [(u0, centre)]
    found = -1
    while heap:
        level, k = heapq.heappop(heap)
        if level > best[k]:
            continue
        if u[k] < u0:
            found = k
            break
        a, b = divmod(k, side)
        for da in (-1, 0, 1):
            for db in (-1, 0, 1):
                na, nb = a + da, b + db
                if (da or db) and 0 <= na < side and 0 <= nb < side:
                    m = na * side + nb
                    lvl = max(level, u[m])
                    if lvl < best[m]:
                        best[m] = lvl
                        heapq.heappush(heap, (lvl, m))
    if found < 0:
        return {
            "escape_barrier": math.inf,
            "escape_dist": math.nan,
            "escape_dx": math.nan,
            "escape_dy": math.nan,
            "grid_dU_min": float(u.min() - u0),
        }
    return {
        "escape_barrier": float(best[found] - u0),
        "escape_dist": float(np.hypot(gx.ravel()[found], gy.ravel()[found])),
        "escape_dx": float(gx.ravel()[found]),
        "escape_dy": float(gy.ravel()[found]),
        "grid_dU_min": float(u.min() - u0),
    }


def diagnose(sid, variant, n, seed, a_max, damping) -> list[dict]:
    params = dataclasses.replace(GeneratorParams(), a_max=a_max)
    scn = make_scenario(sid, n, seed, variant=variant, formation="wedge", params=params)
    geo = scn.obstacle_set()
    if scn.reference is None:
        ctrl = scn.build_controller()
    else:
        ctrl = TrackingController(
            scn.slots,
            scn.edges,
            scn.obstacles,
            scn.reference,
            scn.controller,
            obstacle_damping=damping,
        )
    inner = StallReset(ctrl)
    reset = RecordingReset(inner)
    d_min = ctrl.config.d_min

    def stop(t, p, v):  # same rule as scripts/pilot.py
        if bool(collision_mask(p, geo, d_min)):
            return True
        done = np.linalg.norm(p - scn.slots, axis=1).max() <= EPS_P
        return done and np.linalg.norm(v, axis=1).max() < 0.05

    traj = simulate(ctrl, scn.p0, scn.v0, scn.sim, stop=stop, reset=reset)
    p, v, t_end = traj.p[-1], traj.v[-1], float(traj.t[-1])
    slots = ctrl.slots_at(t_end)  # final slots once t_end >= T
    dist = np.linalg.norm(p - scn.slots, axis=1)
    rho = geo.clearance(p)
    collided = bool(collision_mask(traj.p, geo, d_min).any())
    kick = 0.5 * inner.config.delta**2
    rows = []
    for i in np.flatnonzero(dist > EPS_P):
        times = [tr for (j, tr) in reset.events if j == i]
        disp = []
        for tr in times:
            k0 = int(np.searchsorted(traj.t, tr - 1e-12))
            sel = (traj.t >= traj.t[k0]) & (traj.t <= traj.t[k0] + WINDOW)
            disp.append(float(np.linalg.norm(traj.p[sel, i] - traj.p[k0, i], axis=1).max()))
        eig = np.linalg.eigvalsh(hessian_i(ctrl, p, slots, i))
        rows.append(
            {
                "scenario": f"{sid}-{variant}" if variant else sid,
                "n": n,
                "seed": seed,
                "a_max": "inf" if a_max is None else a_max,
                "obstacle_damping": damping,
                "agent": int(i),
                "t_end": t_end,
                "t_ref_end": scn.reference.duration if scn.reference is not None else 0.0,
                "collided_run": collided,
                "final_dist": float(dist[i]),
                "final_speed": float(np.linalg.norm(v[i])),
                "grad_norm": float(np.linalg.norm(grad_i(ctrl, p, slots, i))),
                "hess_eig0": float(eig[0]),
                "hess_eig1": float(eig[1]),
                "hess_eig2": float(eig[2]),
                "n_obst_rho0": int(np.sum(rho[i] <= ctrl.config.rho0)),
                "min_clearance": float(rho[i].min()) if rho.shape[1] else math.inf,
                "n_resets": len(times),
                "reset_times": ";".join(f"{tr:.2f}" for tr in times),
                "disp_after_reset": ";".join(f"{x:.3f}" for x in disp),
                "kick_energy": kick,
                **escape_barrier(ctrl, p, slots, int(i)),
            }
        )
    return rows


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--scenario", default="S1")
    ap.add_argument("--variant", default="medium")
    ap.add_argument("--n", type=int, nargs="+", default=[5, 10])
    ap.add_argument("--seeds", type=int, nargs="+", default=[0, 1, 2])
    ap.add_argument("--a-max", default="5", help="m/s², or 'inf' for no saturation")
    ap.add_argument("--obstacle-damping", choices=("absolute", "relative"), default="absolute")
    args = ap.parse_args(argv)
    a_max = None if args.a_max == "inf" else float(args.a_max)
    variant = args.variant or None

    rows: list[dict] = []
    for n in args.n:
        for seed in args.seeds:
            found = diagnose(args.scenario, variant, n, seed, a_max, args.obstacle_damping)
            print(f"{args.scenario} N={n} seed={seed}: {len(found)} agent(s) > {EPS_P} m")
            rows += found
    tag = f"{args.scenario}-{variant}" if variant else args.scenario
    out = ensure_dir(results_root() / "diagnose_stuck") / (
        f"{tag}_amax{args.a_max}_{args.obstacle_damping}.csv"
    )
    with Path(out).open("w", newline="", encoding="utf-8") as fh:
        if rows:
            writer = csv.DictWriter(fh, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    print(f"{len(rows)} rows -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
