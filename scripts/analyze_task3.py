import cmath
import math
import re
from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
OUT_ROOT = ROOT / "outputs"
FIG_DIR = ROOT / "graphs"
FIG_DIR.mkdir(parents=True, exist_ok=True)

# Candidate transformer ratings and their 4 ZIP case folders
TRANSFORMER_RUNS = [
    (
        "15 kVA",
        15.0,
        [
            ("Case 1: P", OUT_ROOT / "new_transformer" / "15kVA" / "case1_P"),
            ("Case 2: I", OUT_ROOT / "new_transformer" / "15kVA" / "case2_I"),
            ("Case 3: Z", OUT_ROOT / "new_transformer" / "15kVA" / "case3_Z"),
            ("Case 4: ZIP", OUT_ROOT / "new_transformer" / "15kVA" / "case4_ZIP"),
        ],
    ),
    (
        "10 kVA",
        10.0,
        [
            ("Case 1: P", OUT_ROOT / "new_transformer" / "10kVA" / "case1_P"),
            ("Case 2: I", OUT_ROOT / "new_transformer" / "10kVA" / "case2_I"),
            ("Case 3: Z", OUT_ROOT / "new_transformer" / "10kVA" / "case3_Z"),
            ("Case 4: ZIP", OUT_ROOT / "new_transformer" / "10kVA" / "case4_ZIP"),
        ],
    ),
]

# Project Criteria (Section 4.1)
MAX_LOADING_PCT = 100.0   # <= 100% nameplate apparent power (transformer-input S_in)
V_MIN_PU_LIMIT = 0.95     # 114.0 V on 120 V L-N base
V_MAX_PU_LIMIT = 1.05     # 126.0 V on 120 V L-N base
V_NOM_LN = 120.0
DT_MINUTES = 1            # 1-minute recorder interval convention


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


def load_gld_csv(path):
    """Load a GridLAB-D recorder CSV, handling the '# timestamp' header row."""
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
    return df


def analyze_run(rating_label, rated_kva, zip_label, folder):
    xfmr = load_gld_csv(folder / "distribution_xfmr_data.csv")
    meters = [load_gld_csv(folder / f"meter_data{i}.csv") for i in (1, 2, 3)]

    # Section 4.1: Transformer-input apparent power used consistently for loading
    s_in = xfmr["power_in"].apply(parse_gld_complex)
    s_in_kva = s_in.apply(abs) / 1000.0
    p_in_kw = s_in.apply(lambda z: z.real) / 1000.0
    loading_pct = (s_in_kva / rated_kva) * 100.0

    # All monitored service voltages (120 V L-N legs 1 & 2 across all 3 meters)
    v_all = []
    for m in meters:
        v1 = m["measured_voltage_1"].apply(lambda x: abs(parse_gld_complex(x)))
        v2 = m["measured_voltage_2"].apply(lambda x: abs(parse_gld_complex(x)))
        v_all.extend([v1, v2])

    v_df = pd.concat(v_all, axis=1)
    v_min_pu_series = v_df.min(axis=1) / V_NOM_LN
    v_max_pu_series = v_df.max(axis=1) / V_NOM_LN

    # Violation flags at each 1-minute sample
    overload_mask = loading_pct > MAX_LOADING_PCT
    v_low_mask = v_min_pu_series < V_MIN_PU_LIMIT
    v_high_mask = v_max_pu_series > V_MAX_PU_LIMIT
    any_violation_mask = overload_mask | v_low_mask | v_high_mask

    overload_mins = int(overload_mask.sum()) * DT_MINUTES

    # Identify first limiting condition (earliest timestamp where any criterion is violated)
    first_violation_info = "None"
    first_violation_ts = None
    if any_violation_mask.any():
        first_idx = int(np.argmax(any_violation_mask.to_numpy()))
        first_violation_ts = xfmr["timestamp"].iloc[first_idx]
        ts_str = xfmr["timestamp_str"].iloc[first_idx]
        reasons = []
        if overload_mask.iloc[first_idx]:
            reasons.append(f"Loading {loading_pct.iloc[first_idx]:.2f}% > 100%")
        if v_low_mask.iloc[first_idx]:
            reasons.append(f"V_min {v_min_pu_series.iloc[first_idx]:.4f} p.u. < 0.95")
        if v_high_mask.iloc[first_idx]:
            reasons.append(f"V_max {v_max_pu_series.iloc[first_idx]:.4f} p.u. > 1.05")
        first_violation_info = f"{ts_str} ({'; '.join(reasons)})"

    passed = not any_violation_mask.any()

    return {
        "rating_label": rating_label,
        "rated_kva": rated_kva,
        "zip_label": zip_label,
        "time": xfmr["timestamp"],
        "time_str": xfmr["timestamp_str"],
        "s_in_kva": s_in_kva,
        "p_in_kw": p_in_kw,
        "loading_pct": loading_pct,
        "v_min_pu": v_min_pu_series,
        "v_max_pu": v_max_pu_series,
        "overload_mins": overload_mins,
        "passed": passed,
        "first_violation_ts": first_violation_ts,
        "first_violation_info": first_violation_info,
    }


def main():
    all_runs = []
    table_rows = []

    for rating_label, rated_kva, cases in TRANSFORMER_RUNS:
        for zip_label, folder in cases:
            if not folder.is_dir():
                print(f"[SKIP] Missing folder: {folder}")
                continue

            res = analyze_run(rating_label, rated_kva, zip_label, folder)
            all_runs.append(res)

            table_rows.append(
                {
                    "Rating": rating_label,
                    "ZIP_Case": zip_label,
                    "Peak_S_in_kVA": round(res["s_in_kva"].max(), 4),
                    "Peak_Loading_%": round(res["loading_pct"].max(), 2),
                    "Min_V_pu": round(res["v_min_pu"].min(), 5),
                    "Max_V_pu": round(res["v_max_pu"].max(), 5),
                    "Overload_Duration_min": res["overload_mins"],
                    "Status": "PASS" if res["passed"] else "FAIL",
                    "First_Limiting_Condition": res["first_violation_info"],
                }
            )

    comp_df = pd.DataFrame(table_rows)
    print("\n=== SECTION 4.3: CANDIDATE TRANSFORMER COMPARISON TABLE ===")
    print(
        "Interval convention: Each recorder sample represents a 1-minute interval "
        "(overload duration = count of samples with S_in > S_rated * 1 min)."
    )
    print(comp_df.to_string(index=False))

    # Report earliest limiting condition across all failing runs for each smaller candidate
    for rating_label, _, _ in TRANSFORMER_RUNS:
        failing = [
            r for r in all_runs if r["rating_label"] == rating_label and not r["passed"]
        ]
        if failing:
            earliest = min(failing, key=lambda r: r["first_violation_ts"])
            print(
                f"\n[{rating_label} Earliest Limiting Condition across all ZIP cases]: "
                f"{earliest['zip_label']} at {earliest['first_violation_info']}"
            )

    # --- Plot 1: Selected Candidate (15 kVA) Across All 4 ZIP Cases ---
    runs_15 = [r for r in all_runs if r["rating_label"] == "15 kVA"]
    if runs_15:
        fig, axes = plt.subplots(2, 1, figsize=(10.5, 6.8), sharex=True)
        for r in runs_15:
            axes[0].plot(
                r["time"],
                r["loading_pct"],
                label=f"{r['zip_label']} (Peak: {r['loading_pct'].max():.2f}%)",
                linewidth=1.1,
            )
            axes[1].plot(
                r["time"],
                r["v_min_pu"],
                label=f"{r['zip_label']} (Min: {r['v_min_pu'].min():.4f} p.u.)",
                linewidth=1.1,
            )

        axes[0].axhline(100.0, color="red", linestyle="--", linewidth=1.1, label="100% Nameplate Limit")
        axes[0].set_ylabel("Transformer Loading (%)")
        axes[0].set_title("Selected 15 kVA Transformer Verification Across All 4 ZIP Cases")
        axes[0].legend(loc="upper right")
        axes[0].grid(True, alpha=0.3)

        axes[1].axhline(0.95, color="red", linestyle="--", linewidth=1.1, label="Min Voltage Limit (0.95 p.u.)")
        axes[1].set_ylabel("Min Service Voltage (p.u.)")
        axes[1].set_xlabel("Time (PST)")
        axes[1].legend(loc="lower right")
        axes[1].grid(True, alpha=0.3)
        axes[1].xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))

        plt.tight_layout()
        plt.savefig(FIG_DIR / "task3_15kva_all_zip_verification.png", dpi=300)
        plt.close()

    # --- Plot 2: 15 kVA vs. 10 kVA Candidate Comparison (Case 1: Constant Power) ---
    runs_c1 = [r for r in all_runs if r["zip_label"] == "Case 1: P"]
    if len(runs_c1) >= 2:
        fig, axes = plt.subplots(2, 1, figsize=(10.5, 6.8), sharex=True)
        for r in runs_c1:
            axes[0].plot(
                r["time"],
                r["loading_pct"],
                label=f"{r['rating_label']} (Peak: {r['loading_pct'].max():.2f}%, Overload: {r['overload_mins']} min)",
                linewidth=1.2,
            )
            axes[1].plot(
                r["time"],
                r["v_min_pu"],
                label=f"{r['rating_label']} (Min: {r['v_min_pu'].min():.4f} p.u.)",
                linewidth=1.2,
            )

        axes[0].axhline(100.0, color="red", linestyle="--", linewidth=1.1, label="100% Nameplate Limit")
        axes[0].set_ylabel("Transformer Loading (%)")
        axes[0].set_title("Candidate Transformer Comparison: 15 kVA (Pass) vs. 10 kVA (Fail) — Case 1 (P)")
        axes[0].legend(loc="upper right")
        axes[0].grid(True, alpha=0.3)

        axes[1].axhline(0.95, color="red", linestyle="--", linewidth=1.1, label="Min Voltage Limit (0.95 p.u.)")
        axes[1].set_ylabel("Min Service Voltage (p.u.)")
        axes[1].set_xlabel("Time (PST)")
        axes[1].legend(loc="lower right")
        axes[1].grid(True, alpha=0.3)
        axes[1].xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))

        plt.tight_layout()
        plt.savefig(FIG_DIR / "task3_15kva_vs_10kva_comparison.png", dpi=300)
        plt.close()

    print(f"\nSaved Task 3 verification figures to {FIG_DIR}.")


if __name__ == "__main__":
    main()