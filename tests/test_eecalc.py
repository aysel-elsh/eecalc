import math

import pytest

import eecalc as ee
from eecalc.cli import main


# --- units ----------------------------------------------------------------
@pytest.mark.parametrize(
    "s, expected",
    [
        ("4.7k", 4700),
        ("4k7", 4700),
        ("2M2", 2.2e6),
        ("4R7", 4.7),
        ("0R1", 0.1),
        ("100nF", 100e-9),
        ("10 uH", 10e-6),
        ("10µF", 10e-6),
        ("1e3", 1000),
        ("3.3V", 3.3),
        ("50ohm", 50),
        (220, 220),
    ],
)
def test_parse(s, expected):
    assert ee.parse(s) == pytest.approx(expected)


def test_parse_rejects_garbage():
    with pytest.raises(ValueError):
        ee.parse("banana")


def test_fmt():
    assert ee.fmt(4700, "Ω") == "4.7 kΩ"
    assert ee.fmt(1e-7, "F") == "100 nF"
    assert ee.fmt(0.5, "W") == "500 mW"


# --- E-series -------------------------------------------------------------
def test_series_lengths():
    for name, n in [("E3", 3), ("E6", 6), ("E12", 12), ("E24", 24), ("E48", 48), ("E96", 96), ("E192", 192)]:
        assert len(ee.SERIES[name]) == n


@pytest.mark.parametrize(
    "value, series, expected",
    [(4600, "E12", 4700), (1000, "E24", 1000), (9900, "E12", 10000), (5.0, "E96", 4.99), (14.2e3, "E96", 14.3e3)],
)
def test_nearest(value, series, expected):
    assert ee.nearest(value, series) == pytest.approx(expected)


def test_divider_pair_5v_to_3v3():
    p = ee.divider_pair(3.3 / 5, "E24")
    assert abs(p.error_pct) < 0.5
    assert p.r_bottom / (p.r_top + p.r_bottom) == pytest.approx(p.ratio)


# --- PCB ------------------------------------------------------------------
def test_trace_width_matches_ipc2221_reference():
    # Well-known reference point: 1 A, 10 °C, 1 oz outer ~ 11.8 mil (0.30 mm)
    w = ee.trace_width(1.0, 10, 1.0, "external")
    assert w.width_mil == pytest.approx(11.8, abs=0.1)
    # internal layers need ~2.6x the width for the same current
    wi = ee.trace_width(1.0, 10, 1.0, "internal")
    assert wi.width_mil / w.width_mil == pytest.approx(2 ** (1 / 0.725), rel=1e-6)


def test_trace_current_is_inverse_of_width():
    w = ee.trace_width(3.0, 20, 2.0)
    assert ee.trace_current(w.width_mm, 20, 2.0) == pytest.approx(3.0)


def test_trace_resistance():
    # 0.254 mm (10 mil) x 1 oz x 1 m ~ 1.95 Ω at 20 °C
    r = ee.trace_resistance(0.254, 1000, 1.0, temp_c=20)
    assert r == pytest.approx(1.95, rel=0.01)


def test_microstrip_50ohm_ballpark():
    z = ee.microstrip_impedance(0.3, 0.2, 4.4)
    assert 45 < z < 60


# --- circuits -------------------------------------------------------------
def test_parallel_series():
    assert ee.parallel(1000, 1000) == pytest.approx(500)
    assert ee.series(1, 2, 3) == 6


def test_divider_vout_with_load():
    assert ee.divider_vout(10, 10e3, 10e3) == pytest.approx(5)
    assert ee.divider_vout(10, 10e3, 10e3, r_load=10e3) == pytest.approx(10 / 3)


def test_rc_cutoff():
    assert ee.rc_cutoff(1e3, 159.155e-9) == pytest.approx(1000, rel=1e-4)


def test_rc_for_cutoff_hits_target():
    pick = ee.rc_for_cutoff(1000)
    assert abs(pick.error_pct) < 3


def test_lc_resonance():
    assert ee.lc_resonance(10e-6, 100e-9) == pytest.approx(1 / (2 * math.pi * math.sqrt(1e-12)))


def test_led_resistor_rounds_up():
    r = ee.led_resistor(5, 2.0, 0.02)
    assert r.exact_ohms == pytest.approx(150)
    assert r.standard_ohms == pytest.approx(150)
    r = ee.led_resistor(12, 3.1, 0.02, n_leds=3)  # 140 Ω exact
    assert r.standard_ohms >= r.exact_ohms
    assert r.actual_current_a <= 0.02


def test_led_resistor_bad_supply():
    with pytest.raises(ValueError):
        ee.led_resistor(3.3, 3.2, 0.02, n_leds=2)


def test_power():
    assert ee.power(v=12, r=6) == {"v": 12, "i": 2, "r": 6, "p": 24}


# --- colour code ----------------------------------------------------------
# Reference examples are the figures in IEC 60062:2016.
@pytest.mark.parametrize(
    "bands, ohms, tol",
    [
        ("blue grey red", 6.8e3, 20),  # IEC 60062 Fig. 1
        ("violet green yellow gold", 750e3, 5),  # Fig. 2
        ("red yellow white orange brown", 249e3, 1),  # Fig. 3
        ("yellow violet gold gold", 4.7, 5),
        ("yellow violet silver silver", 0.47, 10),
        ("brown black black red none", 10e3, 20),
        ("Brown, Black, Orange, Gold", 10e3, 5),
        ("gray purple red gold", 8.7e3, 5),
    ],
)
def test_decode_bands(bands, ohms, tol):
    c = ee.decode_bands(bands)
    assert c.ohms == pytest.approx(ohms)
    assert c.tolerance_pct == tol


def test_decode_six_bands_reads_tcr():
    c = ee.decode_bands("brown", "black", "black", "red", "brown", "red")
    assert (c.ohms, c.tolerance_pct, c.tcr_ppm_k) == (10e3, 1.0, 50)
    assert c.min_ohms == pytest.approx(9900)
    assert c.max_ohms == pytest.approx(10100)


@pytest.mark.parametrize(
    "bands",
    [
        "gold red red",  # gold is not a digit
        "red red white pink",  # pink is not a tolerance
        "red red red red red white",  # white has no TCR
        "red red",  # too few
        "red red red red red red red",  # too many
        "red tan red",  # not a colour
        "red none red gold",  # only the tolerance band can be missing
    ],
)
def test_decode_rejects_invalid_bands(bands):
    with pytest.raises(ValueError):
        ee.decode_bands(bands)


@pytest.mark.parametrize(
    "ohms, tol, bands, expected",
    [
        (6.8e3, 20, None, ("blue", "grey", "red")),
        (750e3, 5, None, ("violet", "green", "yellow", "gold")),
        (249e3, 1, None, ("red", "yellow", "white", "orange", "brown")),
        (4.7, 5, None, ("yellow", "violet", "gold", "gold")),
        (0.047, 10, None, ("yellow", "violet", "pink", "silver")),
        (4700, 1, 4, ("yellow", "violet", "red", "brown")),
        (100, 5, 5, ("brown", "black", "black", "black", "gold")),
    ],
)
def test_encode_bands(ohms, tol, bands, expected):
    assert ee.encode_bands(ohms, tol, bands).bands == expected


@pytest.mark.parametrize("ohms", [0.1, 1, 4.7, 10, 330, 4.7e3, 68e3, 1e6, 2.2e9])
def test_encode_decode_round_trip(ohms):
    c = ee.encode_bands(ohms)
    assert ee.decode_bands(*c.bands).ohms == pytest.approx(ohms)


@pytest.mark.parametrize(
    "ohms, tol, bands",
    [(4750, 5, 4), (4700, 3, None), (0, 5, None), (1e12, 5, None), (0.001, 5, None), (4700, 5, 6)],
)
def test_encode_rejects_what_bands_cannot_show(ohms, tol, bands):
    with pytest.raises(ValueError):
        ee.encode_bands(ohms, tol, bands)


# --- CLI ------------------------------------------------------------------
def test_cli_trace(capsys):
    main(["trace", "1"])
    assert "0.300 mm" in capsys.readouterr().out


def test_cli_accepts_si_prefixes(capsys):
    main(["parallel", "4k7", "4k7"])
    assert capsys.readouterr().out.strip() == "2.35 k"


def test_cli_color_value_to_bands(capsys):
    main(["color", "4k7"])
    assert capsys.readouterr().out.splitlines()[0] == "yellow violet red gold"


def test_cli_color_bands_to_value(capsys):
    main(["colour", "brown", "black", "black", "red", "brown"])
    out = capsys.readouterr().out
    assert "10 kΩ ±1%" in out
    assert "9.9 kΩ to 10.1 kΩ" in out


def test_cli_color_bad_band_exits(capsys):
    with pytest.raises(SystemExit):
        main(["color", "red", "tan", "red"])


# --- linear regulator --------------------------------------------------------
def test_ldo_dissipation_and_junction():
    # SLVA079: P = (Vin - Vout) * Iout + Vin * Iq ; Tj = Ta + P * θJA
    r = ee.linear_regulator(5.0, 3.3, 0.5, i_q_a=0.005, theta_ja=50, t_ambient_c=25)
    assert r.dissipation_w == pytest.approx(1.7 * 0.5 + 5 * 0.005)  # 0.875 W
    assert r.junction_temp_c == pytest.approx(25 + 0.875 * 50)
    assert r.efficiency_pct == pytest.approx(3.3 * 0.5 / (5 * 0.505) * 100)
    assert r.ok


def test_ldo_flags_overheating():
    r = ee.linear_regulator(12, 3.3, 1.0, theta_ja=60, t_ambient_c=40)
    assert r.junction_temp_c == pytest.approx(40 + 8.7 * 60)
    assert not r.ok and r.margin_c < 0


def test_ldo_without_theta_has_no_temperature():
    r = ee.linear_regulator(5, 3.3, 0.1)
    assert r.junction_temp_c is None and r.ok is None


@pytest.mark.parametrize("args", [(3.3, 5, 0.1), (5, 3.3, -1), (0, 0, 1)])
def test_ldo_rejects_bad_input(args):
    with pytest.raises(ValueError):
        ee.linear_regulator(*args)


def test_max_ambient_temp():
    assert ee.max_ambient_temp(1.5, 50, tj_max_c=150) == pytest.approx(75)


# --- decibels ----------------------------------------------------------------
@pytest.mark.parametrize("dbm, watts", [(0, 1e-3), (30, 1.0), (-30, 1e-6), (43, 19.95)])
def test_dbm_round_trip(dbm, watts):
    assert ee.dbm_to_watts(dbm) == pytest.approx(watts, rel=1e-3)
    assert ee.watts_to_dbm(ee.dbm_to_watts(dbm)) == pytest.approx(dbm)


def test_db_ratios():
    assert ee.db_from_power_ratio(100) == pytest.approx(20)
    assert ee.db_from_voltage_ratio(2) == pytest.approx(6.0206, abs=1e-4)
    assert ee.power_ratio_from_db(-3) == pytest.approx(0.5012, abs=1e-4)
    assert ee.voltage_ratio_from_db(-6) == pytest.approx(0.5012, abs=1e-4)


def test_dbu_and_dbv():
    assert ee.dbu_to_volts(0) == pytest.approx(0.7746, abs=1e-4)  # 1 mW into 600 Ω
    assert ee.volts_to_dbv(1) == 0
    assert ee.volts_to_dbu(ee.dbu_to_volts(-10)) == pytest.approx(-10)
    assert ee.dbv_to_volts(-10) == pytest.approx(0.3162, abs=1e-4)


def test_db_rejects_non_positive():
    with pytest.raises(ValueError):
        ee.watts_to_dbm(0)


def test_cli_ldo(capsys):
    main(["ldo", "5", "3.3", "500m", "--theta-ja", "50"])
    out = capsys.readouterr().out
    assert "850 mW" in out and "67.5 °C" in out and "OK" in out


def test_cli_ldo_too_hot(capsys):
    main(["ldo", "12", "3.3", "1", "--theta-ja", "60"])
    assert "TOO HOT" in capsys.readouterr().out


def test_cli_db(capsys):
    main(["db", "--dbm", "30"])
    assert "1 W" in capsys.readouterr().out
    main(["db", "--ratio", "10", "--voltage"])
    assert "20.00 dB" in capsys.readouterr().out


# --- buck converter ----------------------------------------------------------
def test_buck_power_stage():
    # by hand: L = 3.3*(12-3.3)/(0.9*500k*12) = 5.317 uH -> 5.6 uH
    b = ee.buck_converter(12, 3.3, 3, f_sw_hz=500e3, ripple_ratio=0.3, ripple_v=0.033)
    assert b.duty == pytest.approx(0.275)
    assert b.exact_inductance_h == pytest.approx(5.3167e-6, rel=1e-4)
    assert b.inductance_h == pytest.approx(5.6e-6)
    assert b.ripple_current_a == pytest.approx(0.85446, rel=1e-4)
    assert b.peak_current_a == pytest.approx(3.42723, rel=1e-4)
    assert b.min_output_capacitance_f == pytest.approx(6.473e-6, rel=1e-3)


def test_buck_keeps_an_exact_standard_inductor():
    # 5 V from 10 V, 1 A ripple at 250 kHz needs exactly 10 uH
    b = ee.buck_converter(10, 5, 2, f_sw_hz=250e3, ripple_ratio=0.5)
    assert b.inductance_h == pytest.approx(10e-6)


@pytest.mark.parametrize("vin", [5, 7.3, 12, 24, 48])
@pytest.mark.parametrize("i_out", [0.05, 1, 9])
def test_buck_ripple_never_exceeds_target(vin, i_out):
    b = ee.buck_converter(vin, 3.3, i_out, ripple_ratio=0.3)
    assert b.ripple_current_a <= 0.3 * i_out * (1 + 1e-6)


@pytest.mark.parametrize(
    "args, kw",
    [((3.3, 5, 1), {}), ((12, 3.3, 0), {}), ((12, 3.3, 1, 0), {}),
     ((12, 3.3, 1), {"ripple_ratio": 0}), ((12, 3.3, 1), {"ripple_v": 0})],
)
def test_buck_rejects_bad_input(args, kw):
    with pytest.raises(ValueError):
        ee.buck_converter(*args, **kw)


def test_cli_buck(capsys):
    main(["buck", "12", "3.3", "3", "--fsw", "500k"])
    out = capsys.readouterr().out
    assert "27.5%" in out and "5.6 uH" in out and "3.43 A" in out
