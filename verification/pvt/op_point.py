#!/usr/bin/env python3
"""Locked-state operating point of the PLL analog core.

Produces two tables for one operating point:

1. device-level DC bias from a static ``.op`` of ``pll_analog`` with VCTRL held
   at the closed-loop locked value and the ring output node biased mid-rail
   (a ring cannot have a unique DC point while oscillating, so this table is a
   bias/region check, not the oscillation average);
2. block-level large-signal point: the ring run free at the same VCTRL to give
   frequency, average VBP, average supply current and swing, plus the charge
   pump in off/up/down states.

Run inside IIC-OSIC-TOOLS after ``iic-pdk ihp-sg13cmos5l``.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT_ROOT = HERE.parents[1]
PLL_DIR = PROJECT_ROOT / "macros" / "pll_analog" / "schematic" / "xschem"
PDK_ROOT = Path(os.environ.get("PDK_ROOT", "/foss/pdks"))
PDK = os.environ.get("PDK", "ihp-sg13cmos5l")
PDKPATH = Path(os.environ.get("PDKPATH", PDK_ROOT / PDK))
SPICE_USERINIT_DIR = Path(os.environ.get("SPICE_USERINIT_DIR", PDKPATH / "libs.tech/ngspice"))


def netlist(schematic: str, output_name: str, work: Path) -> str:
    env = os.environ.copy()
    env.setdefault("PDK_ROOT", "/foss/pdks")
    env.setdefault("PDK", "ihp-sg13cmos5l")
    env.setdefault("PDKPATH", f"{env['PDK_ROOT']}/{env['PDK']}")
    env.setdefault("SPICE_USERINIT_DIR", f"{env['PDKPATH']}/libs.tech/ngspice")
    result = subprocess.run(
        ["xschem", "-n", "-q", "-x", "-o", str(work), "-N", output_name, schematic],
        cwd=str(PLL_DIR),
        env={k: v for k, v in env.items() if k != "DISPLAY"},
        capture_output=True,
        text=True,
    )
    if result.returncode not in (0, 10):
        raise SystemExit(result.stderr or result.stdout)
    path = work / output_name
    if not path.exists():
        raise SystemExit(f"xschem did not write {path}")
    return path.read_text()


def subcircuit_body(text: str, name: str) -> list[str]:
    match = re.search(rf"^\.subckt\s+{re.escape(name)}\b[^\n]*\n(.*?)^\.ends\b",
                      text, re.M | re.S | re.I)
    if not match:
        raise SystemExit(f"subcircuit {name} not found")
    return match.group(1).splitlines()


def collect_devices(text: str, top: str = "pll_analog",
                    prefix: str = "xpa") -> list[dict]:
    """Walk the netlist hierarchy and return every sg13_lv MOS with its path."""
    subckts: dict[str, list[str]] = {}
    for match in re.finditer(r"^\.subckt\s+(\w+)[^\n]*\n(.*?)^\.ends\b",
                             text, re.M | re.S | re.I):
        subckts[match.group(1)] = match.group(2).splitlines()

    devices: list[dict] = []

    def walk(cell: str, prefix: str) -> None:
        for line in subckts[cell]:
            fields = line.split()
            if not fields or fields[0][0].upper() != "X":
                continue
            instance = fields[0]
            tokens = fields[1:]
            model = ""
            model_index = 0
            for index, token in enumerate(tokens):
                if "=" in token:
                    break
                model = token
                model_index = index
            nodes = tokens[:model_index]
            path = f"{prefix}.{instance.lower()}" if prefix else instance.lower()
            if model in subckts:
                walk(model, path)
            elif model.startswith("sg13_lv_"):
                params = dict(re.findall(r"(\w+)=([^\s]+)", line))
                devices.append({
                    "path": path,
                    "instance": instance,
                    "cell": cell,
                    "model": model,
                    "nodes": nodes,
                    "w": params.get("w", ""),
                    "l": params.get("l", ""),
                    "ng": params.get("ng", "1"),
                    "m": params.get("m", "1"),
                    "show_name": f"n.{path}.n{model}",
                })

    walk(top, prefix)
    return devices


def parse_show(block: str) -> dict[str, float]:
    values: dict[str, float] = {}
    for name, value in re.findall(
            r"^\s+(ids|vds|vgs|vth|vdss|gm|gds)\s+([-\d.eE+]+)\s*$", block, re.M):
        values[name] = float(value)
    return values


def region_of(values: dict[str, float]) -> str:
    vgs, vds = values.get("vgs"), values.get("vds")
    vth, vdss, ids = values.get("vth"), values.get("vdss"), values.get("ids")
    if None in (vgs, vds, vth, vdss, ids):
        return "unknown"
    if vgs <= vth * 0.9:
        return "subthreshold" if abs(ids) > 1e-9 else "cutoff"
    if abs(vds) < abs(vdss):
        return "linear"
    return "saturation"


def run_ngspice(deck: Path, log: Path) -> str:
    env = os.environ.copy()
    env["SPICE_USERINIT_DIR"] = str(SPICE_USERINIT_DIR)
    result = subprocess.run(["ngspice", "-b", str(deck)],
                            capture_output=True, text=True, env=env)
    text = result.stdout + result.stderr
    log.write_text(text)
    if result.returncode != 0:
        raise SystemExit(f"ngspice failed for {deck.name}; see {log}")
    return text


def strip_end(text: str) -> str:
    text = re.sub(r"^\*\*\.subckt", ".subckt", text, flags=re.M)
    text = re.sub(r"^\*\*\.ends", ".ends", text, flags=re.M)
    return re.sub(r"^\.end\s*$", "", text, flags=re.M)


def device_table(work: Path, vctrl: float, corner: str, temp: int, vdd: float,
                 devices: list[dict]) -> list[dict]:
    base = strip_end(netlist("pll_analog.sch", "pll_analog.spice", work))
    marker_decks = []
    for index, device in enumerate(devices):
        marker_decks.append(f"echo ===DEVICE {index}===")
        marker_decks.append(f"show {device['show_name']}")
    deck = work / "op_devices.spice"
    deck.write_text(
        base
        + f"""
.lib {PDKPATH}/libs.tech/ngspice/models/cornerMOSlv.lib mos_{corner}
XPA VDD UP VCO DOWN IREF 0 pll_analog
VDD_SRC VDD 0 {vdd}
VUP UP 0 {vdd}
VDN DOWN 0 0
IREF_SRC IREF 0 -2u
VCTRL_CLAMP xpa.vctrl 0 {vctrl}
VCLAMP xpa.x_vco.vco_core 0 {vdd / 2:.6f}
CLOAD VCO 0 5f
.options temp={temp}
.control
set width=250
op
"""
        + "\n".join(marker_decks)
        + "\n.endc\n.end\n"
    )
    text = run_ngspice(deck, work / "op_devices.log")
    blocks = re.split(r"===DEVICE (\d+)===", text)
    rows = []
    for offset in range(1, len(blocks) - 1, 2):
        index = int(blocks[offset])
        device = devices[index]
        values = parse_show(blocks[offset + 1])
        values.update({
            "path": device["path"],
            "cell": device["cell"],
            "model": device["model"],
            "w": device["w"],
            "l": device["l"],
            "ng": device["ng"],
            "m": device["m"],
            "region": region_of(values),
            "vds_margin_v": (abs(values.get("vds", 0)) - abs(values.get("vdss", 0))),
        })
        rows.append(values)
    return rows


def ring_point(work: Path, vctrl: float, corner: str, temp: int,
               vdd: float) -> tuple[dict, list[dict]]:
    text_netlist = strip_end(netlist("ring_oscillator.sch", "ring_oscillator.spice", work))
    devices = collect_devices(text_netlist, top="ring_oscillator", prefix="xro")
    base = text_netlist
    save = ["v(FREQ)", "v(xro.vco_core)", "v(xro.vbp)", "i(VDD_SRC)"]
    measurements = []
    for index, device in enumerate(devices):
        save.append(f"@{device['show_name']}[ids]")
        measurements.append(
            f"meas tran dev_{index} avg @{device['show_name']}[ids] from=40n to=60n")
    deck = work / "ring_point.spice"
    deck.write_text(
        base
        + f"""
.lib {PDKPATH}/libs.tech/ngspice/models/cornerMOSlv.lib mos_{corner}
XRO VDD FREQ VCTRL 0 ring_oscillator
VDD_SRC VDD 0 {vdd}
VCTRL_SRC VCTRL 0 {vctrl}
CLOAD FREQ 0 5f
.ic v(xro.vco_core)=0 v(xro.net1)={vdd} v(xro.net2)=0
.options temp={temp}
.control
save {' '.join(save)}
tran 2p 60n uic
meas tran t1 when v(FREQ)={vdd / 2:.6f} rise=1 TD=30n
meas tran t2 when v(FREQ)={vdd / 2:.6f} rise=2 TD=30n
meas tran idd avg i(VDD_SRC) from=40n to=60n
meas tran vbp avg v(xro.vbp) from=40n to=60n
meas tran vmin min v(FREQ) from=40n to=60n
meas tran vmax max v(FREQ) from=40n to=60n
{chr(10).join(measurements)}
.endc
.end
"""
    )
    text = run_ngspice(deck, work / "ring_point.log")

    def value(name: str) -> float | None:
        match = re.search(rf"^{name}\s+=\s+([-\d.eE+]+)", text, re.M)
        return float(match.group(1)) if match else None

    t1, t2 = value("t1"), value("t2")
    current = value("idd")
    summary = {
        "ring_frequency_hz": None if not t1 or not t2 or t2 == t1 else 1.0 / (t2 - t1),
        "ring_idd_a": None if current is None else -current,
        "ring_power_w": None if current is None else -current * vdd,
        "vbp_v": value("vbp"),
        "ring_vmin_v": value("vmin"),
        "ring_vmax_v": value("vmax"),
    }
    rows = []
    for index, device in enumerate(devices):
        rows.append({
            "path": device["path"],
            "cell": device["cell"],
            "model": device["model"],
            "w": device["w"],
            "l": device["l"],
            "ng": device["ng"],
            "m": device["m"],
            "avg_ids_a": value(f"dev_{index}"),
        })
    return summary, rows


def charge_pump_points(work: Path, vctrl: float, corner: str, temp: int, vdd: float) -> dict:
    base = strip_end(netlist("charge_pump.sch", "charge_pump.spice", work))
    deck = work / "cp_point.spice"
    deck.write_text(
        base
        + f"""
.lib {PDKPATH}/libs.tech/ngspice/models/cornerMOSlv.lib mos_{corner}
XCP VDD UP DOWN IREF VCTRL 0 charge_pump
VDD_SRC VDD 0 {vdd}
IREF_SRC IREF 0 -2u
VUP UP 0 0
VDN DOWN 0 0
VCTRL_CLAMP VCTRL 0 {vctrl}
.options temp={temp}
.control
op
print i(VCTRL_CLAMP)
print i(VDD_SRC)
alter VUP={vdd}
op
print i(VCTRL_CLAMP)
print i(VDD_SRC)
alter VUP=0
alter VDN={vdd}
op
print i(VCTRL_CLAMP)
print i(VDD_SRC)
.endc
.end
"""
    )
    text = run_ngspice(deck, work / "cp_point.log")
    currents = [float(x) for x in re.findall(r"i\(vctrl_clamp\)\s*=\s*([-\d.eE+]+)", text)]
    supplies = [float(x) for x in re.findall(
        r"(?:i\(vdd_src\)|vdd_src#branch)\s*=\s*([-\d.eE+]+)", text)]
    if len(currents) != 3 or len(supplies) != 3:
        raise SystemExit("unexpected charge-pump operating-point output")
    off, up, down = currents
    idd_off, idd_up, idd_down = (-value for value in supplies)
    balanced = (abs(up) + abs(down)) / 2.0
    mismatch = 0.0 if balanced == 0 else 100.0 * abs(abs(up) - abs(down)) / balanced
    return {
        "cp_off_current_a": off,
        "cp_up_current_a": up,
        "cp_down_current_a": down,
        "cp_mismatch_pct": mismatch,
        "cp_idd_off_a": idd_off,
        "cp_idd_up_a": idd_up,
        "cp_idd_down_a": idd_down,
    }


def node_voltages(work: Path, vctrl: float, corner: str, temp: int, vdd: float) -> dict:
    base = strip_end(netlist("pll_analog.sch", "pll_analog.spice", work))
    deck = work / "op_nodes.spice"
    deck.write_text(
        base
        + f"""
.lib {PDKPATH}/libs.tech/ngspice/models/cornerMOSlv.lib mos_{corner}
XPA VDD UP VCO DOWN IREF 0 pll_analog
VDD_SRC VDD 0 {vdd}
VUP UP 0 {vdd}
VDN DOWN 0 0
IREF_SRC IREF 0 -2u
VCTRL_CLAMP xpa.vctrl 0 {vctrl}
VCLAMP xpa.x_vco.vco_core 0 {vdd / 2:.6f}
CLOAD VCO 0 5f
.options temp={temp}
.control
op
print v(xpa.x_charge_pump.pbias)
print v(xpa.x_charge_pump.p_up)
print v(xpa.x_charge_pump.n_down)
print v(xpa.x_loop_filter.filter_zero)
print v(xpa.vctrl)
print v(xpa.x_vco.vbp)
print v(xpa.x_vco.vco_core)
print v(xpa.x_vco.net1)
print v(xpa.x_vco.net2)
print i(VDD_SRC)
.endc
.end
"""
    )
    text = run_ngspice(deck, work / "op_nodes.log")

    quantities: dict[str, float] = {}
    for line in text.splitlines():
        match = re.match(r"^\s*([\w.$#()]+)\s*=\s*([-\d.eE+]+)\s*$", line)
        if match:
            quantities[match.group(1).lower()] = float(match.group(2))

    def lookup(*names: str) -> float | None:
        for name in names:
            if name in quantities:
                return quantities[name]
        return None

    nodes = {
        "vbp_v": lookup("v(xpa.x_vco.vbp)"),
        "pbias_v": lookup("v(xpa.x_charge_pump.pbias)"),
        "p_up_v": lookup("v(xpa.x_charge_pump.p_up)"),
        "n_down_v": lookup("v(xpa.x_charge_pump.n_down)"),
        "filter_zero_v": lookup("v(xpa.x_loop_filter.filter_zero)"),
        "vco_core_v": lookup("v(xpa.x_vco.vco_core)"),
        "vco_net1_v": lookup("v(xpa.x_vco.net1)"),
        "vco_net2_v": lookup("v(xpa.x_vco.net2)"),
    }
    supply = lookup("i(vdd_src)", "vdd_src#branch")
    iref = lookup("i(iref_src)", "iref_src#branch")
    return {
        "vctrl_v": vctrl,
        **nodes,
        "analog_idd_a": None if supply is None else -supply,
        "analog_power_w": None if supply is None else -supply * vdd,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vctrl", type=float, help="locked VCTRL in volts")
    parser.add_argument("--from-json", type=Path,
                        help="closed-loop result JSON to read VCTRL from")
    parser.add_argument("--corner", choices=("tt", "ss", "ff", "sf", "fs"), default="tt")
    parser.add_argument("--temp", type=int, default=27)
    parser.add_argument("--vdd", type=float, default=1.20)
    parser.add_argument("--outdir", type=Path, default=HERE / "op_point")
    parser.add_argument("--label", default="op")
    args = parser.parse_args()

    if args.vctrl is not None:
        vctrl = args.vctrl
    elif args.from_json is not None:
        vctrl = float(json.loads(args.from_json.read_text())["vctrl_v"])
    else:
        parser.error("provide --vctrl or --from-json")

    args.outdir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="pll-op-") as temp:
        work = Path(temp)
        text = strip_end(netlist("pll_analog.sch", "pll_analog.spice", work))
        devices = collect_devices(text)
        print(f"{len(devices)} MOS devices found", file=sys.stderr)
        rows = device_table(work, vctrl, args.corner, args.temp, args.vdd, devices)
        ring, ring_devices = ring_point(work, vctrl, args.corner, args.temp, args.vdd)
        charge_pump = charge_pump_points(work, vctrl, args.corner, args.temp, args.vdd)
        nodes = node_voltages(work, vctrl, args.corner, args.temp, args.vdd)

    summary = {
        "label": args.label,
        "corner": args.corner,
        "temp_c": args.temp,
        "vdd_v": args.vdd,
        "vctrl_v": vctrl,
        **ring,
        **charge_pump,
        **nodes,
    }
    (args.outdir / f"{args.label}.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n")

    columns = ["path", "cell", "model", "w", "l", "ng", "m", "region",
               "vgs", "vds", "vth", "vdss", "vds_margin_v", "ids", "gm", "gds"]
    lines = [",".join(columns)]
    for row in rows:
        values = []
        for column in columns:
            value = row.get(column, "")
            if isinstance(value, float):
                values.append(f"{value:.6g}")
            else:
                values.append(str(value))
        lines.append(",".join(values))
    (args.outdir / f"{args.label}_devices.csv").write_text("\n".join(lines) + "\n")

    ring_columns = ["path", "cell", "model", "w", "l", "ng", "m", "avg_ids_a"]
    ring_lines = [",".join(ring_columns)]
    for row in ring_devices:
        ring_lines.append(",".join(
            f"{row[column]:.6g}" if isinstance(row.get(column), float)
            else str(row.get(column, "")) for column in ring_columns))
    (args.outdir / f"{args.label}_ring_devices.csv").write_text(
        "\n".join(ring_lines) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
