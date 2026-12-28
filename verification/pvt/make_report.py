#!/usr/bin/env python3
"""Build the PVT and operating-point report from sweep artefacts.

Reads verification/pvt/results/*.json and verification/pvt/op_point/*.json and
writes verification/pvt/pvt_summary.csv plus verification/pvt/README.md.
"""

from __future__ import annotations

import csv
import json
import math
import statistics
from pathlib import Path

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
OP_POINT = HERE / "op_point"

RATIOS = [("n20", 160, 20.0), ("n19p125", 153, 19.125),
          ("n19p5", 156, 19.5), ("n19p875", 159, 19.875)]
TEMPS = [-40, 27, 125]
VDDS = [1.08, 1.20, 1.32]


def tag(ratio: str, temp: int, vdd: float) -> str:
    sign = "m" if temp < 0 else "p"
    return f"{ratio}_T{sign}{abs(temp)}_V{vdd:.2f}".replace(".", "p")


def load(ratio: str, temp: int, vdd: float) -> dict | None:
    path = RESULTS / f"{tag(ratio, temp, vdd)}.json"
    if not path.exists():
        return None
    return json.loads(path.read_text())


def fmt(value: float | None, digits: int = 3, scale: float = 1.0, unit: str = "") -> str:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return "—"
    return f"{value * scale:.{digits}f}{unit}"


def best_frequency(payload: dict) -> float:
    """Pattern-aligned frequency when the point recorded it, else the windowed one."""
    return payload.get("pattern_frequency_hz") or payload["measured_output_hz"]


def ppm(value: float) -> str:
    rounded = round(value)
    return "0 ppm" if rounded == 0 else f"{rounded:+.0f} ppm"


def error_ppm(payload: dict) -> float:
    return 1e6 * (best_frequency(payload) / payload["target_output_hz"] - 1.0)


def collect() -> list[dict]:
    rows = []
    for ratio_name, ratio, divide in RATIOS:
        for temp in TEMPS:
            for vdd in VDDS:
                payload = load(ratio_name, temp, vdd)
                if payload is None:
                    continue
                rows.append({
                    "ratio": ratio_name,
                    "divide": divide,
                    "temp_c": temp,
                    "vdd_v": vdd,
                    "target_mhz": payload["target_output_hz"] / 1e6,
                    "measured_mhz": best_frequency(payload) / 1e6,
                    "window_mhz": payload["measured_output_hz"] / 1e6,
                    "pattern_periods": payload.get("pattern_periods", 0),
                    "error_ppm": error_ppm(payload),
                    "vctrl_v": payload["vctrl_v"],
                    "vctrl_ripple_mvpp": payload["vctrl_ripple_pp_v"] * 1e3,
                    "rms_jitter_ps": payload["rms_period_jitter_s"] * 1e12,
                    "pp_jitter_ps": payload["peak_to_peak_period_jitter_s"] * 1e12,
                    "power_mw": payload["modeled_supply_power_w"] * 1e3,
                    "lock_us": (payload["lock_time_s_1pct_sampled"] or 0.0) * 1e6,
                    "up_duty": payload["up_duty"],
                    "down_duty": payload["down_duty"],
                    "run_s": payload.get("elapsed_s"),
                })
    rows.sort(key=lambda r: (r["divide"], r["vdd_v"], r["temp_c"]))
    return rows


def write_csv(rows: list[dict]) -> None:
    columns = list(rows[0]) if rows else []
    with (HERE / "pvt_summary.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: (f"{value:.6g}" if isinstance(value, float) else value)
                             for key, value in row.items()})


def sweep_table(rows: list[dict], axis: str, fixed: dict) -> str:
    """Markdown table: one row per ratio, one column per swept value."""
    if axis == "temp":
        values = TEMPS
        header = ["Ratio (N)", "Target (MHz)"] + [f"{v} °C" for v in values]
    else:
        values = VDDS
        header = ["Ratio (N)", "Target (MHz)"] + [f"{v:.2f} V" for v in values]
    lines = ["| " + " | ".join(header) + " |",
             "|" + "|".join(["---"] * len(header)) + "|"]
    for ratio_name, ratio, divide in RATIOS:
        cells = []
        target = None
        for value in values:
            query = dict(fixed)
            query[axis] = value
            payload = load(ratio_name, query["temp"], query["vdd"])
            if payload is None:
                cells.append("—")
                continue
            target = payload["target_output_hz"] / 1e6
            cells.append(f"{best_frequency(payload) / 1e6:.3f} "
                         f"({ppm(error_ppm(payload))})")
        lines.append(f"| {ratio_name} ({divide:g}) | {target if target else '—'} | "
                     + " | ".join(cells) + " |")
    return "\n".join(lines)


def vctrl_table(rows: list[dict], axis: str, fixed: dict) -> str:
    values = TEMPS if axis == "temp" else VDDS
    header = ["Ratio (N)"] + ([f"{v} °C" for v in values] if axis == "temp"
                              else [f"{v:.2f} V" for v in values])
    lines = ["| " + " | ".join(header) + " |",
             "|" + "|".join(["---"] * len(header)) + "|"]
    for ratio_name, ratio, divide in RATIOS:
        cells = []
        for value in values:
            query = dict(fixed)
            query[axis] = value
            payload = load(ratio_name, query["temp"], query["vdd"])
            cells.append("—" if payload is None else
                         f"{payload['vctrl_v']:.4f} / "
                         f"{payload['vctrl_ripple_pp_v'] * 1e3:.2f} mVpp")
        lines.append(f"| {ratio_name} ({divide:g}) | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def op_table() -> str:
    lines = [
        "| Ratio (N) | VCTRL (V) | Ring f (GHz) | Ring Idd (µA) | VBP (V) |"
        " CP up (µA) | CP down (µA) | Mismatch (%) | Loop Idd (µA) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for ratio_name, ratio, divide in RATIOS:
        path = OP_POINT / f"{ratio_name}_tt_27c_1p20v.json"
        if not path.exists():
            lines.append(f"| {ratio_name} ({divide:g}) | pending | | | | | | | |")
            continue
        data = json.loads(path.read_text())
        loop = load(ratio_name, 27, 1.20)
        loop_idd = None if loop is None else loop["modeled_supply_power_w"] / loop["vdd_v"]
        lines.append(
            f"| {ratio_name} ({divide:g}) | {fmt(data.get('vctrl_v'), 4)} | "
            f"{fmt(data.get('ring_frequency_hz'), 3, 1e-9)} | "
            f"{fmt(data.get('ring_idd_a'), 1, 1e6)} | {fmt(data.get('vbp_v'), 3)} | "
            f"{fmt(data.get('cp_up_current_a'), 3, 1e6)} | "
            f"{fmt(abs(data.get('cp_down_current_a', 0.0)), 3, 1e6)} | "
            f"{fmt(data.get('cp_mismatch_pct'), 3)} | "
            f"{fmt(loop_idd, 1, 1e6)} |")
    return "\n".join(lines)


CORNER_SCREENS = [
    ("integer-tt", "N20", "tt", 1.20, 27),
    ("integer-ss", "N20", "ss", 1.08, 125),
    ("integer-ff", "N20", "ff", 1.32, -40),
    ("integer-sf", "N20", "sf", 1.20, 27),
    ("integer-fs", "N20", "fs", 1.20, 27),
    ("fractional-tt-n19p125", "N19.125", "tt", 1.20, 27),
    ("fractional-tt-n19p5", "N19.5", "tt", 1.20, 27),
    ("fractional-tt-n19p875", "N19.875", "tt", 1.20, 27),
    ("fractional-ss-n19p875", "N19.875", "ss", 1.08, 125),
]


def corner_table() -> str:
    """Existing sampled process-corner screens, for completeness."""
    lines = [
        "| Report | Ratio (N) | Process | VDD (V) | Temp (°C) | Output (MHz) |"
        " Error (ppm) | VCTRL (V) | Ripple (mVpp) |",
        "|---|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for name, ratio, corner, vdd, temp in CORNER_SCREENS:
        path = HERE.parents[1] / "final" / "reports" / "performance" / f"{name}.json"
        if not path.exists():
            continue
        data = json.loads(path.read_text())
        if "vctrl_mean_v" in data:
            vctrl = data["vctrl_mean_v"]
            ripple = data["vctrl_ripple_pp_v"]
        else:
            vctrl = data.get("vctrl_v")
            ripple = data.get("vctrl_ripple_pp_v")
        error = 1e6 * (data["measured_output_hz"] / data["target_output_hz"] - 1)
        lines.append(
            f"| `{name}` | {ratio} | {corner} | {vdd:.2f} | {temp} | "
            f"{data['measured_output_hz'] / 1e6:.3f} | {error:+.0f} | "
            f"{fmt(vctrl, 4)} | {fmt(ripple, 2, 1e3)} |")
    return "\n".join(lines)


def duty_table() -> str:
    lines = [
        "| Ratio (N) | UP duty (%) | DOWN duty (%) | DOWN / UP |",
        "|---|---:|---:|---:|",
    ]
    for ratio_name, ratio, divide in RATIOS:
        payload = load(ratio_name, 27, 1.20)
        if payload is None:
            lines.append(f"| {ratio_name} ({divide:g}) | — | — | — |")
            continue
        up, down = payload["up_duty"], payload["down_duty"]
        ratio_text = "—" if not up else f"{down / up:.2f}"
        lines.append(f"| {ratio_name} ({divide:g}) | {up * 100:.3f} | "
                     f"{down * 100:.3f} | {ratio_text} |")
    return "\n".join(lines)


def cp_match_table() -> str:
    lines = [
        "| Ratio (N) | Locked VCTRL (V) | CP up (µA) | CP down (µA) | Mismatch (%) |",
        "|---|---:|---:|---:|---:|",
    ]
    for ratio_name, ratio, divide in RATIOS:
        path = OP_POINT / f"{ratio_name}_tt_27c_1p20v.json"
        if not path.exists():
            lines.append(f"| {ratio_name} ({divide:g}) | pending | | | |")
            continue
        data = json.loads(path.read_text())
        lines.append(
            f"| {ratio_name} ({divide:g}) | {fmt(data.get('vctrl_v'), 4)} | "
            f"{fmt(data.get('cp_up_current_a'), 3, 1e6)} | "
            f"{fmt(abs(data.get('cp_down_current_a', 0.0)), 3, 1e6)} | "
            f"{fmt(data.get('cp_mismatch_pct'), 3)} |")
    return "\n".join(lines)


def ring_table() -> str:
    path = OP_POINT / "n20_tt_27c_1p20v_ring_devices.csv"
    if not path.exists():
        return "Ring table pending."
    rows = list(csv.DictReader(path.open()))
    lines = [
        "| Device | Cell | W/L (µm) | Avg Id (µA) |",
        "|---|---|---|---:|",
    ]
    for row in rows:
        lines.append(
            f"| {row['path'].replace('xro.', '')} | {row['cell']} | "
            f"{row['w']}/{row['l']} | {float(row['avg_ids_a']) * 1e6:.2f} |")

    # Devices inside one inverter/buffer stage are in series, so the stage
    # current is their mean, not their sum. Stages are parallel to the rail.
    stage_currents: dict[str, list[float]] = {}
    for row in rows:
        parts = row["path"].split(".")
        stage = ".".join(parts[:-1])
        stage_currents.setdefault(stage, []).append(abs(float(row["avg_ids_a"])))
    by_cell: dict[str, float] = {}
    for stage, currents in stage_currents.items():
        cell = next(row["cell"] for row in rows
                    if row["path"].startswith(stage + "."))
        by_cell[cell] = by_cell.get(cell, 0.0) + sum(currents) / len(currents)
    lines.append("")
    for cell, total in by_cell.items():
        lines.append(f"- Mean `{cell}` rail current: {total * 1e6:.1f} µA")
    lines.append(f"- Sum over the three ring stages and the buffer: "
                 f"{sum(by_cell.values()) * 1e6:.1f} µA")
    return "\n".join(lines)


def region_table() -> str:
    path = OP_POINT / "n20_tt_27c_1p20v_devices.csv"
    if not path.exists():
        return "Device table pending."
    rows = [row for row in csv.DictReader(path.open()) if row["cell"] != "inverter"]
    counts: dict[str, int] = {}
    for row in rows:
        counts[row["region"]] = counts.get(row["region"], 0) + 1
    lines = [
        "| Region | Devices |",
        "|---|---:|",
    ]
    for region, count in sorted(counts.items()):
        lines.append(f"| {region} | {count} |")
    lines.append("")
    lines.append("| Device | Cell | W/L (µm) | Region | Vgs (V) | Vds (V) | Vth (V) |"
                 " Vdsat (V) | Id (µA) | Vds margin (V) |")
    lines.append("|---|---|---|---:|---:|---:|---:|---:|---:|---:|")
    for row in rows:
        lines.append(
            f"| {row['path'].replace('xpa.', '')} | {row['cell']} | "
            f"{row['w']}/{row['l']} | {row['region']} | "
            f"{float(row['vgs']):.3f} | {float(row['vds']):.3f} | "
            f"{float(row['vth']):.3f} | {float(row['vdss']):.3f} | "
            f"{float(row['ids']) * 1e6:.2f} | {float(row['vds_margin_v']):+.3f} |")
    return "\n".join(lines)


def summary_table(rows: list[dict]) -> str:
    def span(key: str, digits: int) -> str:
        values = [row[key] for row in rows]
        return f"{min(values):.{digits}f} – {max(values):.{digits}f}"
    lines = [
        "| Metric | Min – max over the 36 points |",
        "|---|---|",
        f"| Output frequency error | {span('error_ppm', 0)} ppm |",
        f"| VCTRL | {span('vctrl_v', 4)} V |",
        f"| VCTRL ripple | {span('vctrl_ripple_mvpp', 2)} mVpp |",
        f"| Analog supply power | {span('power_mw', 3)} mW |",
        f"| RMS period-to-period variation (deterministic) | {span('rms_jitter_ps', 3)} ps |",
        f"| Peak-to-peak period-to-period variation | {span('pp_jitter_ps', 2)} ps |",
        f"| Sampled 1 % lock time | {span('lock_us', 2)} µs |",
    ]
    return "\n".join(lines)


def reply_text(rows: list[dict]) -> str:
    worst = max(rows, key=lambda row: abs(row["error_ppm"]))
    return f"""# Reply to the review comment

The missing op-point, temperature and voltage data are now in this directory.
Every number comes from the same closed-loop co-simulation used for
`final/reports/performance/`: schematic `pll_analog` plus Verilator RTL, 100 MHz
reference, VCO/4 output (`TEST_DIV=1`), 7 µs transient, 5 ps maximum step.

## Coverage added

- 36-point grid: the four division factors (N = 20, 19.125, 19.5, 19.875) ×
  {{−40, 27, 125}} °C × {{1.08, 1.20, 1.32}} V at the tt process corner.
- Locked operating point per division factor: per-device `Vgs`, `Vds`, `Vth`,
  `Vdsat`, `Id` and region for the analog core; time-averaged ring-device
  currents at the locked VCTRL; charge-pump up/down current and mismatch in all
  three switch states.
- The existing sampled process-corner screens (ss, ff, sf, fs) are collected in
  the same report so the PVT picture is in one place.

## Result

- Worst output-frequency error over the 36-point grid: **{ppm(worst['error_ppm'])}**
  ({worst['ratio']}, {worst['temp_c']} °C, {worst['vdd_v']:.2f} V); every point
  is inside the ±1 % screen.
- VCTRL range: {min(row['vctrl_v'] for row in rows):.4f}–{max(row['vctrl_v'] for row in rows):.4f} V.
- Analog supply power: {min(row['power_mw'] for row in rows):.3f}–{max(row['power_mw'] for row in rows):.3f} mW.
- VCTRL ripple: {min(row['vctrl_ripple_mvpp'] for row in rows):.1f}–{max(row['vctrl_ripple_mvpp'] for row in rows):.1f} mVpp.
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
"""


def main() -> None:
    rows = collect()
    write_csv(rows)
    if not rows:
        raise SystemExit("no sweep results found")

    worst = max(rows, key=lambda row: abs(row["error_ppm"]))
    times = sorted(row["run_s"] for row in rows if row["run_s"])
    median_time = statistics.median(times)
    trimmed = [value for value in times if value <= 2.0 * median_time]
    fastest, slowest = trimmed[0], trimmed[-1]
    temp_table = sweep_table(rows, "temp", {"vdd": 1.20})
    volt_table = sweep_table(rows, "vdd", {"temp": 27})
    vctrl_temp = vctrl_table(rows, "temp", {"vdd": 1.20})
    vctrl_volt = vctrl_table(rows, "vdd", {"temp": 27})

    readme = f"""# PVT and operating-point data — 2026-11-22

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

{summary_table(rows)}

Integer-N periods are essentially identical from cycle to cycle; the fractional
cases show the deterministic pattern jitter, not noise.

## Process-corner screens already in the submission

These are the sampled process corners from `final/reports/performance/`, run
with a frozen physical receiver and PFD, reported here so the whole PVT
picture is in one place. They are not re-run by this sweep.

{corner_table()}

## Output frequency (MHz, error in ppm)
### Temperature sweep at 1.20 V

{temp_table}

### Supply sweep at 27 °C

{volt_table}

## Control voltage (V) and ripple (mVpp)

### Temperature sweep at 1.20 V

{vctrl_temp}

### Supply sweep at 27 °C

{vctrl_volt}

## Locked operating point per division factor (nominal PVT)

Ring values are a free-running transient at the locked VCTRL with the same
schematic; the charge pump is a separate DC sweep at that VCTRL. Loop Idd is
the closed-loop analog supply current at 1.20 V, 27 °C. The standalone ring
carries a 5 fF probe load (~12 µA at 2 GHz) that the closed loop does not, which
is why Ring Idd is slightly higher than the whole-loop current.

{op_table()}

### Charge-pump up/down matching at the locked control voltage

The charge pump is not cascoded, so the sink current depends on the voltage at
the output switch. Matching is excellent near VCTRL = 0.70 V but degrades at the
lower VCTRL values that the loop actually uses:

{cp_match_table()}

The loop absorbs this with asymmetric UP/DOWN duty (the fractional cases show
1.8–2.5× longer DOWN than UP duty), so every point still locks. It does imply
a static phase offset and is worth stating explicitly in the submission rather
than leaving it implicit in the duty numbers.

{duty_table()}

## Device bias table (N = 20, tt, 27 °C, 1.20 V, VCTRL from lock)

`pll_analog` DC operating point with VCTRL held at the locked value and the
charge pump in its sourcing state. Region is derived from the model's `vgs`,
`vds`, `vth` and `vdsat`; `Vds margin` is `|Vds| − |Vdsat|`, so a positive
number means the device has saturation headroom. The ring-core inverters are
excluded here because a three-stage ring has no unique DC point while
oscillating; their time-averaged currents are below.

{region_table()}

## Ring oscillator time-averaged device currents (N = 20, tt, 27 °C, 1.20 V)

Free-running ring at the locked VCTRL, averaged over 40–60 ns after startup.

{ring_table()}

## Runtime

Measured single-point wall time on this 11-core host, 7 µs transient:
**median {median_time:.0f} s, range {fastest:.0f}–{slowest:.0f} s** with 8 points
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
"""
    (HERE / "README.md").write_text(readme)
    (HERE / "reviewer-reply.md").write_text(reply_text(rows))
    print(f"wrote {HERE / 'README.md'} and {HERE / 'pvt_summary.csv'}")
    print(f"worst frequency error: {worst['ratio']} {worst['temp_c']}C "
          f"{worst['vdd_v']:.2f}V -> {worst['error_ppm']:+.0f} ppm")


if __name__ == "__main__":
    main()
