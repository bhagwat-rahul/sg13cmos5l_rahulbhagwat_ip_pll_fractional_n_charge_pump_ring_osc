#!/usr/bin/env python3
"""Closed-loop temperature and supply sweep at the four division factors.

Runs scripts/pll/run_pll_cosim.sh once per (ratio, temperature, VDD) point and
collects its JSON summary. Intended to run inside IIC-OSIC-TOOLS after

    iic-pdk ihp-sg13cmos5l

Each point is a 7-us schematic-analog + RTL co-simulation. Without --mc,
run the original 36-point TT grid. With --mc, draw --samples seeds at
each selected condition and keep the outputs separate under mc/.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from itertools import product
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT_ROOT = HERE.parents[1]
RUNNER = PROJECT_ROOT / "scripts" / "pll" / "run_pll_cosim.sh"

# DIV_RATIO encodes 8 * N; TEST_DIV=1 selects the VCO/4 output.
RATIOS = {
    160: "n20",
    153: "n19p125",
    156: "n19p5",
    159: "n19p875",
}

# Output-clock periods per fractional pattern, doubled for averaging.
# The output divider is /4, so a fractional pattern spans 32 reference cycles
# for eighths and 8 for halves. Measuring an exact whole number of output
# periods removes the fractional-pattern bias of a fixed 100-period window.
PATTERN_PERIODS = {
    "n19p125": 306,
    "n19p5": 78,
    "n19p875": 318,
}

TEMPS_C = (-40, 27, 125)
VDDS_V = (1.08, 1.20, 1.32)
SIM_TIME_S = 7e-6
FREF_HZ = 100e6


def tag_for(ratio_name: str, temp: int, vdd: float) -> str:
    sign = "m" if temp < 0 else "p"
    return f"{ratio_name}_T{sign}{abs(temp)}_V{vdd:.2f}".replace(".", "p")


def run_one(case: tuple[int, int, float, str, int], mode: str, force: bool) -> dict:
    ratio, temp, vdd, corner, seed = case
    ratio_name = RATIOS[ratio]
    tag = tag_for(ratio_name, temp, vdd)
    root = HERE
    if mode != "nominal":
        root = HERE / "mc"
        tag += f"_{mode}_{corner}_seed{seed}"
    log_path = root / "logs" / f"{tag}.log"
    json_path = root / "results" / f"{tag}.json"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.parent.mkdir(parents=True, exist_ok=True)

    if force:
        json_path.unlink(missing_ok=True)
    if json_path.exists():
        return {"tag": tag, "status": "cached", "path": str(json_path)}

    env = os.environ.copy()
    env.update(
        DIV_RATIO=str(ratio),
        TEST_DIV="1",
        FREF_HZ=f"{FREF_HZ:g}",
        SIM_TIME_S=f"{SIM_TIME_S:g}",
        VDD=f"{vdd:.2f}",
        CORNER=corner,
        MC_MODE=mode,
        MC_SEED=str(seed),
        TEMP_C=str(temp),
        COSIM_PATTERN_PERIODS=str(PATTERN_PERIODS.get(ratio_name, 0)),
    )
    started = time.time()
    try:
        proc = subprocess.run(
            [str(RUNNER)],
            cwd=str(PROJECT_ROOT),
            env=env,
            capture_output=True,
            text=True,
            timeout=3600,
        )
    except subprocess.TimeoutExpired:
        elapsed = time.time() - started
        log_path.write_text("timeout after 3600 s\n")
        return {"tag": tag, "status": "timeout", "elapsed_s": elapsed}
    elapsed = time.time() - started
    stdout, stderr = proc.stdout, proc.stderr
    log_path.write_text(
        f"# exit={proc.returncode} elapsed_s={elapsed:.1f}\n"
        f"# env: DIV_RATIO={ratio} TEMP_C={temp} VDD={vdd} CORNER={corner}"
        f" MC_MODE={mode} MC_SEED={seed}"
        f" COSIM_PATTERN_PERIODS={env['COSIM_PATTERN_PERIODS']}\n"
        "\n=== stdout ===\n" + stdout + "\n=== stderr ===\n" + stderr
    )
    if proc.returncode != 0:
        return {
            "tag": tag,
            "status": "failed",
            "elapsed_s": elapsed,
            "error": (stderr.strip().splitlines() or ["see log"])[-1],
        }
    try:
        payload = json.loads(stdout)
    except json.JSONDecodeError:
        return {"tag": tag, "status": "unparsable", "elapsed_s": elapsed}
    payload["tag"] = tag
    payload["div_ratio"] = ratio
    payload["ratio_name"] = ratio_name
    payload["elapsed_s"] = elapsed
    tmp = json_path.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    tmp.replace(json_path)
    return {"tag": tag, "status": "ok", "json": payload, "elapsed_s": elapsed}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=8)
    parser.add_argument("--ratios", nargs="+", type=int, choices=tuple(RATIOS),
                        default=list(RATIOS))
    parser.add_argument("--temps", nargs="+", type=int)
    parser.add_argument("--vdds", nargs="+", type=float)
    parser.add_argument("--mc", choices=("mismatch", "process"),
                        help="seeded sweep (default 27 C, 1.20 V, tt)")
    parser.add_argument("--corners", nargs="+", choices=("tt", "ss", "ff", "sf", "fs"), default=["tt"])
    parser.add_argument("--samples", type=int, help="draws per MC condition")
    parser.add_argument("--first-seed", type=int, default=1)
    parser.add_argument("--force", action="store_true", help="rerun cached points")
    args = parser.parse_args()

    if args.mc != "mismatch" and args.corners != ["tt"]:
        parser.error("non-tt corners require --mc mismatch")
    if args.mc:
        if not args.samples or args.samples < 1 or not 1 <= args.first_seed <= 2147483648 - args.samples:
            parser.error("supply --samples > 0 and keep seeds within 1..2147483647")
        seeds = range(args.first_seed, args.first_seed + args.samples)
    else:
        if args.samples is not None or args.first_seed != 1:
            parser.error("seed options require --mc")
        seeds = [0]
    temps = args.temps or ((27,) if args.mc else TEMPS_C)
    vdds = args.vdds or ((1.20,) if args.mc else VDDS_V)
    if any(v != round(v, 2) for v in vdds):
        parser.error("VDD must be specified to at most two decimal places")
    cases = list(dict.fromkeys(product(args.ratios, temps, vdds, args.corners, seeds)))
    print(f"running {len(cases)} points with {args.jobs} parallel jobs", flush=True)
    started = time.time()
    done = 0
    failures = []
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        futures = [pool.submit(run_one, case, args.mc or "nominal", args.force) for case in cases]
        for future in as_completed(futures):
            result = future.result()
            done += 1
            elapsed = time.time() - started
            rate = done / elapsed * 60 if elapsed else 0.0
            if result["status"] in ("ok", "cached"):
                detail = ""
                if result["status"] == "ok":
                    payload = result["json"]
                    detail = (
                        f"f={payload['measured_output_hz'] / 1e6:.3f}MHz "
                        f"pattern={(payload.get('pattern_frequency_hz') or 0) / 1e6:.4f}MHz "
                        f"vctrl={payload['vctrl_v']:.4f}V "
                        f"P={payload['modeled_supply_power_w'] * 1e3:.3f}mW "
                        f"({result['elapsed_s']:.0f}s)"
                    )
                print(f"[{done}/{len(cases)}] {result['tag']}: {result['status']} {detail}",
                      flush=True)
            else:
                failures.append(result)
                print(f"[{done}/{len(cases)}] {result['tag']}: {result['status']} "
                      f"{result.get('error', '')}", flush=True)
            print(f"    progress {rate:.2f} points/min, eta "
                  f"{(len(cases) - done) / rate:.1f} min" if rate else "", flush=True)

    print(f"\nfinished in {(time.time() - started) / 60:.1f} min", flush=True)
    if failures:
        print(f"{len(failures)} failures:", flush=True)
        for failure in failures:
            print(f"  {failure['tag']}: {failure['status']} {failure.get('error', '')}",
                  flush=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
