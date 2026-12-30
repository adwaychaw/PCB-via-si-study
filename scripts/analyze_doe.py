r"""Rank the DOE factors, check interactions and plot the result.

    python analyze_doe.py path\to\doe_results.csv

Effect = average of the 4 "high" runs minus average of the 4 "low" runs.
"""
import itertools
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

FACTORS = {"antipad": "anti_d", "ground spacing": "gnd_s", "pad": "pad_d"}
LEVELS = {"antipad": (0.8, 1.2), "ground spacing": (0.9, 1.5), "pad": (0.5, 0.6)}
BLUE, AQUA, RED = "#2a78d6", "#1baf7a", "#e34948"
INK, MUTED, GRID = "#0b0b0b", "#52514e", "#e1e0d9"


def coded(row_or_frame):
    """Convert mm to -1 (low) .. +1 (high)."""
    return {n: (row_or_frame[c] - np.mean(LEVELS[n])) / (np.ptp(LEVELS[n]) / 2)
            for n, c in FACTORS.items()}


def effects(corners, y):
    x = coded(corners)
    out = {}
    for size in (1, 2, 3):
        for combo in itertools.combinations(FACTORS, size):
            sign = np.prod([x[n] for n in combo], axis=0)
            out[combo] = 2 * float(np.mean(sign * corners[y]))
    return out


def predict(corners, y, point):
    x = coded(point)
    total = corners[y].mean()
    for combo, e in effects(corners, y).items():
        total += e / 2 * np.prod([x[n] for n in combo])
    return total


def table(corners, y):
    e = effects(corners, y)
    ss = sum(v * v for v in e.values())
    rows = [(" x ".join(k), v, 100 * v * v / ss) for k, v in e.items()]
    t = pd.DataFrame(rows, columns=["term", "effect", "% of variation"])
    return t.sort_values("% of variation", ascending=False).round(2).to_string(index=False)


def style(ax, title):
    ax.set_title(title, loc="left", fontsize=11, color=INK, pad=10)
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color("#c3c2b7")
    ax.tick_params(colors=MUTED, labelsize=9)
    ax.xaxis.label.set_color(MUTED)
    ax.yaxis.label.set_color(MUTED)
    ax.set_axisbelow(True)


def main(path):
    df = pd.read_csv(path)
    # one signed number per run: + means inductive (bump), - means capacitive (dip)
    df["balance"] = (df.tdr_max - 50) + (df.tdr_min - 50)
    corners = df[df.run.str.fullmatch("[LH]{3}")]
    if len(corners) != 8:
        sys.exit(f"Expected 8 corner runs, found {len(corners)}.")
    center = df[df.run == "center"].iloc[0]

    print("S11 at 10 GHz, dB (positive effect = worse):")
    print(table(corners, "s11_10g_db"))
    print("\nTDR balance, ohms (+ inductive, - capacitive):")
    print(table(corners, "balance"))
    print(f"\nCurvature check: center S11 {center.s11_10g_db:.2f} dB, "
          f"corner average {corners.s11_10g_db.mean():.2f} dB")

    confirm = df[df.run.str.startswith("confirm")]
    for _, r in confirm.iterrows():
        print(f"{r.run}: balance predicted {predict(corners, 'balance', r):+.2f}, "
              f"simulated {r.balance:+.2f} ohms; S11 {r.s11_10g_db:.2f} dB, "
              f"worst {r.s11_worst_db:.2f} dB")

    fig, ax = plt.subplots(1, 3, figsize=(14, 4.6), facecolor="white")

    e = sorted(effects(corners, "s11_10g_db").items(), key=lambda kv: abs(kv[1]))
    names = [" × ".join(k) if len(k) < 3 else "all three" for k, _ in e]
    vals = [v for _, v in e]
    ax[0].barh(names, vals, height=0.55, color=BLUE)
    ax[0].axvline(0, color="#c3c2b7", lw=1)
    for i, v in enumerate(vals):
        ax[0].annotate(f"{v:+.1f}", (v, i), xytext=(4 if v >= 0 else -4, 0),
                       textcoords="offset points", va="center",
                       ha="left" if v >= 0 else "right", fontsize=9, color=INK)
    ax[0].margins(x=0.18)
    ax[0].set_xlabel("Effect on S11 at 10 GHz (dB, positive = worse)")
    style(ax[0], "Antipad and ground spacing dominate")

    for g, color in zip(LEVELS["ground spacing"], (BLUE, AQUA)):
        m = corners[corners.gnd_s == g].groupby("anti_d").s11_10g_db.mean()
        ax[1].plot(m.index, m.values, "o-", color=color, lw=2, ms=8)
        ax[1].annotate(f"ground vias\nat {g} mm", (m.index[-1], m.values[-1]), xytext=(9, 0),
                       textcoords="offset points", va="center", fontsize=9, color=INK)
    ax[1].set_xlim(0.76, 1.36)
    ax[1].set_xticks(LEVELS["antipad"])
    ax[1].set_xlabel("Antipad diameter (mm)")
    ax[1].set_ylabel("Mean S11 at 10 GHz (dB)")
    ax[1].grid(axis="y", color=GRID, lw=0.8)
    style(ax[1], "Best antipad depends on spacing")

    ax[2].axvline(0, color="#c3c2b7", lw=1)
    for sel, color in ((df.balance < 0, BLUE), (df.balance >= 0, RED)):
        ax[2].scatter(df.balance[sel], df.s11_10g_db[sel], s=64, color=color,
                      edgecolor="white", lw=1.5, zorder=3)
    for _, r in df.iterrows():
        left = r.run.startswith("confirm")  # keep these labels off the HLH point
        ax[2].annotate(r.run, (r.balance, r.s11_10g_db), xytext=(-7 if left else 7, 4 * (r.run == "confirm_A") - 4 * (r.run == "confirm_B")),
                       va="center", ha="right" if left else "left",
                       textcoords="offset points", fontsize=8, color=MUTED)
    ax[2].margins(x=0.16)
    ax[2].set_xlabel("TDR balance (Ω):  − capacitive   |   inductive +")
    ax[2].set_ylabel("S11 at 10 GHz (dB)")
    ax[2].grid(axis="y", color=GRID, lw=0.8)
    style(ax[2], "Lowest reflection near zero balance")

    fig.tight_layout(w_pad=3)
    out = Path(path).with_name("doe_analysis.png")
    fig.savefig(out, dpi=180)
    print(f"\nSaved {out}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
