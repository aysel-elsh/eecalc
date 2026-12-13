"""Linear regulator (LDO) power dissipation and junction temperature.

Formulas follow TI's application report SLVA079, *Understanding the Terms and
Definitions of LDO Voltage Regulators*, and the JEDEC JESD51 definition of
junction-to-ambient thermal resistance:

    P_D = (V_IN - V_OUT) * I_OUT + V_IN * I_Q
    T_J = T_A + P_D * θ_JA
"""

from __future__ import annotations

from dataclasses import dataclass

__all__ = ["LinearRegulator", "linear_regulator", "max_ambient_temp"]


@dataclass(frozen=True)
class LinearRegulator:
    dissipation_w: float
    efficiency_pct: float
    junction_temp_c: float | None
    margin_c: float | None
    """Degrees left before ``tj_max_c``; negative means the part will overheat."""

    @property
    def ok(self) -> bool | None:
        """True if the junction stays under its limit (None if θJA was not given)."""
        return None if self.margin_c is None else self.margin_c >= 0


def linear_regulator(
    vin: float,
    vout: float,
    i_load_a: float,
    i_q_a: float = 0.0,
    theta_ja: float | None = None,
    t_ambient_c: float = 25.0,
    tj_max_c: float = 125.0,
) -> LinearRegulator:
    """Heat and junction temperature of a linear regulator.

    ``theta_ja`` is the junction-to-ambient thermal resistance in °C/W from the
    datasheet (it depends heavily on the PCB copper around the part).

    >>> r = linear_regulator(5, 3.3, 0.5, theta_ja=50)
    >>> round(r.dissipation_w, 3), round(r.junction_temp_c, 1), r.ok
    (0.85, 67.5, True)
    """
    if vin <= 0 or vout <= 0:
        raise ValueError("Vin and Vout must be positive")
    if vout >= vin:
        raise ValueError(f"Vout ({vout} V) must be below Vin ({vin} V) for a linear regulator")
    if i_load_a < 0 or i_q_a < 0:
        raise ValueError("currents cannot be negative")
    if theta_ja is not None and theta_ja <= 0:
        raise ValueError("θJA must be positive")
    p = (vin - vout) * i_load_a + vin * i_q_a
    p_in = vin * (i_load_a + i_q_a)
    eff = vout * i_load_a / p_in * 100 if p_in > 0 else 0.0
    if theta_ja is None:
        return LinearRegulator(p, eff, None, None)
    tj = t_ambient_c + p * theta_ja
    return LinearRegulator(p, eff, tj, tj_max_c - tj)


def max_ambient_temp(dissipation_w: float, theta_ja: float, tj_max_c: float = 125.0) -> float:
    """Hottest ambient (°C) the part can sit in at a given dissipation.

    >>> max_ambient_temp(1.0, 60)
    65.0
    """
    if dissipation_w < 0 or theta_ja <= 0:
        raise ValueError("dissipation must be >= 0 and θJA positive")
    return tj_max_c - dissipation_w * theta_ja
