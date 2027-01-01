"""Rebuild the two figures for the 320-point campaign (Python + Matplotlib)."""

import json
from pathlib import Path
from statistics import median

import matplotlib.pyplot as plt

root = Path(__file__).resolve().parent
ratios = [19.125, 19.5, 19.875, 20]
groups = [("process", "tt")] + [("mismatch", c) for c in ("tt", "ff", "fs", "sf", "ss")]
rows = {}
for mode, corner in groups:
    for n in ratios:
        for seed in range(1, 31 if corner == "tt" else 6):
            tag = f"n{n}_Tp27_V1p20_{mode}_{corner}_seed{seed}".replace(".", "p")
            data = json.loads((root / "results" / f"{tag}.json").read_text())
            log = (root / "logs" / f"{tag}.log").read_text()
            if not log.startswith("# exit=0 ") or data["tag"] != tag or data["target_output_hz"] != n * 25e6:
                raise ValueError(f"Check result and log for {tag}")
            rows[mode, corner, n, seed] = data

ink, muted, teal, blue = "#152E42", "#485F70", "#007F75", "#3855B2"
plt.rcParams.update({"text.color": ink, "xtick.color": muted, "ytick.color": ink,
                     "font.size": 12, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.spines.bottom": False, "axes.spines.left": False,
                     "xtick.major.size": 0, "ytick.major.size": 0, "axes.axisbelow": True})

# Stack nearby measurements vertically so even coincident frequencies remain visible.
fig, ax = plt.subplots(figsize=(11, 4.9))
fig.subplots_adjust(left=.19, right=.87, top=.79, bottom=.16)
fig.text(.025, .90, "Output frequency error by divider ratio", size=19, weight="bold")
fig.text(.025, .825, "Each dot is one 100-period measurement. Dashed lines mark the ±1% limits.", color=muted)
ax.set(xlim=(-1.05, 1.05), ylim=(3.5, -.5), xticks=[-1, -.5, 0, .5, 1],
       xticklabels=["−1%", "−0.5%", "0", "+0.5%", "+1%"], yticks=range(4),
       yticklabels=[f"N = {n}\n{25*n:g} MHz" for n in ratios])
ax.grid(axis="x", color="#DFE6EC")
ax.axvline(0, color="#9AADB9", lw=1)
for limit in (-1, 1):
    ax.axvline(limit, color="#B54D23", ls="--", lw=1.6)
fig.text(.92, .77, "Max |error|", ha="center", size=11, color=muted)
for i, n in enumerate(ratios):
    errors = sorted(100 * (d["measured_output_hz"] / d["target_output_hz"] - 1)
                    for d in rows.values() if d["divide"] == n)
    if len(errors) != 80 or not all(-1 <= e <= 1 for e in errors):
        raise ValueError(f"Check coverage or out-of-range points for N={n}")
    # Use a compact strip for the tightly clustered integer-N measurements.
    offsets = [((j * 31) % 80 - 39.5) / 135 for j in range(80)]
    ax.scatter(errors, [i + dy for dy in offsets], s=21, color=teal, alpha=.65, linewidths=0)
    ax.text(1.22, i, f"{max(map(abs, errors)):.3f}%", ha="center", va="center", weight="bold")
fig.text(.025, .035, "80 runs per ratio   /   100 MHz reference   /   VCO ÷ 4 output", size=11, color=muted)
fig.savefig(root / "frequency.png", dpi=160)
plt.close(fig)

fig, axes = plt.subplots(1, 3, figsize=(11, 4.7))
fig.subplots_adjust(left=.236, right=.97, wspace=.22, top=.72, bottom=.12)
fig.text(.025, .90, "Operating ranges by variation model", size=19, weight="bold")
fig.text(.025, .82, "Lines span the observed minimum to maximum. Dots mark medians across all four ratios.", color=muted)
metrics = [("vctrl_v", 1, "Control voltage (V)", [.45, .50, .55, .60]),
           ("lock_time_s_1pct_sampled", 1e6, "Convergence (µs)", [1.5, 2, 2.5, 3]),
           ("modeled_supply_power_w", 1e6, "Analog power (µW)", [200, 215, 230, 245])]
for ax, (key, scale, label, ticks) in zip(axes, metrics):
    ax.set_title(label, size=13, weight="bold", color=ink, pad=10)
    ax.set(ylim=(5.5, -.5), yticks=range(6), yticklabels=[], xticks=ticks)
    ax.grid(axis="x", color="#DFE6EC")
    ax.axhline(1.5, color="#BBCAD4", lw=1)
    for i, (mode, corner) in enumerate(groups):
        values = [d[key] * scale for (m, c, _, _), d in rows.items() if (m, c) == (mode, corner)]
        color = blue if mode == "process" else teal
        ax.plot([min(values), max(values)], [i, i], color=color, lw=3, solid_capstyle="round")
        ax.scatter(median(values), i, s=100, color=color, edgecolors="white", zorder=3)
        if ax is axes[0]:
            ax.text(-.99, i, f"{corner.upper()} {mode}", transform=ax.get_yaxis_transform(), va="center", color=color)
            ax.text(-.08, i, str(len(values)), transform=ax.get_yaxis_transform(), va="center", ha="right", color=muted)
fig.text(.025, .745, "Condition", weight="bold")
fig.text(.219, .745, "Runs", ha="right", weight="bold")
fig.savefig(root / "operating-ranges.png", dpi=160)
