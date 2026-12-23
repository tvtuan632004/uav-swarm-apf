"""Baseline B4: centralised high-order CBF quadratic program solved with OSQP.

Spec: docs/specs/T15a-b4-hocbf.md; main.tex §6.3 (B4). A nominal tracking input (capped
attraction, no T1-T4) is filtered by one QP per call for the whole swarm:

    min ½‖u − u_nom‖² + ½ w ‖s‖²   s.t. barrier rows (slack s_i ≥ 0), input polygon.

Barrier "hocbf": b̈ + (k1 + k2) ḃ + k1 k2 b ≥ −slack (Xiao and Belta 2022, linear class-K).
Barrier "braking": h = √(2 a b) + ḃ, ḣ + γ h³ ≥ −slack (Wang, Ames, Egerstedt 2017,
eqs. (3), (6), (7)). No reset rule.
"""

from __future__ import annotations

import math
import time
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
import osqp
import scipy.sparse as sp
from numpy.typing import ArrayLike, NDArray

from uavapf.control.reference import StraightPath
from uavapf.control.tracking import moving_slot_velocity, moving_slots
from uavapf.geometry import Cylinder, ObstacleSet, Sphere

FloatArray = NDArray[np.float64]
IntArray = NDArray[np.intp]
BARRIERS = ("hocbf", "braking")
KIND_OBSTACLE, KIND_PAIR, KIND_INPUT, KIND_SLACK = 0, 1, 2, 3
_ACCEPT = (osqp.SolverStatus.OSQP_SOLVED, osqp.SolverStatus.OSQP_SOLVED_INACCURATE)


@dataclass(frozen=True, slots=True)
class HOCBFConfig:
    """Gains of B4 (all tunable in T17 with the same budget as the proposed method).

    Units: ``ka`` 1/s²; ``attraction_cap`` m/s² (F of the capped attraction, inf allowed);
    ``k_track`` 1/s (K); ``k1``, ``k2`` 1/s; ``gamma`` s/m² (h is in m/s); ``brake_ratio``
    a_b / a_max; margins, ``d_min``, ``b_floor`` m; ``deadlock_speed`` m/s;
    ``fallback_accel`` m/s²; ``slack_weight`` dimensionless; ``eps`` OSQP eps_abs = eps_rel.
    """

    ka: float = 1.0
    attraction_cap: float = 2.0
    k_track: float = 1.6
    barrier: str = "hocbf"
    k1: float = 1.0
    k2: float = 2.0
    gamma: float = 1.0
    brake_ratio: float = 0.85
    obstacle_margin: float = 0.1
    pair_margin: float = 0.1
    d_min: float = 0.5
    n_obstacles: int = 8
    slack_weight: float = 1e4
    input_ratio: float = 0.95
    vertical_ratio: float = 0.3
    deadlock_gain: float = 0.0
    deadlock_speed: float = 0.3
    eps: float = 1e-5
    max_iter: int = 4000
    b_floor: float = 1e-6
    fallback_accel: float = 5.0

    def __post_init__(self) -> None:
        positive = (
            "ka",
            "attraction_cap",
            "k_track",
            "k1",
            "k2",
            "gamma",
            "brake_ratio",
            "d_min",
            "slack_weight",
            "input_ratio",
            "vertical_ratio",
            "deadlock_speed",
            "eps",
            "b_floor",
            "fallback_accel",
        )
        for name in positive:
            value = getattr(self, name)
            finite = math.isfinite(value) or name == "attraction_cap"
            if not (value > 0 and finite):  # also rejects NaN
                raise ValueError(f"{name} must be positive and finite")
        for name in ("obstacle_margin", "pair_margin", "deadlock_gain"):
            value = getattr(self, name)
            if not (math.isfinite(value) and value >= 0):
                raise ValueError(f"{name} must be finite and >= 0")
        if self.barrier not in BARRIERS:
            raise ValueError(f"barrier must be one of {BARRIERS}")
        if self.input_ratio > 1 or self.vertical_ratio > 1 or self.brake_ratio > 1:
            raise ValueError("input_ratio, vertical_ratio and brake_ratio must be <= 1")
        for name in ("n_obstacles", "max_iter"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                raise ValueError(f"{name} must be an integer >= 1")


@dataclass(frozen=True)
class QPData:
    """One QP in OSQP form (lower ≤ A z ≤ upper, z = (u in R^{3N}, s in R^N)), row labels.

    ``kind`` is KIND_OBSTACLE, KIND_PAIR, KIND_INPUT or KIND_SLACK; ``agent`` is i;
    ``other`` is the obstacle index (obstacle rows), j (pair rows) or -1.
    """

    P: sp.csc_matrix
    q: FloatArray
    A: sp.csc_matrix
    lower: FloatArray
    upper: FloatArray
    kind: IntArray
    agent: IntArray
    other: IntArray


class HOCBFController:
    """Callable B4 controller (m/s²): QP filter of a capped-attraction tracking input.

    Parameters
    ----------
    slots : array_like, shape (N, 3)
        Formation slots in m.
    obstacles : sequence of Sphere or Cylinder
        Static obstacles; capped cylinders are rejected (no Hessian of rho, as in APF).
    config : HOCBFConfig, optional
    path : StraightPath, optional
        Moving formation centre (D009); static slots if None.
    a_max : float or None
        Acceleration bound in m/s² used for the input rows and the braking barrier;
        None: no input rows ("braking" then raises ValueError).
    """

    def __init__(
        self,
        slots: ArrayLike,
        obstacles: Sequence[Sphere | Cylinder],
        config: HOCBFConfig | None = None,
        path: StraightPath | None = None,
        *,
        a_max: float | None = None,
    ) -> None:
        self.config = c = HOCBFConfig() if config is None else config
        self.path = path
        q = np.array(slots, dtype=np.float64, copy=True)
        if q.ndim != 2 or q.shape[1] != 3 or q.shape[0] < 1 or not np.isfinite(q).all():
            raise ValueError("slots must be finite with shape (N, 3), N >= 1")
        q.flags.writeable = False
        self.slots = q
        if a_max is not None and not (math.isfinite(a_max) and a_max > 0):
            raise ValueError("a_max must be positive and finite, or None")
        if c.barrier == "braking" and a_max is None:
            raise ValueError('barrier "braking" needs a finite a_max')
        self.a_max = a_max
        self.obstacles = tuple(obstacles)
        if any(
            isinstance(ob, Cylinder) and (math.isfinite(ob.z_min) or math.isfinite(ob.z_max))
            for ob in self.obstacles
        ):
            raise ValueError("capped cylinders need a Hessian of rho that is not defined here")
        self.geometry = ObstacleSet(self.obstacles)
        if len(self.obstacles) and np.any(self.geometry.clearance(q) <= 0):
            raise ValueError("each slot must lie outside every obstacle")
        self.radii = np.array([ob.radius for ob in self.obstacles], dtype=np.float64)
        self.projectors = np.array(
            [
                np.eye(3) if isinstance(ob, Sphere) else np.diag([1.0, 1.0, 0.0])
                for ob in self.obstacles
            ],
            dtype=np.float64,
        ).reshape(-1, 3, 3)
        self._build_pattern()
        self._solver: osqp.OSQP | None = None
        self.calls = 0
        self.failures = 0
        self.inaccurate = 0
        self.max_slack = 0.0
        self.call_time = 0.0  # s, build + solve, whole swarm

    # ------------------------------------------------------------------ pattern
    def _build_pattern(self) -> None:
        n = len(self.slots)
        self.n_obs_rows = k = min(self.config.n_obstacles, len(self.obstacles))
        self.ii, self.jj = np.triu_indices(n, k=1)
        n_var = 4 * n
        rows: list[IntArray] = []
        cols: list[IntArray] = []
        kind: list[IntArray] = []
        agent: list[IntArray] = []
        row = 0

        def add(block_cols: IntArray, block_kind: int, block_agent: IntArray) -> None:
            nonlocal row
            count, width = block_cols.shape
            rows.append(np.repeat(np.arange(row, row + count), width))
            cols.append(block_cols.ravel())
            kind.append(np.full(count, block_kind, dtype=np.intp))
            agent.append(block_agent.astype(np.intp))
            row += count

        u_cols = 3 * np.arange(n)[:, None] + np.arange(3)  # (N, 3)
        s_col = 3 * n + np.arange(n)
        if k:
            obs_agent = np.repeat(np.arange(n), k)
            add(np.c_[u_cols[obs_agent], s_col[obs_agent]], KIND_OBSTACLE, obs_agent)
        if self.ii.size:
            ii, jj = self.ii, self.jj
            add(np.c_[u_cols[ii], u_cols[jj], s_col[ii], s_col[jj]], KIND_PAIR, ii)
        if self.a_max is not None:
            in_agent = np.repeat(np.arange(n), 8)
            add(u_cols[in_agent][:, :2], KIND_INPUT, in_agent)  # horizontal octagon
            add(u_cols[:, 2:3], KIND_INPUT, np.arange(n))  # vertical bound
        add(s_col[:, None], KIND_SLACK, np.arange(n))
        r, cc = np.concatenate(rows), np.concatenate(cols)
        # CSC with the entries in this fixed order: data[perm] = values in (r, cc) order.
        tag = sp.coo_matrix((np.arange(1, r.size + 1, dtype=np.float64), (r, cc)), (row, n_var))
        csc = tag.tocsc()
        csc.sort_indices()  # OSQP's Ax update follows this (sorted) entry order
        self._perm = csc.data.astype(np.intp) - 1
        self._A = sp.csc_matrix((np.zeros(r.size), csc.indices, csc.indptr), shape=(row, n_var))
        self.kind = np.concatenate(kind)
        self.agent = np.concatenate(agent)
        self.n_rows = row
        weights = np.r_[np.ones(3 * n), np.full(n, self.config.slack_weight)]
        self._P = sp.csc_matrix(sp.diags(weights))
        # constant parts: octagon coefficients and limits, slack bounds
        ang = np.arange(8) * math.pi / 4
        self._octagon = np.c_[np.cos(ang), np.sin(ang)]  # (8, 2)

    # ------------------------------------------------------------------ helpers
    def slots_at(self, t: float | ArrayLike) -> FloatArray:
        """Slots p*(t) in m at time ``t`` in s (static without a path)."""
        if self.path is None:
            return self.slots
        return moving_slots(self.slots, self.path, t)

    def slot_velocity(self, t: float | ArrayLike) -> FloatArray:
        """Slot velocities ṗ*(t) in m/s at time ``t`` in s."""
        if self.path is None:
            return np.zeros_like(self.slots)
        return moving_slot_velocity(len(self.slots), self.path, t)

    def _state(self, p: ArrayLike, v: ArrayLike) -> tuple[FloatArray, FloatArray]:
        p = np.asarray(p, dtype=np.float64)
        v = np.asarray(v, dtype=np.float64)
        if p.shape != self.slots.shape or v.shape != p.shape:
            raise ValueError("p and v must have the same (N, 3) shape as slots")
        if not (np.isfinite(p).all() and np.isfinite(v).all()):
            raise ValueError("p and v must be finite")
        return p, v

    def nominal(self, t: float, p: ArrayLike, v: ArrayLike) -> FloatArray:
        """Nominal input u_nom in m/s², shape (N, 3) (spec §1)."""
        p, v = self._state(p, v)
        c = self.config
        if self.path is None:
            cd = cdd = np.zeros(3)
        else:
            cd, cdd = self.path.velocity(t), self.path.acceleration(t)
        x = p - self.slots_at(t)
        if math.isinf(c.attraction_cap):
            grad = c.ka * x  # eq. (4), main.tex
        else:  # T13f / D015: capped attraction, grad U_a = ka x / q
            ell = c.attraction_cap / c.ka
            grad = c.ka * x / np.sqrt(1.0 + np.einsum("ij,ij->i", x, x) / ell**2)[:, None]
        u = cdd - grad - c.k_track * (v - cd)
        if c.deadlock_gain > 0:  # smooth left perturbation, Wang et al. 2017, Sec. VII
            speed = np.linalg.norm(v, axis=1)
            w = c.deadlock_gain * np.exp(-((speed / c.deadlock_speed) ** 2))
            u = u + w[:, None] * np.c_[-u[:, 1], u[:, 0], np.zeros(len(u))]
        return u

    def _barrier_lower(self, a: float | None, b, bdot, curv) -> FloatArray:
        """Lower bound of the row (coefficients times u + slack >= lower)."""
        c = self.config
        if c.barrier == "hocbf":  # Xiao and Belta 2022: psi_2 >= 0 with alpha_i(x) = k_i x
            return -(curv + (c.k1 + c.k2) * bdot + c.k1 * c.k2 * b)
        root = np.sqrt(2.0 * a * np.maximum(b, c.b_floor))  # Wang et al. 2017, eq. (6)
        h = root + bdot
        return -(curv + a * bdot / root + c.gamma * h**3)  # eq. (3): hdot + gamma h^3 >= 0

    # ------------------------------------------------------------------ the QP
    def build_qp(self, t: float, p: ArrayLike, v: ArrayLike) -> QPData:
        """Assemble the QP of spec §2 at state (p in m, v in m/s) and time t in s."""
        p, v = self._state(p, v)
        c = self.config
        n = len(p)
        u_nom = self.nominal(t, p, v)
        values: list[FloatArray] = []
        lower: list[FloatArray] = []
        upper: list[FloatArray] = []
        other: list[IntArray] = []
        a_b = None if self.a_max is None else c.brake_ratio * self.a_max

        k = self.n_obs_rows
        if k:
            rho, normal = self.geometry.distance(p)  # (N, M), (N, M, 3)
            idx = np.argsort(rho, axis=1, kind="stable")[:, :k]  # nearest k per agent
            rows_i = np.repeat(np.arange(n), k)
            mk = idx.ravel()
            r_k = rho[rows_i, mk]
            n_k = normal[rows_i, mk]
            v_k = v[rows_i]
            # Hessian of rho, derived from eq. (2), main.tex: (P - n n^T) / ||p - o||
            denom = np.maximum(r_k + self.radii[mk], 1e-12)
            pv = np.einsum("rab,rb->ra", self.projectors[mk], v_k)
            curv = (np.einsum("ra,ra->r", v_k, pv) - np.einsum("ra,ra->r", n_k, v_k) ** 2) / denom
            b = r_k - c.obstacle_margin
            bdot = np.einsum("ra,ra->r", n_k, v_k)
            lower.append(self._barrier_lower(a_b, b, bdot, curv))
            upper.append(np.full(r_k.size, np.inf))
            values.append(np.c_[n_k, np.ones(r_k.size)].ravel())
            other.append(mk)

        if self.ii.size:
            ii, jj = self.ii, self.jj
            d = p[ii] - p[jj]
            r_geo = np.sqrt(np.einsum("ij,ij->i", d, d))
            r = np.maximum(r_geo, 1e-12)
            e = np.tile((1.0, 0.0, 0.0), (ii.size, 1))  # coincident agents
            np.divide(d, r[:, None], out=e, where=r_geo[:, None] > 0)
            dv = v[ii] - v[jj]
            bdot = np.einsum("ij,ij->i", e, dv)
            curv = (np.einsum("ij,ij->i", dv, dv) - bdot**2) / r
            b = r_geo - c.d_min - c.pair_margin
            a_pair = None if a_b is None else 2.0 * a_b  # Wang et al.: alpha_i + alpha_j
            lower.append(self._barrier_lower(a_pair, b, bdot, curv))
            upper.append(np.full(ii.size, np.inf))
            ones = np.ones((ii.size, 2))
            values.append(np.c_[e, -e, ones].ravel())
            other.append(jj)

        if self.a_max is not None:
            limit = c.input_ratio * math.cos(math.pi / 8) * self.a_max
            values.append(np.tile(self._octagon.ravel(), n))
            lower.append(np.full(8 * n, -np.inf))
            upper.append(np.full(8 * n, limit))
            values.append(np.ones(n))
            lower.append(np.full(n, -c.vertical_ratio * self.a_max))
            upper.append(np.full(n, c.vertical_ratio * self.a_max))
            other.append(np.full(9 * n, -1, dtype=np.intp))

        values.append(np.ones(n))  # s_i >= 0
        lower.append(np.zeros(n))
        upper.append(np.full(n, np.inf))
        other.append(np.full(n, -1, dtype=np.intp))

        data = np.concatenate(values)[self._perm]
        A = sp.csc_matrix((data, self._A.indices, self._A.indptr), shape=self._A.shape)
        return QPData(
            P=self._P,
            q=np.r_[-u_nom.ravel(), np.zeros(n)],
            A=A,
            lower=np.concatenate(lower),
            upper=np.concatenate(upper),
            kind=self.kind,
            agent=self.agent,
            other=np.concatenate(other),
        )

    def solve(self, qp: QPData) -> tuple[FloatArray | None, FloatArray | None, int]:
        """Solve ``qp`` with the persistent warm-started OSQP instance; (x, y, status)."""
        c = self.config
        if self._solver is None:
            self._solver = osqp.OSQP()
            self._solver.setup(
                qp.P,
                qp.q,
                qp.A,
                qp.lower,
                qp.upper,
                verbose=False,
                eps_abs=c.eps,
                eps_rel=c.eps,
                max_iter=c.max_iter,
                warm_starting=True,
                polishing=False,
            )
        else:
            self._solver.update(q=qp.q, l=qp.lower, u=qp.upper, Ax=qp.A.data)
        res = self._solver.solve(raise_error=False)
        return res.x, res.y, int(res.info.status_val)

    def __call__(self, t: float, p: ArrayLike, v: ArrayLike) -> FloatArray:
        """Acceleration command in m/s² for the whole swarm, shape (N, 3)."""
        start = time.perf_counter()
        qp = self.build_qp(t, p, v)
        x, _, status = self.solve(qp)
        n = len(self.slots)
        self.calls += 1
        if status in _ACCEPT and x is not None and np.isfinite(x).all():
            self.inaccurate += status == osqp.SolverStatus.OSQP_SOLVED_INACCURATE
            self.max_slack = max(self.max_slack, float(x[3 * n :].max()))
            u = x[: 3 * n].reshape(n, 3).copy()
        else:  # no usable solution: brake every agent at full deceleration
            self.failures += 1
            v = np.asarray(v, dtype=np.float64)
            speed = np.linalg.norm(v, axis=1, keepdims=True)
            a = self.config.fallback_accel if self.a_max is None else self.a_max
            u = -a * np.divide(v, speed, out=np.zeros_like(v), where=speed > 0)
            self._solver.warm_start(x=np.zeros(4 * n), y=np.zeros(self.n_rows))
        self.call_time += time.perf_counter() - start
        return u
