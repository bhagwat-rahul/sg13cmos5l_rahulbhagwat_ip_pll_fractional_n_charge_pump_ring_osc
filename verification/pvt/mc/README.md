# Fractional-N PLL Monte Carlo results

**All 320 runs passed the ±1% output-frequency screen** at 27 °C and 1.20 V.
Every run reached and stayed within the sampled frequency band by 3.00 µs.
The largest absolute error was 0.715%, leaving 0.285 percentage points of margin.

![Frequency error for 80 runs at each ratio. N = 19.875 had the widest spread; N = 20 stayed within 0.080%.](frequency.png)

The [runner](../../../scripts/pll/run_pll_cosim.sh) checks 100 output periods starting after 6 µs.
That window can cut through a fractional divider pattern. In the [worst case](results/n19p875_Tp27_V1p20_process_tt_seed3.json)
(TT process, seed 3), it measured **500.425 MHz** against a **496.875 MHz** target.
Over 318 periods covering complete patterns, the same run measured **496.875 MHz**.
Only the 100-period reading determines the pass count.

## Slow and fast corners required different control voltages

Median VCTRL was **0.609 V at SS** versus **0.462 V at FF**. SS had the slowest
frequency convergence (up to 3.00 µs), while FF drew the most analog power
(up to 247.8 µW). Across all runs, convergence ranged from 1.25 to 3.00 µs
and analog power from 198.9 to 247.8 µW.

![Minimum, median and maximum control voltage, sampled convergence time and analog power by model and corner.](operating-ranges.png)

## Coverage and limits

For each ratio, TT used seeds 1–30 separately for global process variation and
local mismatch. SS, FF, SF and FS each used mismatch seeds 1–5. The same seeds
repeat across ratios, so these are 320 operating points, not 320 independent dies.
The [extra SS pilot](results/n19p5_Tp27_V1p20_mismatch_ss_seed11.json) is outside this set.

Each 7 µs run used schematic analog, functional RTL and a 5 ps maximum step.
The SG13CMOS5L models vary MOS devices and the resistor; the CMOM capacitors
stay nominal. Convergence is the first 0.25 µs sample from which all subsequent
frequency checks pass. This screen does not establish phase lock, yield or post-layout performance.

[Per-run JSONs](results/) · [Simulation logs](logs/) · [Sweep instructions](../../../docs/pll_restart.md) · [Temperature and voltage sweep](../README.md)

Run `python3 plot_results.py` in this directory with Matplotlib to regenerate both figures from the saved data.
