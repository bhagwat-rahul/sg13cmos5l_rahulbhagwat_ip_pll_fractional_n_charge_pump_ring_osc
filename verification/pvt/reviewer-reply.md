# Reply to the review comment

The missing op-point, temperature and voltage data are now in this directory.
Every number comes from the same closed-loop co-simulation used for
`final/reports/performance/`: schematic `pll_analog` plus Verilator RTL, 100 MHz
reference, VCO/4 output (`TEST_DIV=1`), 7 µs transient, 5 ps maximum step.

## Coverage added

- 36-point grid: the four division factors (N = 20, 19.125, 19.5, 19.875) ×
  {−40, 27, 125} °C × {1.08, 1.20, 1.32} V at the tt process corner.
- Locked operating point per division factor: per-device `Vgs`, `Vds`, `Vth`,
  `Vdsat`, `Id` and region for the analog core; time-averaged ring-device
  currents at the locked VCTRL; charge-pump up/down current and mismatch in all
  three switch states.
- The existing sampled process-corner screens (ss, ff, sf, fs) are collected in
  the same report so the PVT picture is in one place.

## Result

- Worst output-frequency error over the 36-point grid: **+150 ppm**
  (n20, 27 °C, 1.32 V); every point
  is inside the ±1 % screen.
- VCTRL range: 0.4461–0.5913 V.
- Analog supply power: 0.182–0.308 mW.
- VCTRL ripple: 1.5–18.0 mVpp.
- Every point locks within the 7 µs transient.
- Charge-pump up/down matching is 0.015 % at VCTRL = 0.70 V but 10.7–11.2 %
  at the locked VCTRL of 0.526–0.531 V. The loop absorbs this with asymmetric
  UP/DOWN duty, so it appears as static phase offset, not frequency error. It
  is reported explicitly as a design limitation rather than left implicit in
  the duty numbers.

## Runtime

About 4.5 min per 7 µs point single-threaded on this 11-core host, and roughly
25–35 min wall for the 36-point grid at 8-way parallelism. The cost is dominated
by the 5 ps maximum timestep; the RTL is recompiled per point by
`ngspice vlnggen`.

## Method and limits

See `README.md`. In short: analog is transistor-level, digital is functional
RTL; pads, extracted RC, digital timing, supply noise, mismatch and transient
noise are not included. Period variation is deterministic, not measured phase
noise. The op-point table is a DC bias check.
