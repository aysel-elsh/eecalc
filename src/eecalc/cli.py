"""Command line: ``eecalc <command> ...``. Values accept SI prefixes (4k7, 100n)."""

from __future__ import annotations

import argparse
import sys

from . import buck, circuits, colorcode, decibels, eseries, pcb, regulator
from .units import fmt, parse


def _num(s: str) -> float:
    try:
        return parse(s)
    except ValueError as e:
        raise argparse.ArgumentTypeError(str(e)) from None


def _cmd_trace(a):
    w = pcb.trace_width(a.current, a.rise, a.oz, a.layer)
    print(f"Trace width: {w}")
    print(f"  ({a.current} A, {a.rise} °C rise, {a.oz} oz copper, IPC-2221)")


def _cmd_nearest(a):
    v = eseries.nearest(a.value, a.series)
    err = (v - a.value) / a.value * 100
    print(f"{fmt(v)} ({a.series}, {err:+.2f}% from {fmt(a.value)})")


def _cmd_divider(a):
    p = eseries.divider_pair(a.vout / a.vin, a.series, a.rmin, a.rmax)
    print(f"R_top = {fmt(p.r_top, 'Ω')}, R_bottom = {fmt(p.r_bottom, 'Ω')}")
    print(f"Vout = {a.vin * p.ratio:.4g} V ({p.error_pct:+.2f}%)")
    print(f"Divider current = {fmt(a.vin / (p.r_top + p.r_bottom), 'A')}")


def _cmd_led(a):
    r = circuits.led_resistor(a.supply, a.vf, a.current, a.count, a.series)
    print(f"Resistor: {fmt(r.standard_ohms, 'Ω')} (exact {fmt(r.exact_ohms, 'Ω')})")
    print(f"LED current: {fmt(r.actual_current_a, 'A')}")
    print(f"Resistor power: {fmt(r.resistor_power_w, 'W')} -> use a {r.suggested_rating_w:g} W part")


def _cmd_rc(a):
    if a.f:
        pick = circuits.rc_for_cutoff(a.f, a.c)
        print(f"R = {fmt(pick.r, 'Ω')}, C = {fmt(pick.c, 'F')}")
        print(f"fc = {fmt(pick.cutoff_hz, 'Hz')} ({pick.error_pct:+.2f}%)")
    elif a.r and a.c:
        print(f"fc = {fmt(circuits.rc_cutoff(a.r, a.c), 'Hz')}")
        print(f"tau = {fmt(circuits.time_constant(a.r, a.c), 's')}")
    else:
        sys.exit("give -r and -c, or -f (and optionally -c)")


def _cmd_lc(a):
    print(f"f0 = {fmt(circuits.lc_resonance(a.l, a.c), 'Hz')}")


def _cmd_microstrip(a):
    z = pcb.microstrip_impedance(a.width, a.height, a.er, a.oz)
    print(f"Z0 = {z:.1f} Ω  (IPC-2141 approximation)")


def _cmd_color(a):
    if len(a.args) == 1:
        c = colorcode.encode_bands(parse(a.args[0]), a.tol, a.bands)
        print(" ".join(c.bands))
        print(c)
    else:
        if a.bands is not None or a.tol != 5.0:
            sys.exit("--tol and --bands are for a value, not for colour bands")
        c = colorcode.decode_bands(*a.args)
        print(c)
        print(f"Range: {fmt(c.min_ohms, 'Ω')} to {fmt(c.max_ohms, 'Ω')}")


def _cmd_parallel(a):
    print(fmt(circuits.parallel(*a.values)))


def _cmd_ldo(a):
    r = regulator.linear_regulator(a.vin, a.vout, a.current, a.iq, a.theta_ja, a.ambient, a.tj_max)
    print(f"Dissipation: {fmt(r.dissipation_w, 'W')}  (efficiency {r.efficiency_pct:.0f}%)")
    if r.junction_temp_c is None:
        print("Add --theta-ja (°C/W, from the datasheet) to get the junction temperature")
        return
    print(f"Junction: {r.junction_temp_c:.1f} °C at {a.ambient:g} °C ambient")
    if r.ok:
        print(f"OK: {r.margin_c:.1f} °C below the {a.tj_max:g} °C limit")
    else:
        print(f"TOO HOT: {-r.margin_c:.1f} °C over the {a.tj_max:g} °C limit")


def _cmd_buck(a):
    b = buck.buck_converter(a.vin, a.vout, a.current, a.fsw, a.ripple / 100, a.vripple)
    print(f"Duty cycle: {b.duty * 100:.1f}%")
    print(f"Inductor: {fmt(b.inductance_h, 'H')} (exact {fmt(b.exact_inductance_h, 'H')})")
    print(f"Ripple current: {fmt(b.ripple_current_a, 'A')} peak to peak")
    print(f"Peak current: {fmt(b.peak_current_a, 'A')} -> inductor saturation rating must be higher")
    print(f"Output capacitor: at least {fmt(b.min_output_capacitance_f, 'F')} after DC-bias derating")


def _cmd_db(a):
    if a.dbm is not None:
        print(f"{a.dbm:g} dBm = {fmt(decibels.dbm_to_watts(a.dbm), 'W')}")
    elif a.watts is not None:
        print(f"{fmt(a.watts, 'W')} = {decibels.watts_to_dbm(a.watts):.2f} dBm")
    elif a.ratio is not None:
        kind = "voltage" if a.voltage else "power"
        f = decibels.db_from_voltage_ratio if a.voltage else decibels.db_from_power_ratio
        print(f"{kind} ratio {a.ratio:g} = {f(a.ratio):.2f} dB")
    elif a.db is not None:
        print(f"{a.db:g} dB = power x{decibels.power_ratio_from_db(a.db):.4g}, "
              f"voltage x{decibels.voltage_ratio_from_db(a.db):.4g}")
    else:
        sys.exit("give one of --dbm, --watts, --ratio or --db")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="eecalc", description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("trace", help="PCB trace width for a current (IPC-2221)")
    s.add_argument("current", type=_num, help="current in A")
    s.add_argument("--rise", type=_num, default=10.0, help="temp rise °C (default 10)")
    s.add_argument("--oz", type=_num, default=1.0, help="copper weight oz (default 1)")
    s.add_argument("--layer", default="external", choices=["external", "internal"])
    s.set_defaults(func=_cmd_trace)

    s = sub.add_parser("nearest", help="nearest standard E-series value")
    s.add_argument("value", type=_num)
    s.add_argument("--series", default="E24")
    s.set_defaults(func=_cmd_nearest)

    s = sub.add_parser("divider", help="pick standard resistors for a voltage divider")
    s.add_argument("vin", type=_num)
    s.add_argument("vout", type=_num)
    s.add_argument("--series", default="E24")
    s.add_argument("--rmin", type=_num, default=1e3)
    s.add_argument("--rmax", type=_num, default=100e3)
    s.set_defaults(func=_cmd_divider)

    s = sub.add_parser("led", help="LED series resistor")
    s.add_argument("supply", type=_num, help="supply voltage")
    s.add_argument("vf", type=_num, help="LED forward voltage")
    s.add_argument("--current", type=_num, default=0.02, help="LED current A (default 20m)")
    s.add_argument("--count", type=int, default=1, help="LEDs in series")
    s.add_argument("--series", default="E24")
    s.set_defaults(func=_cmd_led)

    s = sub.add_parser("rc", help="RC filter cutoff, or pick R/C for a cutoff")
    s.add_argument("-r", type=_num)
    s.add_argument("-c", type=_num)
    s.add_argument("-f", type=_num, help="target cutoff Hz")
    s.set_defaults(func=_cmd_rc)

    s = sub.add_parser("lc", help="LC resonant frequency")
    s.add_argument("l", type=_num)
    s.add_argument("c", type=_num)
    s.set_defaults(func=_cmd_lc)

    s = sub.add_parser("microstrip", help="microstrip impedance")
    s.add_argument("width", type=_num, help="trace width mm")
    s.add_argument("height", type=_num, help="dielectric height mm")
    s.add_argument("--er", type=_num, default=4.4)
    s.add_argument("--oz", type=_num, default=1.0)
    s.set_defaults(func=_cmd_microstrip)

    s = sub.add_parser(
        "color",
        aliases=["colour"],
        help="resistor colour code: bands -> value, or value -> bands",
        description="Give 3-6 colours to read a resistor, or one value to get its bands.",
    )
    s.add_argument("args", nargs="+", metavar="BAND_OR_VALUE", help="e.g. 'yellow violet red gold' or 4k7")
    s.add_argument("--tol", type=_num, default=5.0, help="tolerance %% for a value (default 5)")
    s.add_argument("--bands", type=int, choices=[4, 5], help="4 or 5 bands (default: by tolerance)")
    s.set_defaults(func=_cmd_color)

    s = sub.add_parser("ldo", help="linear regulator heat and junction temperature")
    s.add_argument("vin", type=_num)
    s.add_argument("vout", type=_num)
    s.add_argument("current", type=_num, help="load current in A")
    s.add_argument("--iq", type=_num, default=0.0, help="quiescent (ground) current A (default 0)")
    s.add_argument("--theta-ja", type=_num, help="junction-to-ambient °C/W from the datasheet")
    s.add_argument("--ambient", type=_num, default=25.0, help="ambient °C (default 25)")
    s.add_argument("--tj-max", type=_num, default=125.0, help="max junction °C (default 125)")
    s.set_defaults(func=_cmd_ldo)

    s = sub.add_parser("buck", help="buck converter inductor, ripple and output capacitor")
    s.add_argument("vin", type=_num, help="input voltage (use the maximum)")
    s.add_argument("vout", type=_num)
    s.add_argument("current", type=_num, help="output current in A")
    s.add_argument("--fsw", type=_num, default=500e3, help="switching frequency Hz (default 500k)")
    s.add_argument("--ripple", type=_num, default=30.0, help="inductor ripple, %% of output current (default 30)")
    s.add_argument("--vripple", type=_num, help="output ripple V peak to peak (default 1%% of Vout)")
    s.set_defaults(func=_cmd_buck)

    s = sub.add_parser("db", help="decibel conversions: dB, dBm, power and voltage ratios")
    g = s.add_mutually_exclusive_group()
    g.add_argument("--dbm", type=float, help="dBm -> watts")
    g.add_argument("--watts", type=_num, help="watts -> dBm")
    g.add_argument("--ratio", type=_num, help="ratio -> dB (power unless --voltage)")
    g.add_argument("--db", type=float, help="dB -> power and voltage ratios")
    s.add_argument("--voltage", action="store_true", help="treat --ratio as a voltage ratio (20·log10)")
    s.set_defaults(func=_cmd_db)

    s = sub.add_parser("parallel", help="resistors in parallel")
    s.add_argument("values", type=_num, nargs="+")
    s.set_defaults(func=_cmd_parallel)
    return p


def main(argv: list[str] | None = None) -> None:
    args = build_parser().parse_args(argv)
    try:
        args.func(args)
    except ValueError as e:
        sys.exit(f"error: {e}")


if __name__ == "__main__":
    main()
