"""Diagnose agents that end away from their final slot (spec: docs/specs/T13d-tracking-safety.md).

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
import math
from pathlib import Path

import numpy as np

from uavapf.control import StallReset, TrackingController
from uavapf.metrics import collision_mask
from uavapf.paths import ensure_dir, results_root
from uavapf.scenarios import GeneratorParams, make_scenario
from uavapf.sim import simulate

EPS_P = 0.3  # m, Table 4
WINDOW = 1.9  # s, displacement window after a reset
LINE = np.round(np.arange(-3.0, 3.0 + 1e-9, 0.05), 10)  # m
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


def line_profile(ctrl, p: np.ndarray, slots: np.ndarray, i: int, normal: np.ndarray) -> dict:
    """U(p_i + s d) − U(p_i) along d = unit(e_z × n), s in [−3, 3] m."""
    d = np.cross([0.0, 0.0, 1.0], normal)
    if np.linalg.norm(d) < 1e-9:
        d = np.array([1.0, 0.0, 0.0])
    d /= np.linalg.norm(d)
    u0 = potential(ctrl, p, slots)
    du = np.empty(LINE.size)
    for k, s in enumerate(LINE):
        q = p.copy()
        q[i] = p[i] + s * d
        du[k] = potential(ctrl, q, slots) - u0
    k_min = int(np.argmin(du))
    return {
        "line_dU_min": float(du[k_min]),
        "line_s_min": float(LINE[k_min]),
        "line_barrier_minus": float(du[LINE <= 0].max()),
        "line_barrier_plus": float(du[LINE >= 0].max()),
        "line_dU_m3": float(du[0]),
        "line_dU_p3": float(du[-1]),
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
    rho, normals = geo.distance(p)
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
        k_near = int(np.argmin(rho[i])) if rho.shape[1] else None
        normal = normals[i, k_near] if k_near is not None else np.array([1.0, 0.0, 0.0])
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
                **line_profile(ctrl, p, slots, int(i), normal),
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
