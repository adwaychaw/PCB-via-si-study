"""Via transition DOE: drives HFSS through PyAEDT and logs one CSV row per run.

    python via_doe.py check   -> center point only (compare with your manual result)
    python via_doe.py all     -> all 9 runs (8 corners + center), skipping finished ones

Close HFSS before running. Your day2_via project is copied, never edited.
"""
import itertools
import shutil
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import skrf as rf

# ---------- settings to check ----------
PROJECT = Path(r"C:\Users\YOU\Documents\Ansoft\day2_via.aedt")  # <- your path
VERSION = "2025.2"
SETUP, SWEEP = "Setup1", "Sweep"

# ---------- DOE factors, in mm: (low, center, high) ----------
FACTORS = {
    "pad_d": (0.50, 0.55, 0.60),
    "anti_d": (0.80, 1.00, 1.20),
    "gnd_s": (0.90, 1.20, 1.50),
}

MANUAL_S11_10GHZ = -24.47  # your Day 2 result at the center point
F_READ = 10e9              # frequency where S11 and S21 are read
RISE_PS = 35.0             # 10-90% edge for the TDR calculated below

OUT = PROJECT.parent / "doe_results"
WORK = PROJECT.parent / "day3_doe.aedt"
CSV = OUT / "doe_results.csv"


def run_list():
    """Center point first, then the 8 low/high combinations (2^3 full factorial)."""
    names = list(FACTORS)
    runs = [("center", {n: FACTORS[n][1] for n in names})]
    for signs in itertools.product((-1, 1), repeat=len(names)):
        label = "".join("H" if s > 0 else "L" for s in signs)
        runs.append((label, {n: FACTORS[n][1 + s] for n, s in zip(names, signs)}))
    return runs


def tdr(net):
    """Impedance vs time at port 1, from S11 and a Gaussian-smoothed step."""
    f, s11 = net.f, net.s[:, 0, 0]
    df = 0.05e9
    grid = np.arange(0, f[-1] + df / 2, df)
    re = np.interp(grid, f, s11.real)
    im = np.interp(grid, f, s11.imag)
    im[0] = 0.0  # response at DC must be real
    sigma = RISE_PS * 1e-12 / 2.563
    spec = (re + 1j * im) * np.exp(-2 * (np.pi * grid * sigma) ** 2)
    n = 16 * (len(grid) - 1)  # zero-pad for a smooth time axis
    impulse = np.fft.irfft(spec, n) * n / (2 * (len(grid) - 1))
    dt = 1 / (n * df)
    # start the running sum 100 ps early to catch the leading edge
    lead = int(round(100e-12 / dt))
    rho = np.cumsum(np.roll(impulse, lead)) * (2 * (len(grid) - 1)) / n
    t = (np.arange(n) - lead) * dt * 1e12
    keep = t <= 400
    return t[keep], 50 * (1 + rho[keep]) / (1 - rho[keep])


def measure(s2p):
    """Pull the summary numbers out of one Touchstone file."""
    net = rf.Network(str(s2p))
    s11 = 20 * np.log10(np.abs(net.s[:, 0, 0]))
    s21 = 20 * np.log10(np.abs(net.s[:, 1, 0]))
    band = (net.f >= 0.1e9 - 1) & (net.f <= F_READ + 1)
    i = int(np.argmin(np.abs(net.f - F_READ)))
    t, z = tdr(net)
    return {
        "s11_10g_db": s11[i],
        "s11_worst_db": s11[band].max(),
        "s21_10g_db": s21[i],
        "tdr_min": z.min(),
        "tdr_max": z.max(),
        "tdr_settled": z[t > 300].mean(),
    }


def open_hfss():
    from ansys.aedt.core import Hfss

    if not PROJECT.exists():
        sys.exit(f"Can't find {PROJECT}\nFix the PROJECT line near the top.")
    if Path(str(PROJECT) + ".lock").exists():
        sys.exit("day2_via is still open. Save it, close HFSS, then try again.")
    if not WORK.exists():
        shutil.copy2(PROJECT, WORK)
    hfss = Hfss(project=str(WORK), version=VERSION, student_version=True,
                new_desktop=True, non_graphical=False)
    missing = [v for v in FACTORS if v not in hfss.variable_manager.design_variables]
    if missing:
        hfss.release_desktop()
        sys.exit(f"Design '{hfss.design_name}' has no variable(s): {missing}")
    return hfss


def main(mode):
    OUT.mkdir(exist_ok=True)
    rows = pd.read_csv(CSV).to_dict("records") if CSV.exists() else []
    done = {r["run"] for r in rows}
    runs = run_list()[:1] if mode == "check" else run_list()
    todo = [r for r in runs if r[0] not in done]
    if todo:
        hfss = open_hfss()
        try:
            for name, dims in todo:
                print(f"\n=== {name}: {dims} ===")
                for var, mm in dims.items():
                    hfss[var] = f"{mm}mm"
                # start from a fresh mesh so every run is treated the same
                if not hfss.analyze_setup(SETUP, revert_to_initial_mesh=True):
                    print(f"{name} did not solve. Check HFSS messages. Skipping.")
                    continue
                s2p = OUT / f"{name}.s2p"
                s2p.unlink(missing_ok=True)
                hfss.export_touchstone(SETUP, SWEEP, str(s2p),
                                       renormalization=True, impedance=50)
                if not s2p.exists():
                    print(f"{name}: no S-parameter file was written. Skipping.")
                    continue
                try:
                    hfss.export_convergence(SETUP, output_file=str(OUT / f"{name}.conv"))
                except Exception as err:
                    print(f"{name}: convergence not exported ({err})")
                rows.append({"run": name, **dims, **measure(s2p)})
                pd.DataFrame(rows).to_csv(CSV, index=False)  # save after every run
            hfss.save_project()
        finally:
            hfss.release_desktop()
    if not rows:
        sys.exit("No results yet.")
    print("\n" + pd.DataFrame(rows).round(3).to_string(index=False))
    center = next((r for r in rows if r["run"] == "center"), None)
    if center:
        diff = center["s11_10g_db"] - MANUAL_S11_10GHZ
        verdict = "matches" if abs(diff) <= 0.5 else "DOES NOT MATCH"
        print(f"\nCenter point {verdict} your manual result ({diff:+.2f} dB).")


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in ("check", "all"):
        sys.exit(__doc__)
    main(sys.argv[1])
