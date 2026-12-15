import csv
import json
import pathlib

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[2]
log_path = ROOT / "experiments/deep-opt/logs/asp16-coord-curvthickconic-wl550.log.json"
target_path = ROOT / "examples/7p-target.json"
out_png = ROOT / "experiments/deep-opt/gap_to_target_fe3d.png"
out_csv = ROOT / "experiments/deep-opt/gap_to_target_fe3d.csv"

# Chinese-capable font on this Windows host.
plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "Arial"]
plt.rcParams["axes.unicode_minus"] = False

log = json.loads(log_path.read_text(encoding="utf8"))
target = json.loads(target_path.read_text(encoding="utf8"))
fields = [0.0, 0.3, 0.5, 0.8]
targets = {float(x["field"]): float(x["minimum"]) for x in target["mtf"]}
colors = {"S": "#D95F02", "T": "#7570B3"}

fig, axes = plt.subplots(2, 2, figsize=(13.2, 8.4), gridspec_kw={"width_ratios": [1.15, 1.0]})
records = []
for row, wl in enumerate(("0.55", "0.588")):
    rows = {float(r["field"]): r for r in log["final_live_mtf"][wl] if r.get("strategy") == "chief_ray"}
    S = np.array([rows[f]["mtf_live_sagittal"] for f in fields])
    T = np.array([rows[f]["mtf_live_tangential"] for f in fields])
    fill = np.array([rows[f].get("pupil_fill", np.nan) for f in fields])
    tv = np.array([targets[f] for f in fields])
    gapS = tv - S
    gapT = tv - T
    for f, t, s, tt, gs, gt, fi in zip(fields, tv, S, T, gapS, gapT, fill):
        records.append({"wavelength_um": wl, "field": f, "target": t, "S": s, "T": tt,
                        "gap_S": gs, "gap_T": gt, "gap_min": t - min(s, tt), "fill": fi})

    ax = axes[row, 0]
    ax.plot(fields, tv, "--", color="#222222", marker="o", lw=1.8, ms=5, label="目标")
    ax.plot(fields, S, "-", color=colors["S"], marker="o", lw=2.2, ms=5, label="S（弧矢）")
    ax.plot(fields, T, "-", color=colors["T"], marker="s", lw=2.2, ms=5, label="T（子午）")
    ax.set_xlim(-0.04, 0.84)
    ax.set_ylim(0.15, 0.90)
    ax.set_xticks(fields)
    ax.set_xticklabels(["0", "0.3", "0.5", "0.8"])
    ax.set_xlabel("归一化视场")
    ax.set_ylabel("MTF @125 lp/mm")
    ax.set_title(("550 nm（主口径）" if wl == "0.55" else "588 nm（参考）") + " · chief_ray", fontsize=12)
    ax.grid(True, alpha=0.22)
    ax.legend(loc="lower left", fontsize=8.5, ncol=3, frameon=True)

    ax2 = axes[row, 1]
    x = np.arange(len(fields))
    width = 0.36
    ax2.bar(x - width / 2, gapS, width, color=colors["S"], alpha=0.82, label="S")
    ax2.bar(x + width / 2, gapT, width, color=colors["T"], alpha=0.82, label="T")
    ax2.axhline(0, color="#333333", lw=0.9)
    ax2.set_xticks(x)
    ax2.set_xticklabels(["0", "0.3", "0.5", "0.8"])
    ax2.set_xlabel("归一化视场")
    ax2.set_ylabel("目标 − 候选 MTF（正=还差；负=通过余量）")
    ax2.set_title("相对目标的 S/T 缺口", fontsize=12)
    ax2.set_ylim(-0.08, 0.63)
    ax2.grid(True, axis="y", alpha=0.22)
    for i, (gs, gt) in enumerate(zip(gapS, gapT)):
        ax2.text(x[i] - width / 2, gs + (0.008 if gs >= 0 else -0.008), f"{gs:+.3f}",
                 ha="center", va=("bottom" if gs >= 0 else "top"), fontsize=8)
        ax2.text(x[i] + width / 2, gt + (0.008 if gt >= 0 else -0.008), f"{gt:+.3f}",
                 ha="center", va=("bottom" if gt >= 0 else "top"), fontsize=8)
    ax2.text(0.02, 0.97, "目标 0.83 / 0.79 / 0.72 / 0.66", transform=ax2.transAxes,
             ha="left", va="top", fontsize=8.5,
             bbox=dict(boxstyle="round,pad=0.3", facecolor="white", edgecolor="#999999", alpha=0.9))

fig.suptitle("7P 当前最佳研究种子 fe3da64ecea444f6 距离目标（125 lp/mm，32×32 live pupil，chief_ray）",
             fontsize=14, fontweight="bold", y=0.985)
fig.text(0.5, 0.012,
         "550 nm：0F 达标，0.5F S/T 双双达标（0.747/0.725 ≥ 0.72）；0.3F（0.727/0.662）与 0.8F（0.254/0.211）仍低于目标 0.79/0.66。\n"
         "588 nm 为参考；其 0F 0.779 仍低于目标 0.83，且接近/高于该口径衍射极限。目标规格未修改。",
         ha="center", va="bottom", fontsize=9.2, color="#333333")
fig.tight_layout(rect=(0, 0.055, 1, 0.955))
fig.savefig(out_png, dpi=180)
plt.close(fig)

with out_csv.open("w", newline="", encoding="utf-8-sig") as f:
    writer = csv.DictWriter(f, fieldnames=list(records[0].keys()))
    writer.writeheader()
    writer.writerows(records)
print(out_png)
print(out_csv)
