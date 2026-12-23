"""Named control-law presets (T13g; spec: docs/specs/T13g-preset-random-geometry.md).

This module is the only place a preset is defined. A preset only selects options that
already exist; the defaults of :class:`~uavapf.control.apf.APFConfig` and
:class:`~uavapf.control.tracking.TrackingController` do not change.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from uavapf.control.apf import APFConfig


@dataclass(frozen=True, slots=True)
class LawPreset:
    """Values of the four law options of D012-D015.

    Attributes
    ----------
    goal_cap : float
        R in m of the bounded goal factor (D013).
    attraction_cap : float
        F in m/s² of the capped attraction (D015).
    obstacle_damping : str
        Velocity in the obstacle block of D under tracking (D012).
    gyro_frame : str
        Velocity in the gyroscopic term under tracking (D014).
    """

    goal_cap: float
    attraction_cap: float
    obstacle_damping: str
    gyro_frame: str

    def config(self, base: APFConfig | None = None) -> APFConfig:
        """``base`` (default ``APFConfig()``) with this preset's goal_cap and attraction_cap."""
        return dataclasses.replace(
            APFConfig() if base is None else base,
            goal_cap=self.goal_cap,
            attraction_cap=self.attraction_cap,
        )

    def tracking_options(self) -> dict[str, str]:
        """Keyword arguments for :class:`~uavapf.control.tracking.TrackingController`."""
        return {"obstacle_damping": self.obstacle_damping, "gyro_frame": self.gyro_frame}


PRESETS: Mapping[str, LawPreset] = MappingProxyType(
    {
        # T13g: D013 (R = 1.5 m), D015 (F = 2 m/s²), D012 and D014 in the absolute frame
        "proposed": LawPreset(
            goal_cap=1.5, attraction_cap=2.0, obstacle_damping="absolute", gyro_frame="absolute"
        ),
    }
)


def law_preset(name: str) -> LawPreset:
    """Return the preset called ``name``; ``ValueError`` if there is none."""
    try:
        return PRESETS[name]
    except KeyError:
        raise ValueError(f"unknown preset {name!r}; choose one of {sorted(PRESETS)}") from None
