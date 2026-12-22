# eecalc

**The electronics calculations you keep Googling, as one small Python library and CLI.**

No dependencies. Every formula cites its source and is tested against reference values.

```bash
pip install git+https://github.com/aysel-elsh/eecalc
```

## CLI

Values take SI prefixes and RKM codes: `4.7k`, `4k7`, `100n`, `2M2`, `4R7`.

```console
$ eecalc trace 3 --oz 2                 # PCB trace width for 3 A
Trace width: 0.684 mm (26.9 mil), external layer

$ eecalc divider 5 3.3                  # standard resistors for 5 V -> 3.3 V
R_top = 47 kΩ, R_bottom = 91 kΩ
Vout = 3.297 V (-0.09%)

$ eecalc led 12 3.1 --count 3           # 3 white LEDs on 12 V
Resistor: 150 Ω (exact 135 Ω)
LED current: 18 mA
Resistor power: 48.6 mW -> use a 0.1 W part

$ eecalc rc -f 1k                       # pick R and C for a 1 kHz low-pass
R = 16 kΩ, C = 10 nF
fc = 995 Hz (-0.53%)

$ eecalc nearest 14.2k --series E96
14.3 k (E96, +0.70% from 14.2 k)

$ eecalc color yellow violet red gold   # read a resistor
4.7 kΩ ±5%
Range: 4.46 kΩ to 4.93 kΩ

$ eecalc color 249k --tol 1             # bands for a value
red yellow white orange brown
249 kΩ ±1%

$ eecalc ldo 12 3.3 1 --theta-ja 60 --ambient 40   # will this LDO cook?
Dissipation: 8.7 W  (efficiency 27%)
Junction: 562.0 °C at 40 °C ambient
TOO HOT: 437.0 °C over the 125 °C limit

$ eecalc buck 12 3.3 3                  # so use a buck converter instead
Duty cycle: 27.5%
Inductor: 5.6 uH (exact 5.32 uH)
Ripple current: 854 mA peak to peak
Peak current: 3.43 A -> inductor saturation rating must be higher
Output capacitor: at least 6.47 uF after DC-bias derating

$ eecalc db --dbm 20                    # RF power
20 dBm = 100 mW
```

Other commands: `lc`, `microstrip`, `parallel`. Run `eecalc <command> -h` for options.

## Python

```python
import eecalc as ee

ee.trace_width(2.0, temp_rise_c=10, copper_oz=1, layer="external")  # TraceWidth(width_mm=0.78, ...)
ee.trace_current(width_mm=0.5)                    # amps a 0.5 mm trace can carry
ee.trace_resistance(width_mm=0.25, length_mm=100) # Ω
ee.microstrip_impedance(0.3, 0.2, er=4.4)         # ≈ 53 Ω

ee.nearest(4600, "E12")                           # 4700.0
ee.values("E24", 1e3, 10e3)                       # every E24 value from 1k to 10k
ee.divider_pair(3.3 / 5)                          # best E24 pair for a ratio

ee.led_resistor(5, led_vf=2.0, led_current_a=0.02)
ee.rc_cutoff(10e3, 100e-9)                        # Hz
ee.rc_for_cutoff(1000)                            # standard R + C for 1 kHz
ee.lc_resonance(10e-6, 100e-9)
ee.parallel(4.7e3, 4.7e3)
ee.power(v=12, r=6)                               # {'v': 12, 'i': 2.0, 'r': 6, 'p': 24.0}

ee.decode_bands("brown black black red brown")     # 10 kΩ ±1%, plus min/max
ee.encode_bands(4700).bands                       # ('yellow', 'violet', 'red', 'gold')

ee.linear_regulator(5, 3.3, 0.5, theta_ja=50)    # 0.85 W, Tj = 67.5 °C, ok=True
ee.buck_converter(12, 3.3, 3, f_sw_hz=500e3)     # 5.6 µH, plus ripple, peak current, C_out
ee.max_ambient_temp(1.0, theta_ja=60)             # 65.0 °C
ee.watts_to_dbm(1.0), ee.db_from_voltage_ratio(2) # 30.0, 6.02

ee.parse("4k7"), ee.fmt(4700, "Ω")                # 4700.0, '4.7 kΩ'
```

## What's inside

| Area | Functions | Source |
|---|---|---|
| PCB | `trace_width`, `trace_current`, `trace_resistance`, `microstrip_impedance` | IPC-2221, IPC-2141 |
| Standard values | `nearest`, `values`, `divider_pair`, `SERIES` (E3–E192) | IEC 60063 |
| Circuits | `led_resistor`, `rc_cutoff`, `rl_cutoff`, `rc_for_cutoff`, `lc_resonance`, `reactance_c`, `reactance_l`, `time_constant`, `divider_vout`, `series`, `parallel`, `power` | textbook |
| Regulators | `linear_regulator`, `max_ambient_temp` | TI SLVA079, JEDEC JESD51 θJA |
| Buck converter | `buck_converter` | TI SLVA477B |
| Decibels | `db_from_power_ratio`, `db_from_voltage_ratio`, `power_ratio_from_db`, `voltage_ratio_from_db`, `dbm_to_watts`, `watts_to_dbm`, `dbv_to_volts`, `volts_to_dbv`, `dbu_to_volts`, `volts_to_dbu` | IEC 60027-3 |
| Colour code | `decode_bands` (3–6 bands, incl. TCR), `encode_bands` | IEC 60062:2016 |
| Units | `parse`, `fmt` | SI / IEC 60062 RKM |

**Notes on accuracy.** IPC-2221 is the conservative curve most online calculators use; it is
not IPC-2152. The microstrip formula is good to a few percent for 0.1 < w/h < 2. Copper is
taken as 35 µm (1.378 mil) per oz, the same value those calculators use.

## Use it in the browser

[eecalc.vercel.app](https://eecalc.vercel.app) has the calculators as a web page, plus a JSON API:
`https://eecalc.vercel.app/api/buck?vin=12&vout=3.3&current=3`.

## Use it from an AI assistant

[eecalc-mcp](https://github.com/aysel-elsh/eecalc-mcp) exposes these functions as an MCP
server, so Claude, Cursor and similar tools compute exact answers instead of guessing at the math.

## Contributing

New calculators are welcome (good first issues: stripline impedance, IPC-2152, via
current, op-amp gain, 555 timer, battery life). Each one needs a docstring with the
formula's source and a test against a published reference value.

```bash
pip install -e . pytest && pytest
```

MIT License.
