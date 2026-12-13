"""Decibel conversions (IEC 60027-3).

Power ratios use 10·log10, field quantities (voltage, current) use 20·log10.
dBm is referenced to 1 mW, dBW to 1 W, dBV to 1 V RMS and dBu to 0.7746 V RMS
(1 mW into 600 Ω).
"""

from __future__ import annotations

import math

__all__ = [
    "db_from_power_ratio",
    "db_from_voltage_ratio",
    "power_ratio_from_db",
    "voltage_ratio_from_db",
    "dbm_to_watts",
    "watts_to_dbm",
    "dbv_to_volts",
    "volts_to_dbv",
    "dbu_to_volts",
    "volts_to_dbu",
]

DBU_REF_V = math.sqrt(0.6)  # 0.7746 V RMS: 1 mW into 600 Ω


def _pos(x: float, what: str) -> float:
    if x <= 0:
        raise ValueError(f"{what} must be positive to take a logarithm")
    return x


def db_from_power_ratio(ratio: float) -> float:
    """10·log10(P2/P1).

    >>> db_from_power_ratio(2)  # doctest: +ELLIPSIS
    3.0102...
    """
    return 10 * math.log10(_pos(ratio, "power ratio"))


def db_from_voltage_ratio(ratio: float) -> float:
    """20·log10(V2/V1).

    >>> db_from_voltage_ratio(10)
    20.0
    """
    return 20 * math.log10(_pos(ratio, "voltage ratio"))


def power_ratio_from_db(db: float) -> float:
    """Inverse of :func:`db_from_power_ratio`."""
    return 10 ** (db / 10)


def voltage_ratio_from_db(db: float) -> float:
    """Inverse of :func:`db_from_voltage_ratio`."""
    return 10 ** (db / 20)


def dbm_to_watts(dbm: float) -> float:
    """
    >>> dbm_to_watts(30)
    1.0
    """
    return 1e-3 * 10 ** (dbm / 10)


def watts_to_dbm(watts: float) -> float:
    """
    >>> watts_to_dbm(0.001)
    0.0
    """
    return 10 * math.log10(_pos(watts, "power") / 1e-3)


def dbv_to_volts(dbv: float) -> float:
    """RMS volts for a level in dBV (re 1 V)."""
    return 10 ** (dbv / 20)


def volts_to_dbv(volts: float) -> float:
    """Level in dBV of an RMS voltage."""
    return 20 * math.log10(_pos(volts, "voltage"))


def dbu_to_volts(dbu: float) -> float:
    """
    >>> round(dbu_to_volts(4), 3)  # pro-audio line level
    1.228
    """
    return DBU_REF_V * 10 ** (dbu / 20)


def volts_to_dbu(volts: float) -> float:
    """Level in dBu of an RMS voltage."""
    return 20 * math.log10(_pos(volts, "voltage") / DBU_REF_V)
