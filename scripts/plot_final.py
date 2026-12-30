"""Before-and-after plot: starting via vs design A, with design B and run HLH.

    python plot_final.py ../data
"""
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import skrf as rf

from via_doe import tdr

RUNS = {  # file name: (label, color)
    "HLH": ("run HLH", "#b9b8b0"),
    "confirm_B": ("design B", "#f47230"),
    "center": ("starting via", "#191919"),
    "confirm_A": ("design A (chosen)", "#257de0"),
}


def main(folder):
    fig, (top, bottom) = plt.subplots(2, 1, figsize=(9, 9), facecolor="white")
    for name, (label, color) in RUNS.items():
        net = rf.Network(str(Path(folder) / f"{name}.s2p"))
        s11 = 20 * np.log10(np.abs(net.s[:, 0, 0]))
        top.plot(net.f / 1e9, s11, color=color, lw=2.4, label=label)
        if name in ("center", "confirm_A"):
            t, z = tdr(net)
            bottom.plot(t, z, color=color, lw=2.4, label=label)
        band = net.f >= 0.1e9 - 1
        print(f"{label:18s} worst S11, 0.1-20 GHz: {s11[band].max():.1f} dB")
    top.set(xlim=(0, 20), ylim=(-55, -12), xlabel="Frequency (GHz)", ylabel="S11 (dB)")
    top.set_title("Design A has the lowest worst-case S11 up to 20 GHz", loc="left")
    bottom.axhline(50, color="#666666", ls="--", lw=1)
    bottom.set(xlim=(0, 250), ylim=(48, 52.5), xlabel="Round-trip time (ps)",
               ylabel="Impedance (Ω)")
    bottom.set_title("TDR before and after", loc="left")
    for ax in (top, bottom):
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(axis="y", color="#e1e0d9")
        ax.legend(frameon=False)
    fig.tight_layout()
    out = Path(folder) / "before_after.png"
    fig.savefig(out, dpi=160)
    print(f"Saved {out}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
