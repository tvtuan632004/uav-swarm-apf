"""APF with a moving formation centre (main.tex Remark "Moving formation"; D009, D010).

Spec: docs/specs/T13b-tracking.md §2. Slots ride the reference path,
p_i*(t) = c(t) + δ_i with δ_i = slots_i − goal; the T1 goal factor stays on the final
slots (D010), handled inside ``APFController.components``. The obstacle block of the
damping acts on the absolute velocity (docs/specs/T13c-damping-frame.md, D012); the
gyroscopic term can act on it too (``gyro_frame``, docs/specs/T13e-goal-cap-gyro.md, D014).
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Literal

import numpy as np
from numpy.typing import ArrayLike, NDArray

from uavapf.control.apf import APFConfig, APFController, ControlComponents, _cross
from uavapf.control.reference import StraightPath
from uavapf.geometry import Cylinder, Sphere

FloatArray = NDArray[np.float64]
ObstacleDamping = Literal["absolute", "relative"]
_OBSTACLE_DAMPING = ("absolute", "relative")
GyroFrame = Literal["relative", "absolute"]
_GYRO_FRAME = ("relative", "absolute")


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
    ) -> None:
        if obstacle_damping not in _OBSTACLE_DAMPING:
            raise ValueError(f"obstacle_damping must be one of {_OBSTACLE_DAMPING}")
        if gyro_frame not in _GYRO_FRAME:
            raise ValueError(f"gyro_frame must be one of {_GYRO_FRAME}")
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
        e = v - self.path.velocity(t)
        # T13c / D012: the obstacle block of D acts on v (static obstacles); attraction and
        # pair blocks act on e (pair terms only see v_i − v_j, equal for v and e).
        v_obs = v if self.obstacle_damping == "absolute" else None
        terms = self.base.components(p, e, slots=self.slots_at(t), v_obstacle=v_obs)
        c = self.config
        # T13e / D014: ω × v (absolute) or ω × e (relative, Remark 2); ω is the same.
        gyro = terms.gyroscopic if self.gyro_frame == "relative" else _cross(terms.omega, v)
        # Remark 2, main.tex, with D e -> k_a e + [Q]_+ v + D_pair e (T13c; differs from paper)
        return self.path.acceleration(t) + terms.force - c.kd * e - c.kr * terms.damping + gyro
