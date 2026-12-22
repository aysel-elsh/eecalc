"""eecalc: the electronics calculations you keep Googling, as a Python library.

Example::

    import eecalc as ee
    ee.trace_width(2.0).width_mm      # IPC-2221, 10 °C rise, 1 oz, outer layer
    ee.nearest(4600, "E12")           # 4700.0
    ee.led_resistor(5, 2.0, 0.02)     # 150 Ω, 1/8 W is enough
"""

from .buck import buck_converter
from .circuits import (
    divider_vout,
    lc_resonance,
    led_resistor,
    parallel,
    power,
    rc_cutoff,
    rc_for_cutoff,
    reactance_c,
    reactance_l,
    rl_cutoff,
    series,
    time_constant,
)
from .decibels import (
    db_from_power_ratio,
    db_from_voltage_ratio,
    dbm_to_watts,
    dbu_to_volts,
    dbv_to_volts,
    power_ratio_from_db,
    voltage_ratio_from_db,
    volts_to_dbu,
    volts_to_dbv,
    watts_to_dbm,
)
from .colorcode import COLORS, decode_bands, encode_bands
from .eseries import SERIES, divider_pair, nearest, values
from .pcb import microstrip_impedance, trace_current, trace_resistance, trace_width
from .regulator import linear_regulator, max_ambient_temp
from .units import fmt, parse

__version__ = "0.3.0"

__all__ = [
    "COLORS",
    "SERIES",
    "buck_converter",
    "db_from_power_ratio",
    "db_from_voltage_ratio",
    "dbm_to_watts",
    "dbu_to_volts",
    "dbv_to_volts",
    "decode_bands",
    "divider_pair",
    "divider_vout",
    "encode_bands",
    "fmt",
    "lc_resonance",
    "led_resistor",
    "linear_regulator",
    "max_ambient_temp",
    "microstrip_impedance",
    "nearest",
    "parallel",
    "parse",
    "power",
    "power_ratio_from_db",
    "rc_cutoff",
    "rc_for_cutoff",
    "reactance_c",
    "reactance_l",
    "rl_cutoff",
    "series",
    "time_constant",
    "trace_current",
    "trace_resistance",
    "trace_width",
    "values",
    "voltage_ratio_from_db",
    "volts_to_dbu",
    "volts_to_dbv",
    "watts_to_dbm",
]
