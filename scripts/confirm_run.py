"""Simulate two designs the DOE never tried, to test its prediction.

    python confirm_run.py

Keep this next to via_doe.py: it reuses your PROJECT path and appends to the same CSV.
"""
import via_doe

CONFIRM = [
    ("confirm_A", {"pad_d": 0.55, "anti_d": 0.90, "gnd_s": 1.20}),
    ("confirm_B", {"pad_d": 0.55, "anti_d": 0.80, "gnd_s": 1.40}),
]

if __name__ == "__main__":
    via_doe.run_list = lambda: CONFIRM
    via_doe.main("all")
