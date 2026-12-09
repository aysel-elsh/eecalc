"""Resistor colour code (IEC 60062:2016): read bands into a value, or pick bands for a value.

Bands are read left to right, starting from the end nearest a lead (the
tolerance band is usually set apart or wider). Colour names are case-insensitive
and accept the usual spellings: "grey"/"gray", "violet"/"purple".
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .units import fmt

__all__ = ["COLORS", "ColorCode", "decode_bands", "encode_bands"]

# name: (digit, multiplier, tolerance %, TCR ppm/K). None = not defined for that use.
# IEC 60062:2016 Table 1. Yellow and grey tolerances (0.02 %, 0.01 %) are new in
# the 2016 edition; older parts may use grey for 0.05 %.
COLORS: dict[str, tuple[int | None, float | None, float | None, int | None]] = {
    "pink": (None, 1e-3, None, None),
    "silver": (None, 1e-2, 10.0, None),
    "gold": (None, 1e-1, 5.0, None),
    "black": (0, 1e0, None, 250),
    "brown": (1, 1e1, 1.0, 100),
    "red": (2, 1e2, 2.0, 50),
    "orange": (3, 1e3, 0.05, 15),
    "yellow": (4, 1e4, 0.02, 25),
    "green": (5, 1e5, 0.5, 20),
    "blue": (6, 1e6, 0.25, 10),
    "violet": (7, 1e7, 0.1, 5),
    "grey": (8, 1e8, 0.01, 1),
    "white": (9, 1e9, None, None),
}

_ALIASES = {"gray": "grey", "purple": "violet", "none": "none", "": "none"}
_NO_BAND_TOLERANCE = 20.0


@dataclass(frozen=True)
class ColorCode:
    ohms: float
    tolerance_pct: float
    tcr_ppm_k: int | None
    bands: tuple[str, ...]

    @property
    def min_ohms(self) -> float:
        return self.ohms * (1 - self.tolerance_pct / 100)

    @property
    def max_ohms(self) -> float:
        return self.ohms * (1 + self.tolerance_pct / 100)

    def __str__(self) -> str:
        s = f"{fmt(self.ohms, 'Ω')} ±{self.tolerance_pct:g}%"
        if self.tcr_ppm_k is not None:
            s += f", {self.tcr_ppm_k} ppm/K"
        return s


def _color(name: str) -> str:
    key = name.strip().lower()
    key = _ALIASES.get(key, key)
    if key != "none" and key not in COLORS:
        raise ValueError(f"unknown colour {name!r}; use one of {', '.join(COLORS)}")
    return key


def _lookup(color: str, field: int, what: str):
    value = COLORS[color][field]
    if value is None:
        raise ValueError(f"{color} is not a valid {what} band")
    return value


def decode_bands(*bands: str) -> ColorCode:
    """Read 3, 4, 5 or 6 colour bands into a resistance.

    3 bands: digit, digit, multiplier (±20 %).
    4 bands: digit, digit, multiplier, tolerance.
    5 bands: digit, digit, digit, multiplier, tolerance.
    6 bands: as 5, plus temperature coefficient.

    Also accepts one string: ``decode_bands("yellow violet red gold")``.

    >>> decode_bands("yellow", "violet", "red", "gold").ohms
    4700.0
    >>> str(decode_bands("brown black black red brown"))
    '10 kΩ ±1%'
    """
    if len(bands) == 1 and isinstance(bands[0], str):
        bands = tuple(bands[0].replace(",", " ").split())
    colors = [_color(b) for b in bands]
    n = len(colors)
    if n not in (3, 4, 5, 6):
        raise ValueError(f"expected 3 to 6 bands, got {n}")
    if "none" in colors[:-1] or (n == 3 and colors[-1] == "none"):
        raise ValueError("only the tolerance band can be 'none'")

    n_digits = 2 if n <= 4 else 3
    digits = [_lookup(c, 0, "digit") for c in colors[:n_digits]]
    multiplier = _lookup(colors[n_digits], 1, "multiplier")
    value = int("".join(map(str, digits))) * multiplier

    tolerance = _NO_BAND_TOLERANCE
    if n >= 4 and colors[n_digits + 1] != "none":
        tolerance = _lookup(colors[n_digits + 1], 2, "tolerance")
    tcr = _lookup(colors[5], 3, "temperature coefficient") if n == 6 else None

    return ColorCode(round(value, 12), tolerance, tcr, tuple(colors))


def encode_bands(ohms: float, tolerance_pct: float = 5.0, bands: int | None = None) -> ColorCode:
    """Colour bands for a resistance.

    ``bands`` is 4 (two significant digits) or 5 (three). By default it is 4
    for tolerances of 2 % and wider, else 5, matching common practice. At
    ±20 % there is no tolerance band, so you get one band fewer.
    Raises ``ValueError`` if the value needs more significant digits than the
    bands can show, so you never get bands for a value you didn't ask for.

    >>> encode_bands(4700).bands
    ('yellow', 'violet', 'red', 'gold')
    >>> encode_bands(10e3, 1).bands
    ('brown', 'black', 'black', 'red', 'brown')
    """
    if not (ohms > 0 and math.isfinite(ohms)):
        raise ValueError("resistance must be a positive number")
    tol = {v[2]: k for k, v in COLORS.items() if v[2] is not None}
    if tolerance_pct != _NO_BAND_TOLERANCE and tolerance_pct not in tol:
        allowed = ", ".join(f"{t:g}" for t in sorted([*tol, _NO_BAND_TOLERANCE]))
        raise ValueError(f"no tolerance band for ±{tolerance_pct:g}%; use one of {allowed}")
    if bands is None:
        bands = 4 if tolerance_pct >= 2 else 5
    if bands not in (4, 5):
        raise ValueError("bands must be 4 or 5")

    n_digits = bands - 2
    exponent = math.floor(math.log10(ohms)) - (n_digits - 1)
    mantissa = ohms / 10.0**exponent
    if abs(mantissa - round(mantissa)) > 1e-6 * mantissa:
        raise ValueError(
            f"{fmt(ohms, 'Ω')} needs more than {n_digits} significant digits for {bands} bands"
        )
    mantissa = round(mantissa)
    if mantissa >= 10**n_digits:  # e.g. 9.999... rounded up
        mantissa //= 10
        exponent += 1
    mult_color = next(
        (k for k, v in COLORS.items() if v[1] and math.isclose(v[1], 10.0**exponent)), None
    )
    if mult_color is None:
        raise ValueError(f"{fmt(ohms, 'Ω')} is outside the colour-code range")

    digit_color = {v[0]: k for k, v in COLORS.items() if v[0] is not None}
    colors = [digit_color[int(d)] for d in str(mantissa).zfill(n_digits)]
    colors.append(mult_color)
    if tolerance_pct != _NO_BAND_TOLERANCE:  # ±20 % has no tolerance band
        colors.append(tol[tolerance_pct])
    value = round(mantissa * 10.0**exponent, 12)
    return ColorCode(value, tolerance_pct, None, tuple(colors))
