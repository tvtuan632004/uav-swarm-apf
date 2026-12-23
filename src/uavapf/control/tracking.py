"""APF with a moving formation centre (main.tex Remark "Moving formation"; D009, D010).

Spec: docs/specs/T13b-tracking.md §2. Slots ride the reference path,
p_i*(t) = c(t) + δ_i with δ_i = slots_i − goal; the T1 goal factor stays on the final
slots (D010), handled inside ``APFController.components``. The obstacle block of the
damping acts on the absolute velocity (docs/specs/T13c-damping-frame.md, D012); the
gyroscopic term can act on it too (``gyro_frame``, docs/specs/T13e-goal-cap-gyro.md, D014).
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import Literal

import numpy as np
from numpy.typing import ArrayLike, NDArray
from scipy.optimize import brentq

from uavapf.control.apf import (
    APFConfig,
    APFController,
    ControlComponents,
    _capped_attraction,
    _cross,
)
from uavapf.control.reference import StraightPath
from uavapf.geometry import Cylinder, Sphere

FloatArray = NDArray[np.float64]
ObstacleDamping = Literal["absolute", "relative"]
_OBSTACLE_DAMPING = ("absolute", "relative")
GyroFrame = Literal["relative", "absolute"]
_GYRO_FRAME = ("relative", "absolute")


def safe_push_cap(config: APFConfig, a_max: float | None) -> float:
    """Return the T13h stopping-bound push cap in m/s².

    Parameters
    ----------
    config : APFConfig
        Gains with a finite goal cap R in m for bounded acceleration.
    a_max : float or None
        Positive acceleration limit in m/s². None and +inf mean unlimited.

    Returns
    -------
    float
        Largest push cap in m/s² from the stopping inequality. The scoped
        no-contact result requires a strict margin and the other T13h hypotheses.
    """
    if a_max is None or a_max == math.inf:
        return math.inf
    if not math.isfinite(a_max) or a_max <= 0:
        raise ValueError("a_max must be positive or unlimited")
    if not math.isfinite(config.goal_cap):
        raise ValueError("automatic saturation_cap requires finite goal_cap")
    c = config
    # T13h, paper-notes.md: set r = rho*/rho0 and use V² = sqrt(2) a_max rho*.
    # Solve the equivalent force balance without evaluating the singular force at r = 0.
    speed_scale = math.sqrt(math.sqrt(2) * a_max * c.rho0)
    omega = c.kg * (1 + c.mu)
    linear = 2 * c.kd + 2 * omega + (c.kd + c.kr * c.ka)
    scale = linear * speed_scale * c.rho0 ** (c.m + 1) / (c.goal_cap**c.n * c.eta)

    def balance(r: float) -> float:
        return (1 - r) ** (c.m - 1) - scale * r ** (c.m + 1.5)

    r = brentq(balance, 0.0, 1.0)
    return c.kd * speed_scale * math.sqrt(r)


def _norm_scale(vectors: FloatArray, limit: float) -> FloatArray:
    norm = np.linalg.norm(vectors, axis=1)
    scale = np.ones_like(norm)
    np.divide(limit, norm, out=scale, where=norm > limit)
    return scale[:, None]


def moving_slots(slots: FloatArray, path: StraightPath, t: float | ArrayLike) -> FloatArray:
    """p*(t) = c(t) + (slots − goal) in m: (N, 3) for scalar ``t``, (K, N, 3) for (K,)."""
    # Written as slots + (c(t) − goal) so a still path returns ``slots`` bit-for-bit.
    return slots + (path.position(t) - np.asarray(path.goal))[..., None, :]


def moving_slot_velocity(n: int, path: StraightPath, t: float | ArrayLike) -> FloatArray:
    """ṗ*(t) = ċ(t) for every agent in m/s: (N, 3) or (K, N, 3)."""
    vel = path.velocity(t)[..., None, :]
    return np.broadcast_to(vel, vel.shape[:-2] + (n, 3)).copy()


class TrackingController:
    """Pure callable controller of Remark 2 for slots on a moving reference.

    Parameters
    ----------
    slots : array_like, shape (N, 3)
        Final formation slots in m.
    edges : sequence of pairs of int
        Formation graph (Morse coupling).
    obstacles : sequence of Sphere or Cylinder
        Static obstacles in m.
    path : StraightPath
        Reference of the formation centre; ``path.goal`` is the final centre.
    config : APFConfig, optional
        Gains (Table 4 defaults).
    obstacle_damping : {"absolute", "relative"}, keyword-only
        Velocity in the obstacle block of D (T13c, D012). ``"absolute"`` (default) uses
        v_i, because obstacles are static; ``"relative"`` uses e_i = v_i − ċ as written in
        main.tex Remark "Moving formation" and is kept only as an ablation.
    gyro_frame : {"relative", "absolute"}, keyword-only
        Velocity crossed with ω_i (T13e, D014). ``"relative"`` (default): ω_i × e_i as in
        main.tex Remark "Moving formation"; ``"absolute"``: ω_i × v_i, which does no work on
        the absolute velocity. ω_i itself is the same in both.
    push_cap : float, keyword-only
        Norm limit for the velocity-independent tracking terms in m/s² (T13h).
    gyro_cap : float, keyword-only
        Norm limit for the total gyro vector in 1/s (T13h).
        A finite cap requires both absolute frames and finite attraction_cap.
    """

    def __init__(
        self,
        slots: ArrayLike,
        edges: Sequence[tuple[int, int]],
        obstacles: Sequence[Sphere | Cylinder],
        path: StraightPath,
        config: APFConfig | None = None,
        *,
        obstacle_damping: ObstacleDamping = "absolute",
        gyro_frame: GyroFrame = "relative",
        push_cap: float = math.inf,
        gyro_cap: float = math.inf,
    ) -> None:
        if obstacle_damping not in _OBSTACLE_DAMPING:
            raise ValueError(f"obstacle_damping must be one of {_OBSTACLE_DAMPING}")
        if gyro_frame not in _GYRO_FRAME:
            raise ValueError(f"gyro_frame must be one of {_GYRO_FRAME}")
        if not push_cap > 0 or not gyro_cap >= 0:
            raise ValueError("push_cap must be positive and gyro_cap nonnegative")
        if math.isfinite(push_cap) or math.isfinite(gyro_cap):
            if obstacle_damping != "absolute" or gyro_frame != "absolute":
                raise ValueError("saturation caps require absolute obstacle_damping and gyro_frame")
            if config is None or not math.isfinite(config.attraction_cap):
                raise ValueError("saturation caps require finite attraction_cap")
        self.push_cap = push_cap
        self.gyro_cap = gyro_cap
        self.obstacle_damping: ObstacleDamping = obstacle_damping
        self.gyro_frame: GyroFrame = gyro_frame
        self.base = APFController(slots, edges, obstacles, config)
        self.path = path
        self.config = self.base.config
        self.geometry = self.base.geometry
        self.obstacles = self.base.obstacles
        self.slots = self.base.slots

    def validate_state(self, p: ArrayLike, v: ArrayLike) -> tuple[FloatArray, FloatArray]:
        """See :meth:`APFController.validate_state`."""
        return self.base.validate_state(p, v)

    def components(
        self, p: ArrayLike, v: ArrayLike, *, slots: ArrayLike | None = None
    ) -> ControlComponents:
        """See :meth:`APFController.components`."""
        return self.base.components(p, v, slots=slots)

    def slots_at(self, t: float | ArrayLike) -> FloatArray:
        """Moving slots p*(t) in m at time ``t`` in s."""
        return moving_slots(self.slots, self.path, t)

    def slot_velocity(self, t: float | ArrayLike) -> FloatArray:
        """Slot velocities ṗ*(t) in m/s at time ``t`` in s."""
        return moving_slot_velocity(len(self.slots), self.path, t)

    def __call__(self, t: float, p: ArrayLike, v: ArrayLike) -> FloatArray:
        """Acceleration command in m/s² at time ``t`` in s."""
        p, v = self.validate_state(p, v)
        cdot = self.path.velocity(t)
        e = v - cdot
        # T13c / D012: the obstacle block of D acts on v (static obstacles); attraction and
        # pair blocks act on e (pair terms only see v_i − v_j, equal for v and e).
        v_obs = v if self.obstacle_damping == "absolute" else None
        slots = self.slots_at(t)
        terms = self.base.components(p, e, slots=slots, v_obstacle=v_obs)
        c = self.config
        # T13e / D014: ω × v (absolute) or ω × e (relative, Remark 2); ω is the same.
        omega = terms.omega
        if math.isfinite(self.gyro_cap):
            omega = omega * _norm_scale(omega, self.gyro_cap)
        gyro = terms.gyroscopic if self.gyro_frame == "relative" else _cross(omega, v)
        # Remark 2, main.tex, with D e -> k_a e + [Q]_+ v + D_pair e (T13c; differs from paper)
        cddot = self.path.acceleration(t)
        command = cddot + terms.force - c.kd * e - c.kr * terms.damping + gyro
        if math.isfinite(self.push_cap):
            # T13h: replace only T_i, obtaining H_a cdot from the exact attraction Hessian.
            track = p - slots
            track2 = np.einsum("ij,ij->i", track, track)
            _, attraction, h_cdot = _capped_attraction(
                track, track2, np.broadcast_to(cdot, p.shape), c
            )
            push = cddot + attraction + c.kd * cdot + c.kr * h_cdot
            command += (_norm_scale(push, self.push_cap) - 1.0) * push
        return command
