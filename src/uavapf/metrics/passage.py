"""S4 passage: where each agent last crossed the entrance-wall plane (spec: T17 §2).

The entrance wall of S4 (``scenarios.generate._s4``) is a row of equal cylinders at one x,
with the corridor opening in the middle. An agent that squeezed through the corridor last
crossed that plane inside the opening; one that flew around the wall crossed it beyond a
wall end. ``RunMetrics`` is not changed; the runner stores the counts as extra columns.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

import numpy as np
from numpy.typing import ArrayLike, NDArray

from uavapf.geometry import Cylinder

THROUGH, AROUND, NEVER, INSIDE = "through", "around", "never", "inside"
_TOL = 1e-9  # m, cylinders within this of the smallest x belong to the entrance plane


@dataclass(frozen=True, slots=True)
class EntranceWall:
    """Entrance-wall plane of an S4 scenario, all in m.

    Attributes
    ----------
    x : float
        Plane x = const through the entrance-wall cylinder axes.
    y_centre : float
        Corridor centre line (the random-geometry shift dy; 0 for fixed geometry).
    half_opening : float
        Free half-width of the opening in the plane (w/2, between cylinder surfaces).
    y_low, y_high : float
        y of the outer surface of the wall end on the -y and on the +y side.
    """

    x: float
    y_centre: float
    half_opening: float
    y_low: float
    y_high: float


def entrance_wall(obstacles: Iterable[object]) -> EntranceWall:
    """Entrance wall of an S4 obstacle list (fixed or random geometry, open or closed).

    The entrance-wall cylinders and the first cylinder of each corridor wall share the
    smallest axis x. In that plane the opening is the largest gap between neighbouring
    cylinder axes (the corridor, >= 4 m, against a pitch below 2 r elsewhere): its middle is
    the centre line and half of it minus r the free half-width.

    Raises
    ------
    ValueError
        If the obstacles are not cylinders of one radius with at least 4 in that plane.
    """
    obs = list(obstacles)
    if not obs or not all(isinstance(ob, Cylinder) for ob in obs):
        raise ValueError("entrance_wall needs the S4 obstacles (cylinders only)")
    radius = {ob.radius for ob in obs}
    if len(radius) != 1:
        raise ValueError("entrance_wall needs cylinders of one radius (the S4 wall)")
    (r,) = radius
    xy = np.array([ob.center_xy for ob in obs], dtype=np.float64)
    x = float(xy[:, 0].min())
    ys = np.sort(xy[np.abs(xy[:, 0] - x) <= _TOL, 1])
    if len(ys) < 4:
        raise ValueError("entrance_wall: fewer than 4 cylinders in the entrance plane")
    i = int(np.argmax(np.diff(ys)))  # the opening: cylinders i and i + 1 bound the corridor
    lo, hi = float(ys[i]), float(ys[i + 1])
    return EntranceWall(
        x=x,
        y_centre=0.5 * (lo + hi),
        half_opening=0.5 * (hi - lo) - r,
        y_low=float(ys[0]) - r,
        y_high=float(ys[-1]) + r,
    )


def passage_labels(p: ArrayLike, wall: EntranceWall) -> NDArray[np.str_]:
    """Per agent: "through", "around", "never" or "inside" (spec T17 §2).

    A crossing is a step k -> k+1 where ``x >= wall.x`` changes, in either direction. The
    last crossing decides, at y linearly interpolated to the plane: |y - y_centre| <
    ``half_opening`` is "through", y < ``y_low`` or y > ``y_high`` is "around", otherwise
    "inside" (in the wall material; needs a step longer than the material depth). No crossing
    is "never".

    Parameters
    ----------
    p : array_like, shape (K, N, 3)
        Positions in m, K >= 1 stored steps.
    wall : EntranceWall
        From :func:`entrance_wall`.
    """
    traj = np.asarray(p, dtype=np.float64)
    if traj.ndim != 3 or traj.shape[2] != 3 or traj.shape[0] < 1:
        raise ValueError(f"p must have shape (K, N, 3), got {np.shape(p)}")
    n = traj.shape[1]
    labels = np.full(n, NEVER, dtype="<U7")
    side = traj[:, :, 0] >= wall.x
    change = side[1:] != side[:-1]  # (K-1, N)
    crossed = change.any(axis=0)
    if not crossed.any():
        return labels
    k = change.shape[0] - 1 - np.argmax(change[::-1], axis=0)  # last crossing step
    agents = np.flatnonzero(crossed)
    a, b = traj[k[agents], agents], traj[k[agents] + 1, agents]
    s = (wall.x - a[:, 0]) / (b[:, 0] - a[:, 0])  # x differs: the side changed
    y = a[:, 1] + s * (b[:, 1] - a[:, 1])
    around = (y < wall.y_low) | (y > wall.y_high)
    through = np.abs(y - wall.y_centre) < wall.half_opening
    labels[agents] = np.where(through, THROUGH, np.where(around, AROUND, INSIDE))
    return labels


def passage_counts(p: ArrayLike, wall: EntranceWall) -> dict[str, int]:
    """Agents per label "through", "around", "never" (an "inside" agent is in none)."""
    labels = passage_labels(p, wall)
    return {key: int(np.sum(labels == key)) for key in (THROUGH, AROUND, NEVER)}
