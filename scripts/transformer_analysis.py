import cmath
import math
import re
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
OUT_ROOT = ROOT / "outputs"


def parse_gld_complex(val):
    """Parse GridLAB-D complex strings: a+bj, m+ad (deg), m+ar (rad), or real."""
    s = str(val).strip()
    if s.endswith(("d", "D")):
        m = re.match(
            r"^([+-]?\d*\.?\d+(?:[eE][+-]?\d+)?)([+-]\d*\.?\d+(?:[eE][+-]?\d+)?)[dD]$",
            s,
        )
        if not m:
            raise ValueError(f"Cannot parse polar deg complex: {s}")
        return cmath.rect(float(m.group(1)), math.radians(float(m.group(2))))
    if s.endswith(("r", "R")):
        m = re.match(
            r"^([+-]?\d*\.?\d+(?:[eE][+-]?\d+)?)([+-]\d*\.?\d+(?:[eE][+-]?\d+)?)[rR]$",
            s,
        )
        if not m:
            raise ValueError(f"Cannot parse polar rad complex: {s}")
        return cmath.rect(float(m.group(1)), float(m.group(2)))
    if s.endswith(("j", "J", "i", "I")):
        return complex(s[:-1] + "j")
    return complex(float(s), 0.0)


def load_meter_csv(path):
    """Load a GridLAB-D triplex_meter recorder CSV and extract P (kW) and Q (kVAr)."""
    header_line = None
    skip_rows = 0
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            skip_rows += 1
            if line.startswith("# timestamp"):
                header_line = line.lstrip("#").strip()
                break
    if header_line is None:
        raise ValueError(f"Could not find '# timestamp' header in {path}")

    cols = [c.strip() for c in header_line.split(",")]
    df = pd.read_csv(path, skiprows=skip_rows, names=cols)
    df["timestamp_str"] = df["timestamp"].str.strip()
    df["timestamp"] = pd.to_datetime(
        df["timestamp_str"].str.replace(r"\s+[A-Z]{2,4}$", "", regex=True)
    )

    s_complex = df["measured_power"].apply(parse_gld_complex)
    df["P_kW"] = s_complex.apply(lambda z: z.real) / 1000.0
    df["Q_kVAr"] = s_complex.apply(lambda z: z.imag) / 1000.0
    df["S_kVA"] = s_complex.apply(abs) / 1000.0
    return df[["timestamp", "timestamp_str", "P_kW", "Q_kVAr", "S_kVA"]]


def compute_coincident_demand(case_folder):
    """Align all three house meters by timestamp and compute coincident complex demand."""
    m1 = load_meter_csv(case_folder / "meter_data1.csv").rename(
        columns={"P_kW": "P1_kW", "Q_kVAr": "Q1_kVAr", "S_kVA": "S1_kVA"}
    )
    m2 = load_meter_csv(case_folder / "meter_data2.csv").rename(
        columns={"P_kW": "P2_kW", "Q_kVAr": "Q2_kVAr", "S_kVA": "S2_kVA"}
    )
    m3 = load_meter_csv(case_folder / "meter_data3.csv").rename(
        columns={"P_kW": "P3_kW", "Q_kVAr": "Q3_kVAr", "S_kVA": "S3_kVA"}
    )

    # Inner-join on exact timestamp so every row represents the same instant
    df = (
        m1.merge(m2.drop(columns=["timestamp_str"]), on="timestamp", how="inner")
        .merge(m3.drop(columns=["timestamp_str"]), on="timestamp", how="inner")
    )

    # 1. Sum real powers at each timestamp
    df["P_coinc_kW"] = df["P1_kW"] + df["P2_kW"] + df["P3_kW"]

    # 2. Sum reactive powers at that same timestamp
    df["Q_coinc_kVAr"] = df["Q1_kVAr"] + df["Q2_kVAr"] + df["Q3_kVAr"]

    # 3. Calculate magnitude of the resulting complex power: |S| = sqrt(P^2 + Q^2)
    df["S_coinc_kVA"] = np.sqrt(df["P_coinc_kW"] ** 2 + df["Q_coinc_kVAr"] ** 2)

    return df


def main():
    # Point to whichever case folder you are analyzing (e.g., case1_P or a Task 3 candidate folder)
    case_folder = OUT_ROOT / "case1_P"
    df = compute_coincident_demand(case_folder)

    # Locate the exact timestamp of peak coincident apparent power
    idx_peak = df["S_coinc_kVA"].idxmax()
    peak_row = df.loc[idx_peak]

    # Compare against non-coincident individual peaks (for reference only)
    non_coinc_s = df["S1_kVA"].max() + df["S2_kVA"].max() + df["S3_kVA"].max()

    print("=== Coincident Demand Summary ===")
    print(f"Peak Coincident Timestamp:     {peak_row['timestamp_str']}")
    print(f"Coincident Real Power (P):     {peak_row['P_coinc_kW']:.4f} kW")
    print(f"Coincident Reactive Power (Q): {peak_row['Q_coinc_kVAr']:.4f} kVAr")
    print(f"Coincident Apparent Power |S|: {peak_row['S_coinc_kVA']:.4f} kVA")
    print(f"  -> House 1 at peak time:     {peak_row['P1_kW']:.4f} kW + j{peak_row['Q1_kVAr']:.4f} kVAr ({peak_row['S1_kVA']:.4f} kVA)")
    print(f"  -> House 2 at peak time:     {peak_row['P2_kW']:.4f} kW + j{peak_row['Q2_kVAr']:.4f} kVAr ({peak_row['S2_kVA']:.4f} kVA)")
    print(f"  -> House 3 at peak time:     {peak_row['P3_kW']:.4f} kW + j{peak_row['Q3_kVAr']:.4f} kVAr ({peak_row['S3_kVA']:.4f} kVA)")
    print(f"Non-Coincident Peak Sum:       {non_coinc_s:.4f} kVA (DO NOT use for sizing)")

    # out_csv = OUT_ROOT / "coincident_demand_timeseries.csv"
    # df.to_csv(out_csv, index=False)
    # print(f"\nSaved full coincident time series to {out_csv}")


if __name__ == "__main__":
    main()