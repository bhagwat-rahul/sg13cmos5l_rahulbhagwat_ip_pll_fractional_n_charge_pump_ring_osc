#!/usr/bin/env python3
"""Run the locked operating-point extraction for all four division factors.

Reads the nominal closed-loop result (tt, 27 C, 1.20 V) for each division
factor and calls op_point.py with that locked VCTRL.
"""

from __future__ import annotations

import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
RATIOS = ["n20", "n19p125", "n19p5", "n19p875"]


def run(ratio: str) -> dict:
    result = RESULTS / f"{ratio}_Tp27_V1p20.json"
    if not result.exists():
        return {"ratio": ratio, "status": "missing closed-loop result"}
    label = f"{ratio}_tt_27c_1p20v"
    command = [
        sys.executable, str(HERE / "op_point.py"),
        "--from-json", str(result),
        "--corner", "tt", "--temp", "27", "--vdd", "1.20",
        "--label", label,
    ]
    proc = subprocess.run(command, capture_output=True, text=True)
    if proc.returncode != 0:
        return {"ratio": ratio, "status": "failed",
                "error": (proc.stderr or proc.stdout).strip().splitlines()[-1]}
    return {"ratio": ratio, "status": "ok", "label": label}


def main() -> None:
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(run, RATIOS))
    for result in results:
        print(json.dumps(result))
    if any(result["status"] != "ok" for result in results):
        sys.exit(1)


if __name__ == "__main__":
    main()
