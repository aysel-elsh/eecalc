"""Buck (step-down) converter power stage: inductor, ripple and output capacitor.

Formulas follow TI's application report SLVA477B, *Basic Calculation of a Buck
Converter's Power Stage*, for continuous conduction mode with ideal switches:

    D     = V_OUT / V_IN
    L     = V_OUT * (V_IN - V_OUT) / (ΔI_L * f_SW * V_IN)
    I_pk  = I_OUT + ΔI_L / 2
    C_OUT = ΔI_L / (8 * f_SW * ΔV_OUT)

These give a starting point. The converter's datasheet has the final word on the
allowed inductor and capacitor range, and ceramic capacitors lose a lot of their
rated value under DC bias.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .eseries import values

__all__ = ["BuckConverter", "buck_converter"]


@dataclass(frozen=True)
class BuckConverter:
    duty: float
    exact_inductance_h: float
    inductance_h: float
    """Next standard value at or above the exact one, so ripple stays under target."""
    ripple_current_a: float
    """Peak-to-peak inductor ripple with the standard inductor."""
    peak_current_a: float
    """The inductor's saturation current must be above this."""
    min_output_capacitance_f: float
    """Effective (DC-biased) capacitance, ignoring ESR."""


def _standard_at_or_above(value: float, series: str) -> float:
    # the 1e-9 slack keeps an exact standard value from being bumped to the next one
    return values(series, value * (1 - 1e-9), value * 10)[0]


def buck_converter(
    vin: float,
    vout: float,
    i_out_a: float,
    f_sw_hz: float = 500e3,
    ripple_ratio: float = 0.3,
    ripple_v: float | None = None,
    series: str = "E12",
) -> BuckConverter:
    """Size the inductor and output capacitor of a buck converter.

    ``ripple_ratio`` is the inductor ripple as a fraction of the output current;
    SLVA477B suggests 0.2 to 0.4. ``ripple_v`` is the allowed peak-to-peak output
    ripple and defaults to 1 % of Vout. For a range of input voltages use the
    highest one, which is the worst case for ripple.

    >>> b = buck_converter(12, 3.3, 3, f_sw_hz=500e3)
    >>> round(b.duty, 3), round(b.exact_inductance_h * 1e6, 2), round(b.inductance_h * 1e6, 2)
    (0.275, 5.32, 5.6)
    """
    for name, v in (("Vin", vin), ("Vout", vout), ("output current", i_out_a), ("switching frequency", f_sw_hz)):
        if not (v > 0 and math.isfinite(v)):
            raise ValueError(f"{name} must be positive")
    if vout >= vin:
        raise ValueError(f"Vout ({vout} V) must be below Vin ({vin} V) for a buck converter")
    if not 0 < ripple_ratio <= 2:
        # above 2 the inductor current would reach zero and these formulas stop applying
        raise ValueError("ripple_ratio must be above 0 and at most 2 (continuous conduction)")
    if ripple_v is None:
        ripple_v = 0.01 * vout
    if ripple_v <= 0:
        raise ValueError("output ripple voltage must be positive")

    volt_seconds = vout * (vin - vout) / (f_sw_hz * vin)
    exact = volt_seconds / (ripple_ratio * i_out_a)
    std = _standard_at_or_above(exact, series)
    ripple = volt_seconds / std
    return BuckConverter(
        duty=vout / vin,
        exact_inductance_h=exact,
        inductance_h=std,
        ripple_current_a=ripple,
        peak_current_a=i_out_a + ripple / 2,
        min_output_capacitance_f=ripple / (8 * f_sw_hz * ripple_v),
    )
