"""Numbers of Propositions 1 and 2 in paper/icuas2027.tex.

T21; spec: docs/specs/T21-icuas-draft.md.

Proposition 1 (docs/paper-notes.md, T13f): with capped attraction, no input saturation, both
caps off and no reset, W(t) <= W(0) + A_F t + N F L(t). This script evaluates it for S1-medium,
N = 5, wedge, with the frozen apf-13 gains (apf-13-cap coincides with it at unlimited a_max).
W(0) comes from generated scenarios at development seeds; no run is simulated.

Proposition 2 (docs/paper-notes.md, T13h, D019): push cap S(a_max), stopping depth rho*, braking
clearance rho** and the guaranteed clearance rho** - rho* for one obstacle with h = R^n.

Crossover (T22, spec section T22.2): with constant h and the reference moving at speed v straight
at an obstacle, relative obstacle damping at a waiting UAV, K_r v h phi''(rho), exceeds the
repulsion h |phi'(rho)| for rho < rho_c. With --results DIR, the number of Proposed w/o cap runs
in S1 N10 at a_max 5 (DIR/main-core.jsonl, read only) whose minimum clearance is below rho_c is
printed (descriptive, post hoc).

Run: uv run python scripts/paper_margins.py [--results DIR]
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import math
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy.optimize import brentq

from uavapf.control import APFConfig, TrackingController, safe_push_cap
from uavapf.control.apf import goal_factor
from uavapf.experiments import load_experiment
from uavapf.scenarios import GeneratorParams, make_scenario

ROOT = Path(__file__).resolve().parents[1]
FROZEN = {"apf-13": "c85adca1ad9f0842", "apf-13-cap": "69716de551560b20"}  # D021, D022, D024
DEV_SEEDS = range(0, 100)  # D018: 0-99 pilots and trials; >= 1000 only for the main run
FIRST_MAIN_SEED = 1000
LIMITS = (2.0, 3.0, 5.0)  # a_max in m/s² of the main experiment
S1_KEEP_CLEAR = 1.0  # m, GeneratorParams.keep_clear: least slot-to-tree clearance in S1
REF_SPEED = 1.5  # m/s, GeneratorParams.ref_speed: cruise speed of the reference
CROSSOVER_CONFIG = "apf-13"  # Proposed w/o cap (absolute obstacle damping)
CROSSOVER_CELL = "S1-medium/N10/wedge/a5"


def frozen_config(root: Path = ROOT) -> APFConfig:
    """APFConfig of apf-13 from main-core.yaml, after checking both frozen hashes."""
    exp = load_experiment(root / "configs" / "experiments" / "main-core.yaml")
    configs = {c.name: c for c in exp.configs}
    for name, digest in FROZEN.items():
        if configs[name].hash != digest:
            raise ValueError(f"{name}: hash {configs[name].hash}, expected {digest}")
    params = configs["apf-13"].params_dict()
    fields = {f.name for f in dataclasses.fields(APFConfig)}
    return APFConfig(**{k: v for k, v in params.items() if k in fields})


def rate_constant(cfg: APFConfig, n: int, vbar: float, abar: float) -> float:
    """A_F = N ((K_d + K_r k_a) vbar + abar)² / (4 K_d) in m²/s³ (paper-notes, T13f step 2)."""
    return n * ((cfg.kd + cfg.kr * cfg.ka) * vbar + abar) ** 2 / (4.0 * cfg.kd)


def energy_bound(
    w0: float, a_f: float, duration: float, n: int, cap: float, length: float
) -> float:
    """W̄ = W(0) + A_F T + N F L(T) in m²/s² (Proposition 1)."""
    return w0 + a_f * duration + n * cap * length


def pair_margin(w_bar: float, cfg: APFConfig) -> float:
    """Least separation in m with psi_b(r) <= W̄ (barrier of the pair term)."""
    return cfg.d_min + 1.0 / (
        (cfg.m * w_bar / cfg.kb) ** (1.0 / cfg.m) + 1.0 / (cfg.d_s - cfg.d_min)
    )


def phi(rho: float, cfg: APFConfig) -> float:
    """Obstacle factor phi(rho) in m^(2-n)/s² at clearance ``rho`` in m (phi h is in m²/s²)."""
    if rho >= cfg.rho0:
        return 0.0
    return cfg.eta / cfg.m * (1.0 / rho - 1.0 / cfg.rho0) ** cfg.m


def h_factor(g: float, cfg: APFConfig) -> float:
    """Bounded goal factor h(g) = g^n / (1 + (g/R)^n) in m^n (D013)."""
    return float(goal_factor(np.array([g]), cfg.n, cfg.goal_cap)[0][0])


def obstacle_margin(sigma: float, w_bar: float, cfg: APFConfig) -> float:
    """Root rho in (0, min(sigma, rho0)) of phi(rho) h(sigma - rho) = W̄, in m.

    ``sigma`` (m) is the clearance of the final slot from the obstacle. The left side decreases
    strictly from infinity to 0 on that interval, so the root exists and is unique.
    """
    if not sigma > 0:
        raise ValueError("sigma must be positive")
    top = min(sigma, cfg.rho0)
    return brentq(
        lambda r: phi(r, cfg) * h_factor(sigma - r, cfg) - w_bar, 1e-12, top * (1 - 1e-12)
    )


def phi_prime(rho: float, cfg: APFConfig) -> float:
    """phi'(rho) = -eta u^(m-1) / rho², u = 1/rho - 1/rho0 (0 beyond rho0)."""
    if rho >= cfg.rho0:
        return 0.0
    u = 1.0 / rho - 1.0 / cfg.rho0
    return -cfg.eta * u ** (cfg.m - 1) / rho**2


def phi_second(rho: float, cfg: APFConfig) -> float:
    """phi''(rho) = eta ((m-1) u^(m-2) / rho^4 + 2 u^(m-1) / rho^3) (0 beyond rho0)."""
    if rho >= cfg.rho0:
        return 0.0
    u = 1.0 / rho - 1.0 / cfg.rho0
    return cfg.eta * ((cfg.m - 1) * u ** (cfg.m - 2) / rho**4 + 2 * u ** (cfg.m - 1) / rho**3)


def damping_ratio(rho: float, cfg: APFConfig, speed: float) -> float:
    """K_r v phi''(rho) / |phi'(rho)| on (0, rho0); h and eta cancel (spec T22.2)."""
    return cfg.kr * speed * ((cfg.m - 1) * cfg.rho0 / (rho * (cfg.rho0 - rho)) + 2.0 / rho)


def damping_crossover(cfg: APFConfig, speed: float = REF_SPEED) -> tuple[float, float]:
    """Roots rho_c < rho_c2 in m of damping_ratio = 1; the damping wins outside [rho_c, rho_c2].

    The ratio tends to infinity at both ends of (0, rho0) and is convex there, so it has one
    minimum; if that minimum is not below 1 the damping wins everywhere and ValueError is raised.
    """
    lo, hi = 1e-9 * cfg.rho0, cfg.rho0 * (1 - 1e-12)
    for _ in range(200):  # golden-section search for the minimum
        a = hi - (hi - lo) / 1.618033988749895
        b = lo + (hi - lo) / 1.618033988749895
        if damping_ratio(a, cfg, speed) < damping_ratio(b, cfg, speed):
            hi = b
        else:
            lo = a
    mid = 0.5 * (lo + hi)
    if damping_ratio(mid, cfg, speed) >= 1.0:
        raise ValueError("the relative damping exceeds the repulsion at every clearance")

    def f(r: float) -> float:
        return damping_ratio(r, cfg, speed) - 1.0

    return brentq(f, 1e-9 * cfg.rho0, mid), brentq(f, mid, cfg.rho0 * (1 - 1e-12))


def count_below(
    rows: Iterable[dict],
    threshold: float,
    config: str = CROSSOVER_CONFIG,
    cell: str = CROSSOVER_CELL,
) -> tuple[int, int]:
    """(runs with min_clearance < threshold, runs) of ``config`` in ``cell``."""
    clearances = [r["min_clearance"] for r in rows if r["config"] == config and r["cell"] == cell]
    return sum(c < threshold for c in clearances), len(clearances)


def load_rows(path: Path) -> list[dict]:
    """Rows of a results .jsonl file (read only)."""
    with path.open(encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


@dataclass(frozen=True)
class S1Margins:
    """Proposition 1 for S1-medium N wedge over development seeds (units m, s)."""

    n: int
    seeds: tuple[int, int]
    duration: float  # T, s
    length: float  # L(T), m
    vbar: float  # m/s
    abar: float  # m/s²
    rate: float  # A_F, m²/s³
    w0_max: float  # m²/s²
    w_bar_max: float  # m²/s²
    pair: float  # least separation bound over seeds, m
    obstacle: float  # least clearance bound over seeds, m
    obstacle_keep_clear: float  # bound at the least clearance S1 allows (1 m), m


def s1_margins(cfg: APFConfig, n: int = 5, seeds: range = DEV_SEEDS) -> S1Margins:
    """Evaluate Proposition 1 on generated S1-medium scenarios (no simulation)."""
    if max(seeds) >= FIRST_MAIN_SEED:
        raise ValueError("only development seeds (< 1000) may be used here")
    gen = dataclasses.replace(GeneratorParams(), a_max=None)
    w0s, w_bars, pairs, obstacles = [], [], [], []
    duration = length = vbar = abar = rate = math.nan
    for seed in seeds:
        scn = make_scenario("S1", n, seed, variant="medium", formation="wedge", params=gen)
        ref = scn.reference
        ctrl = TrackingController(
            scn.slots,
            scn.edges,
            scn.obstacles,
            ref,
            cfg,
            obstacle_damping="absolute",
            gyro_frame="absolute",
        )
        slots0 = ctrl.slots_at(0.0)
        kinetic = 0.5 * float(np.sum(scn.v0**2))
        w0 = kinetic + ctrl.components(scn.p0, scn.v0, slots=slots0).potential
        duration, length, vbar, abar = ref.duration, ref.length, ref.v_ref, ref.a_ref
        rate = rate_constant(cfg, n, vbar, abar)
        w_bar = energy_bound(w0, rate, duration, n, cfg.attraction_cap, length)
        sigma = scn.obstacle_set().clearance(scn.slots).ravel()
        w0s.append(w0)
        w_bars.append(w_bar)
        pairs.append(pair_margin(w_bar, cfg))
        obstacles.append(min(obstacle_margin(float(s), w_bar, cfg) for s in sigma))
    w_bar_max = max(w_bars)
    return S1Margins(
        n=n,
        seeds=(min(seeds), max(seeds)),
        duration=duration,
        length=length,
        vbar=vbar,
        abar=abar,
        rate=rate,
        w0_max=max(w0s),
        w_bar_max=w_bar_max,
        pair=min(pairs),
        obstacle=min(obstacles),
        obstacle_keep_clear=obstacle_margin(S1_KEEP_CLEAR, w_bar_max, cfg),
    )


@dataclass(frozen=True)
class Braking:
    """Proposition 2 values at one limit (m/s², m)."""

    a_max: float
    push_cap: float  # S
    rho_star: float  # V²/(sqrt(2) a_max)
    rho_star2: float  # rho**
    clearance: float  # rho** - rho*


def braking(cfg: APFConfig, a_max: float) -> Braking:
    """Proposition 2 with h = R^n, the far-slot value of the goal factor (D019)."""
    s = safe_push_cap(cfg, a_max)
    speed = s / cfg.kd
    gyro = cfg.kg * (1 + cfg.mu) * speed
    damp = cfg.kd + cfg.kr * cfg.ka
    rho_star = speed**2 / (math.sqrt(2) * a_max)
    need = max(
        math.sqrt(2) * (s + gyro) + damp * speed,
        s + gyro + cfg.kr * cfg.ka * speed + a_max / math.sqrt(2),
    )

    def push(r: float) -> float:  # M(rho) = -R^n phi'(rho)
        return cfg.goal_cap**cfg.n * cfg.eta / r**2 * (1 / r - 1 / cfg.rho0) ** (cfg.m - 1)

    rho2 = brentq(lambda r: push(r) - need, 1e-9, cfg.rho0 * (1 - 1e-12))
    return Braking(a_max, s, rho_star, rho2, rho2 - rho_star)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--results", type=Path, help="folder with main-core.jsonl (read only)")
    args = ap.parse_args(argv)
    cfg = frozen_config()
    m = s1_margins(cfg)
    print(f"Proposition 1, S1-medium N{m.n} wedge, seeds {m.seeds[0]}-{m.seeds[1]}:")
    print(f"  T = {m.duration:.4f} s, L = {m.length:.4f} m, vbar = {m.vbar}, abar = {m.abar}")
    # ASCII only: a Windows console (cp1252) cannot print W-bar or superscripts
    print(f"  A_F = {m.rate:.4f} m^2/s^3, max W(0) = {m.w0_max:.4f} m^2/s^2")
    print(f"  max W_bar = {m.w_bar_max:.4f} m^2/s^2")
    print(f"  r_ij >= {m.pair:.5f} m (d_min {cfg.d_min}), rho >= {m.obstacle:.5f} m")
    print(f"  rho >= {m.obstacle_keep_clear:.5f} m at slot clearance {S1_KEEP_CLEAR} m")
    print("Proposition 2 (h = R^n):")
    for a_max in LIMITS:
        b = braking(cfg, a_max)
        print(
            f"  a_max {a_max:g}: S = {b.push_cap:.6f}, rho* = {b.rho_star:.6f}, "
            f"rho** = {b.rho_star2:.6f}, clearance = {b.clearance:.6f} m"
        )
    rho_c, rho_c2 = damping_crossover(cfg)
    print(f"Crossover at {REF_SPEED} m/s: rho_c = {rho_c:.6f} m, rho_c2 = {rho_c2:.6f} m")
    if args.results is not None:
        rows = load_rows(args.results / "main-core.jsonl")
        below, total = count_below(rows, rho_c)
        print(f"  {CROSSOVER_CONFIG} {CROSSOVER_CELL}: {below} of {total} runs below rho_c")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
