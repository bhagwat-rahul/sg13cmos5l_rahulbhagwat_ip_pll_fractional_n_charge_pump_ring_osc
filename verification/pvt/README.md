# PVT and operating-point data — 2026-11-22

Closed-loop transistor-level + RTL co-simulation of the fractional-N PLL,
run to close the gap flagged in review: **no op-point data, no temperature
sweep and no voltage sweep at the four division factors**.

All numbers here were produced in IIC-OSIC-TOOLS 2026.10 on
`ihp-sg13cmos5l` with `iic-pdk ihp-sg13cmos5l`, using the same runner that
produced `final/reports/performance/`:

- `scripts/pll/run_pll_cosim.sh`
- 100 MHz reference, `TEST_DIV=1` (VCO/4 output), 7 µs transient, 5 ps max step
- schematic `pll_analog` (charge pump, loop filter, ring oscillator, buffer)
- Verilator RTL for the PFD, fractional divider and output divider
- process corner `tt` for the temperature and voltage axes (process corners
  remain the sampled screens in `final/reports/performance/`)
- measurement window 6–7 µs; lock time is the first 0.25 µs window after
  which every later window is within ±1 % of the target
- fractional points report the frequency over an exact whole number of output
  patterns (306, 78 and 318 output periods for 19.125, 19.5 and 19.875), which
  removes the partial-pattern bias of the fixed 100-period window; integer N
  has a one-period pattern, so its windowed estimate is already exact
- target output = `FREF × (DIV_RATIO/8) / 4`

Division factors covered: N = 20 (integer), 19.125, 19.5 and 19.875
(`DIV_RATIO` = 160, 153, 156, 159).

## Coverage

| Axis | Values | Points |
|---|---|---|
| Division factor | 20, 19.125, 19.5, 19.875 | 4 |
| Temperature | −40, 27, 125 °C | 3 |
| Supply | 1.08, 1.20, 1.32 V | 3 |
| Process | tt | 1 |
| **Total** | 4 × 3 × 3 | **36** |

## Summary over the 36-point grid

| Metric | Min – max over the 36 points |
|---|---|
| Output frequency error | -100 – 150 ppm |
| VCTRL | 0.4461 – 0.5913 V |
| VCTRL ripple | 1.46 – 18.00 mVpp |
| Analog supply power | 0.182 – 0.308 mW |
| RMS period-to-period variation (deterministic) | 0.000 – 76.771 ps |
| Peak-to-peak period-to-period variation | 0.00 – 270.00 ps |
| Sampled 1 % lock time | 1.50 – 2.75 µs |

Integer-N periods are essentially identical from cycle to cycle; the fractional
cases show the deterministic pattern jitter, not noise.

## Process-corner screens already in the submission

These are the sampled process corners from `final/reports/performance/`, run
with a frozen physical receiver and PFD, reported here so the whole PVT
picture is in one place. They are not re-run by this sweep.

| Report | Ratio (N) | Process | VDD (V) | Temp (°C) | Output (MHz) | Error (ppm) | VCTRL (V) | Ripple (mVpp) |
|---|---|---|---:|---:|---:|---:|---:|---:|
| `integer-tt` | N20 | tt | 1.20 | 27 | 499.998 | -4 | 0.5314 | 3.48 |
| `integer-ss` | N20 | ss | 1.08 | 125 | 500.003 | +5 | 0.5648 | 2.88 |
| `integer-ff` | N20 | ff | 1.32 | -40 | 500.000 | +0 | 0.4989 | 3.47 |
| `integer-sf` | N20 | sf | 1.20 | 27 | 499.998 | -4 | 0.5700 | 3.53 |
| `integer-fs` | N20 | fs | 1.20 | 27 | 500.001 | +1 | 0.4993 | 3.44 |
| `fractional-tt-n19p125` | N19.125 | tt | 1.20 | 27 | 478.163 | +79 | 0.5258 | 6.82 |
| `fractional-tt-n19p5` | N19.5 | tt | 1.20 | 27 | 487.503 | +6 | 0.5282 | 5.06 |
| `fractional-tt-n19p875` | N19.875 | tt | 1.20 | 27 | 497.001 | +253 | 0.5306 | 10.86 |
| `fractional-ss-n19p875` | N19.875 | ss | 1.08 | 125 | 496.989 | +228 | 0.5636 | 8.98 |

## Output frequency (MHz, error in ppm)
### Temperature sweep at 1.20 V

| Ratio (N) | Target (MHz) | -40 °C | 27 °C | 125 °C |
|---|---|---|---|---|
| n20 (20) | 500.0 | 499.950 (-100 ppm) | 500.025 (+50 ppm) | 500.000 (0 ppm) |
| n19p125 (19.125) | 478.125 | 478.103 (-47 ppm) | 478.132 (+16 ppm) | 478.125 (0 ppm) |
| n19p5 (19.5) | 487.5 | 487.530 (+63 ppm) | 487.500 (0 ppm) | 487.500 (0 ppm) |
| n19p875 (19.875) | 496.875 | 496.875 (0 ppm) | 496.875 (0 ppm) | 496.875 (0 ppm) |

### Supply sweep at 27 °C

| Ratio (N) | Target (MHz) | 1.08 V | 1.20 V | 1.32 V |
|---|---|---|---|---|
| n20 (20) | 500.0 | 500.000 (0 ppm) | 500.025 (+50 ppm) | 500.075 (+150 ppm) |
| n19p125 (19.125) | 478.125 | 478.125 (0 ppm) | 478.132 (+16 ppm) | 478.125 (0 ppm) |
| n19p5 (19.5) | 487.5 | 487.500 (0 ppm) | 487.500 (0 ppm) | 487.500 (0 ppm) |
| n19p875 (19.875) | 496.875 | 496.875 (0 ppm) | 496.875 (0 ppm) | 496.875 (0 ppm) |

## Control voltage (V) and ripple (mVpp)

### Temperature sweep at 1.20 V

| Ratio (N) | -40 °C | 27 °C | 125 °C |
|---|---|---|---|
| n20 (20) | 0.5751 / 5.26 mVpp | 0.5313 / 1.92 mVpp | 0.4600 / 1.54 mVpp |
| n19p125 (19.125) | 0.5698 / 17.81 mVpp | 0.5258 / 13.89 mVpp | 0.4538 / 12.51 mVpp |
| n19p5 (19.5) | 0.5722 / 8.75 mVpp | 0.5281 / 8.43 mVpp | 0.4564 / 9.08 mVpp |
| n19p875 (19.875) | 0.5743 / 18.00 mVpp | 0.5304 / 16.05 mVpp | 0.4590 / 15.06 mVpp |

### Supply sweep at 27 °C

| Ratio (N) | 1.08 V | 1.20 V | 1.32 V |
|---|---|---|---|
| n20 (20) | 0.5473 / 3.81 mVpp | 0.5313 / 1.92 mVpp | 0.5201 / 5.81 mVpp |
| n19p125 (19.125) | 0.5411 / 11.24 mVpp | 0.5258 / 13.89 mVpp | 0.5150 / 15.55 mVpp |
| n19p5 (19.5) | 0.5438 / 7.60 mVpp | 0.5281 / 8.43 mVpp | 0.5172 / 11.44 mVpp |
| n19p875 (19.875) | 0.5463 / 15.08 mVpp | 0.5304 / 16.05 mVpp | 0.5194 / 16.59 mVpp |

## Locked operating point per division factor (nominal PVT)

Ring values are a free-running transient at the locked VCTRL with the same
schematic; the charge pump is a separate DC sweep at that VCTRL. Loop Idd is
the closed-loop analog supply current at 1.20 V, 27 °C. The standalone ring
carries a 5 fF probe load (~12 µA at 2 GHz) that the closed loop does not, which
is why Ring Idd is slightly higher than the whole-loop current.

| Ratio (N) | VCTRL (V) | Ring f (GHz) | Ring Idd (µA) | VBP (V) | CP up (µA) | CP down (µA) | Mismatch (%) | Loop Idd (µA) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| n20 (20) | 0.5313 | 2.000 | 201.6 | 0.620 | 2.860 | 2.569 | 10.727 | 192.0 |
| n19p125 (19.125) | 0.5258 | 1.912 | 192.0 | 0.627 | 2.860 | 2.557 | 11.191 | 183.4 |
| n19p5 (19.5) | 0.5281 | 1.950 | 196.2 | 0.624 | 2.860 | 2.562 | 10.993 | 187.1 |
| n19p875 (19.875) | 0.5304 | 1.985 | 199.5 | 0.621 | 2.860 | 2.567 | 10.808 | 190.7 |

### Charge-pump up/down matching at the locked control voltage

The charge pump is not cascoded, so the sink current depends on the voltage at
the output switch. Matching is excellent near VCTRL = 0.70 V but degrades at the
lower VCTRL values that the loop actually uses:

| Ratio (N) | Locked VCTRL (V) | CP up (µA) | CP down (µA) | Mismatch (%) |
|---|---:|---:|---:|---:|
| n20 (20) | 0.5313 | 2.860 | 2.569 | 10.727 |
| n19p125 (19.125) | 0.5258 | 2.860 | 2.557 | 11.191 |
| n19p5 (19.5) | 0.5281 | 2.860 | 2.562 | 10.993 |
| n19p875 (19.875) | 0.5304 | 2.860 | 2.567 | 10.808 |

The loop absorbs this with asymmetric UP/DOWN duty (the fractional cases show
1.8–2.5× longer DOWN than UP duty), so every point still locks. It does imply
a static phase offset and is worth stating explicitly in the submission rather
than leaving it implicit in the duty numbers.

| Ratio (N) | UP duty (%) | DOWN duty (%) | DOWN / UP |
|---|---:|---:|---:|
| n20 (20) | 0.000 | 0.012 | — |
| n19p125 (19.125) | 1.420 | 2.528 | 1.78 |
| n19p5 (19.5) | 1.010 | 2.525 | 2.50 |
| n19p875 (19.875) | 1.031 | 1.895 | 1.84 |

## Device bias table (N = 20, tt, 27 °C, 1.20 V, VCTRL from lock)

`pll_analog` DC operating point with VCTRL held at the locked value and the
charge pump in its sourcing state. Region is derived from the model's `vgs`,
`vds`, `vth` and `vdsat`; `Vds margin` is `|Vds| − |Vdsat|`, so a positive
number means the device has saturation headroom. The ring-core inverters are
excluded here because a three-stage ring has no unique DC point while
oscillating; their time-averaged currents are below.

| Region | Devices |
|---|---:|
| cutoff | 2 |
| linear | 4 |
| saturation | 9 |

| Device | Cell | W/L (µm) | Region | Vgs (V) | Vds (V) | Vth (V) | Vdsat (V) | Id (µA) | Vds margin (V) |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| x_charge_pump.xm_up_inv_p | charge_pump | 0.30u/0.13u | cutoff | 0.000 | 1.200 | 0.413 | 0.132 | 0.00 | +1.068 |
| x_charge_pump.xm_up_inv_n | charge_pump | 0.15u/0.13u | linear | 1.200 | 0.000 | 0.442 | 0.420 | 0.00 | -0.420 |
| x_charge_pump.xm_iref | charge_pump | 4.0u/0.50u | saturation | 0.279 | 0.279 | 0.290 | 0.116 | 2.00 | +0.163 |
| x_charge_pump.xm_pbias | charge_pump | 8.0u/0.50u | saturation | 0.395 | 0.395 | 0.363 | 0.124 | 3.15 | +0.271 |
| x_charge_pump.xm_pbias_sink | charge_pump | 4.0u/0.50u | saturation | 0.279 | 0.805 | 0.290 | 0.116 | 3.15 | +0.689 |
| x_charge_pump.xm_up_source | charge_pump | 7.0u/0.50u | saturation | 0.395 | 0.590 | 0.363 | 0.124 | 2.86 | +0.466 |
| x_charge_pump.xm_up_switch | charge_pump | 1.0u/0.13u | linear | 0.610 | 0.079 | 0.519 | 0.168 | 2.86 | -0.090 |
| x_charge_pump.xm_down_switch | charge_pump | 1.5u/0.13u | cutoff | -0.000 | 0.531 | 0.453 | 0.125 | 0.00 | +0.407 |
| x_charge_pump.xm_down_sink | charge_pump | 4.0u/0.50u | linear | 0.279 | 0.000 | 0.290 | 0.116 | 0.00 | -0.116 |
| x_vco.x_bias.xm1 | vco_bias | 0.15u/0.13u | saturation | 0.580 | 0.580 | 0.440 | 0.179 | 2.14 | +0.401 |
| x_vco.x_bias.xm2 | vco_bias | 0.15u/0.13u | saturation | 0.531 | 0.620 | 0.442 | 0.154 | 2.14 | +0.466 |
| x_vco.x_buffer.xm1 | vco_buffer | 2.40u/0.13u | saturation | 0.600 | 0.743 | 0.409 | 0.216 | 34.04 | +0.526 |
| x_vco.x_buffer.xm2 | vco_buffer | 1.80u/0.13u | saturation | 0.600 | 0.457 | 0.452 | 0.186 | 34.04 | +0.271 |
| x_vco.x_buffer.xm3 | vco_buffer | 1.80u/0.13u | linear | 0.743 | 0.007 | 0.443 | 0.285 | 2.71 | -0.279 |
| x_vco.x_buffer.xm4 | vco_buffer | 0.90u/0.13u | saturation | 0.457 | 1.193 | 0.455 | 0.133 | 2.71 | +1.060 |

## Ring oscillator time-averaged device currents (N = 20, tt, 27 °C, 1.20 V)

Free-running ring at the locked VCTRL, averaged over 40–60 ns after startup.

| Device | Cell | W/L (µm) | Avg Id (µA) |
|---|---|---|---:|
| x1.xm1 | inverter | 18.0u/0.13u | 52.34 |
| x1.xm2 | inverter | 3.6u/0.13u | 49.47 |
| x1.xm3 | inverter | 3.6u/0.13u | 49.47 |
| x1.xm4 | inverter | 18.0u/0.13u | 53.82 |
| x2.xm1 | inverter | 18.0u/0.13u | 51.11 |
| x2.xm2 | inverter | 3.6u/0.13u | 46.01 |
| x2.xm3 | inverter | 3.6u/0.13u | 46.70 |
| x2.xm4 | inverter | 18.0u/0.13u | 55.62 |
| x3.xm1 | inverter | 18.0u/0.13u | 67.03 |
| x3.xm2 | inverter | 3.6u/0.13u | 63.08 |
| x3.xm3 | inverter | 3.6u/0.13u | 62.89 |
| x3.xm4 | inverter | 18.0u/0.13u | 67.50 |
| x_bias.xm1 | vco_bias | 0.15u/0.13u | 2.15 |
| x_bias.xm2 | vco_bias | 0.15u/0.13u | 2.14 |
| x_buffer.xm1 | vco_buffer | 2.40u/0.13u | 27.38 |
| x_buffer.xm2 | vco_buffer | 1.80u/0.13u | 27.02 |
| x_buffer.xm3 | vco_buffer | 1.80u/0.13u | 20.66 |
| x_buffer.xm4 | vco_buffer | 0.90u/0.13u | 20.06 |

- Mean `inverter` rail current: 166.3 µA
- Mean `vco_bias` rail current: 2.1 µA
- Mean `vco_buffer` rail current: 23.8 µA
- Sum over the three ring stages and the buffer: 192.2 µA

## Runtime

Measured single-point wall time on this 11-core host, 7 µs transient:
**median 330 s, range 259–346 s** with 8 points
in flight (points where the host suspended are excluded). One point run alone
takes about 4.5 min; the 36-point grid takes roughly **25–35 min wall** at
8-way parallelism. The dominant cost is the 5 ps maximum timestep over 7 µs;
the digital RTL is compiled once per point by `ngspice vlnggen`.

## Verification method and limits

What is transistor-level: the charge pump, loop filter, three-stage ring
oscillator, VCO bias, output buffer and the analog supply.

What is not: the PFD, fractional divider, output divider and receiver logic
are functional Verilator RTL. Pads, package, extracted RC, digital timing,
supply noise and device mismatch are not included. Period jitter here is the
deterministic cycle-to-cycle variation of a noiseless transient, not measured
phase noise. The op-point table is a DC bias check, not a small-signal or
noise analysis.

Files: `results/*.json` (one per point), `logs/*.log`, `pvt_summary.csv`,
`op_point/`, and the drivers `run_pvt_sweep.py` / `op_point.py`.
