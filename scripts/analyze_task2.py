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
OUT_ROOT.mkdir(parents=True, exist_ok=True)
FIG_DIR.mkdir(parents=True, exist_ok=True)

CASES = [
    ("Case 1: Constant Power", OUT_ROOT / "case1_P"),
    ("Case 2: Constant Current", OUT_ROOT / "case2_I"),
    ("Case 3: Constant Impedance", OUT_ROOT / "case3_Z"),
    ("Case 4: Mixed ZIP", OUT_ROOT / "case4_ZIP"),
]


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


def analyze_case(folder):
    xfmr = load_gld_csv(folder / "distribution_xfmr_data.csv")
    meters = [load_gld_csv(folder / f"meter_data{i}.csv") for i in (1, 2, 3)]
    whs = [load_gld_csv(folder / f"water_heater{i}.csv") for i in (1, 2, 3)]

    s_in = xfmr["power_in"].apply(parse_gld_complex)
    p_in_kw = s_in.apply(lambda z: z.real) / 1000.0
    q_in_kvar = s_in.apply(lambda z: z.imag) / 1000.0
    s_in_kva = s_in.apply(abs) / 1000.0

    p_m, q_m, s_m, v_all = [], [], [], []
    for m in meters:
        s_comp = m["measured_power"].apply(parse_gld_complex)
        p_m.append(m["measured_real_power"].astype(float) / 1000.0)
        q_m.append(s_comp.apply(lambda z: z.imag) / 1000.0)
        s_m.append(s_comp.apply(abs) / 1000.0)
        v1 = m["measured_voltage_1"].apply(lambda x: abs(parse_gld_complex(x)))
        v2 = m["measured_voltage_2"].apply(lambda x: abs(parse_gld_complex(x)))
        v_all.extend([v1, v2])

    p_sum_kw = p_m[0] + p_m[1] + p_m[2]
    q_sum_kvar = q_m[0] + q_m[1] + q_m[2]
    s_coinc_kva = np.sqrt(p_sum_kw**2 + q_sum_kvar**2)
    p_loss_w = (p_in_kw - p_sum_kw) * 1000.0

    v_df = pd.concat(v_all, axis=1)

    return {
        "time": xfmr["timestamp"],
        "time_str": xfmr["timestamp_str"],
        "p_in_kw": p_in_kw,
        "q_in_kvar": q_in_kvar,
        "s_in_kva": s_in_kva,
        "p_m": p_m,
        "q_m": q_m,
        "s_m": s_m,
        "p_sum_kw": p_sum_kw,
        "q_sum_kvar": q_sum_kvar,
        "s_coinc_kva": s_coinc_kva,
        "p_loss_w": p_loss_w,
        "v_min_series": v_df.min(axis=1),
        "v_max_series": v_df.max(axis=1),
        "whs": whs,
    }


def save_case1_plots_and_tables(c1):
    """Generate baseline (Case 1) summary tables and validation plots."""
    # --- Table: Individual vs. Coincident Peaks ---
    peak_rows = []
    for i in range(3):
        idx_p = c1["p_m"][i].idxmax()
        idx_s = c1["s_m"][i].idxmax()
        peak_rows.append(
            {
                "Service": f"House {i+1}",
                "Peak_P_kW": round(c1["p_m"][i].iloc[idx_p], 4),
                "Peak_P_Time": c1["time_str"].iloc[idx_p],
                "Peak_S_kVA": round(c1["s_m"][i].iloc[idx_s], 4),
                "Peak_S_Time": c1["time_str"].iloc[idx_s],
                "Daily_Energy_kWh": round(c1["p_m"][i].sum() / 60.0, 4),
            }
        )

    non_coinc_p = sum(p.max() for p in c1["p_m"])
    non_coinc_s = sum(s.max() for s in c1["s_m"])
    idx_cp = c1["p_sum_kw"].idxmax()
    idx_cs = c1["s_coinc_kva"].idxmax()

    peak_rows.extend(
        [
            {
                "Service": "Sum of Non-Coincident Peaks",
                "Peak_P_kW": round(non_coinc_p, 4),
                "Peak_P_Time": "Various",
                "Peak_S_kVA": round(non_coinc_s, 4),
                "Peak_S_Time": "Various",
                "Daily_Energy_kWh": round(c1["p_sum_kw"].sum() / 60.0, 4),
            },
            {
                "Service": "Coincident Sum (3 Meters)",
                "Peak_P_kW": round(c1["p_sum_kw"].iloc[idx_cp], 4),
                "Peak_P_Time": c1["time_str"].iloc[idx_cp],
                "Peak_S_kVA": round(c1["s_coinc_kva"].iloc[idx_cs], 4),
                "Peak_S_Time": c1["time_str"].iloc[idx_cs],
                "Daily_Energy_kWh": round(c1["p_sum_kw"].sum() / 60.0, 4),
            },
        ]
    )

    peak_df = pd.DataFrame(peak_rows)
    print("\n=== TABLE: INDIVIDUAL VS. COINCIDENT PEAKS (CASE 1) ===")
    print(peak_df.to_string(index=False))
    print(
        f"Diversity Factor (S_non_coinc / S_coinc): {non_coinc_s / c1['s_coinc_kva'].max():.3f}"
    )
    print(f"Peak Transformer Loss: {c1['p_loss_w'].max():.2f} W (Mean: {c1['p_loss_w'].mean():.2f} W)")
    # peak_df.to_csv(OUT_ROOT / "task2_individual_vs_coincident.csv", index=False)

    # --- Plot 1: Individual House Demand & Combined Coincident Demand ---
    fig, axes = plt.subplots(2, 1, figsize=(10, 6.5), sharex=True)
    for i in range(3):
        axes[0].plot(c1["time"], c1["p_m"][i], label=f"House {i+1}", linewidth=1.1)
    axes[0].set_ylabel("Real Power (kW)")
    axes[0].set_title("Individual Residential Service Demand (Case 1: Constant Power)")
    axes[0].legend(loc="upper right")
    axes[0].grid(True, alpha=0.3)

    axes[1].plot(
        c1["time"],
        c1["s_in_kva"],
        label="Transformer Input Apparent Power ($S_{in}$)",
        linewidth=1.2,
    )
    axes[1].plot(
        c1["time"],
        c1["p_sum_kw"],
        "--",
        label="Coincident Meter Real Power ($\\sum P_{meter}$)",
        linewidth=1.1,
    )
    axes[1].set_ylabel("Power (kW / kVA)")
    axes[1].set_xlabel("Time (PST)")
    axes[1].set_title("Combined Coincident Service and Transformer Demand")
    axes[1].legend(loc="upper right")
    axes[1].grid(True, alpha=0.3)
    axes[1].xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))
    plt.tight_layout()
    plt.savefig(FIG_DIR / "household_and_coincident_demand.png", dpi=300)
    plt.close()

    # --- Plot 2: Water Heater Response (Draw, Tank Temp, Electrical Load) ---
    fig, axes = plt.subplots(3, 1, figsize=(10, 8), sharex=True)
    for i, wh in enumerate(c1["whs"], start=1):
        axes[0].plot(wh["timestamp"], wh["water_demand"].astype(float), label=f"House {i}", linewidth=1.0)
        axes[1].plot(wh["timestamp"], wh["temperature"].astype(float), label=f"House {i}", linewidth=1.0)
        axes[2].plot(wh["timestamp"], wh["actual_load"].astype(float), label=f"House {i}", linewidth=1.0)

    axes[0].set_ylabel("Water Draw (GPM)")
    axes[0].set_title("Water-Heater Thermal and Electrical Response (Case 1)")
    axes[0].legend(loc="upper right")
    axes[0].grid(True, alpha=0.3)

    axes[1].axhline(121.0, color="gray", linestyle=":", linewidth=0.9, label="Deadband (119–121 °F)")
    axes[1].axhline(119.0, color="gray", linestyle=":", linewidth=0.9)
    axes[1].set_ylabel("Tank Temp (°F)")
    axes[1].legend(loc="lower right")
    axes[1].grid(True, alpha=0.3)

    axes[2].set_ylabel("Element Power (kW)")
    axes[2].set_xlabel("Time (PST)")
    axes[2].legend(loc="upper right")
    axes[2].grid(True, alpha=0.3)
    axes[2].xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))
    plt.tight_layout()
    plt.savefig(FIG_DIR / "water_heater_response.png", dpi=300)
    plt.close()

    # --- Plot 3: Source-to-Service Power & Transformer Losses ---
    fig, (ax1, ax2) = plt.subplots(
        2, 1, figsize=(11, 6.5), sharex=True, gridspec_kw={"height_ratios": [2.5, 1]}
    )
    ax1.plot(
        c1["time"],
        c1["p_in_kw"],
        label="Transformer Input Real Power ($P_{in}$)",
        linewidth=1.6,
        color="#1f77b4",
    )
    ax1.plot(
        c1["time"],
        c1["p_sum_kw"],
        "--",
        label="Sum of 3 Service Meters ($P_{H1} + P_{H2} + P_{H3}$)",
        linewidth=1.3,
        color="#ff7f0e",
    )
    ax1.set_ylabel("Real Power (kW)")
    ax1.set_title("Transformer-Input Real Power vs. Sum of Three Service-Meter Real Powers")
    ax1.legend(loc="upper right")
    ax1.grid(True, alpha=0.35)

    ax2.plot(
        c1["time"],
        c1["p_loss_w"],
        color="#d62728",
        linewidth=1.2,
        label="Power Difference / Transformer Losses ($P_{in} - \\sum P_{meter}$)",
    )
    ax2.set_ylabel("Losses (W)")
    ax2.set_xlabel("Time (PST)")
    ax2.legend(loc="upper right")
    ax2.grid(True, alpha=0.35)
    ax2.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))
    plt.tight_layout()
    plt.savefig(FIG_DIR / "transformer_vs_service_power.png", dpi=300, bbox_inches="tight")
    plt.close()


def save_zip_comparison_plot(results, c1_key="Case 1: Constant Power"):
    """Plot 4-case ZIP load differences and minimum service voltages."""
    c1 = results[c1_key]
    fig, axes = plt.subplots(2, 1, figsize=(10, 6.5), sharex=True)
    for label, res in results.items():
        delta_w = (res["p_sum_kw"] - c1["p_sum_kw"]) * 1000.0
        axes[0].plot(res["time"], delta_w, label=label, linewidth=1.1)
        axes[1].plot(res["time"], res["v_min_series"] / 120.0, label=label, linewidth=1.1)

    axes[0].set_ylabel("$\\Delta P$ vs. Case 1 (W)")
    axes[0].set_title("ZIP Load Model Comparison (400 kVA Baseline)")
    axes[0].legend(loc="best")
    axes[0].grid(True, alpha=0.3)

    axes[1].set_ylabel("Min Service Voltage (p.u.)")
    axes[1].set_xlabel("Time (PST)")
    axes[1].legend(loc="best")
    axes[1].grid(True, alpha=0.3)
    axes[1].xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))
    plt.tight_layout()
    plt.savefig(FIG_DIR / "zip_comparison.png", dpi=300)
    plt.close()


def main():
    results = {}
    zip_rows = []

    for label, folder in CASES:
        if not folder.is_dir():
            print(f"[SKIP] Folder not found: {folder}")
            continue
        res = analyze_case(folder)
        results[label] = res

        idx_s_in = res["s_in_kva"].idxmax()
        idx_s_coinc = res["s_coinc_kva"].idxmax()
        idx_vmin = res["v_min_series"].idxmin()

        e_in_kwh = res["p_in_kw"].sum() / 60.0
        e_sum_kwh = res["p_sum_kw"].sum() / 60.0
        losses_wh = (e_in_kwh - e_sum_kwh) * 1000.0
        vmin_v = res["v_min_series"].iloc[idx_vmin]
        vmax_v = res["v_max_series"].max()

        zip_rows.append(
            {
                "Case": label,
                "Peak_Coinc_P_kW": round(res["p_sum_kw"].max(), 4),
                "Peak_Coinc_S_kVA": round(res["s_coinc_kva"].iloc[idx_s_coinc], 4),
                "Peak_Xfmr_S_in_kVA": round(res["s_in_kva"].iloc[idx_s_in], 4),
                "Peak_Time": res["time_str"].iloc[idx_s_in],
                "Min_V_V": round(vmin_v, 4),
                "Min_V_pu": round(vmin_v / 120.0, 5),
                "Max_V_V": round(vmax_v, 4),
                "Max_V_pu": round(vmax_v / 120.0, 5),
                "Daily_E_in_kWh": round(e_in_kwh, 4),
                "Daily_E_meters_kWh": round(e_sum_kwh, 4),
                "Daily_Losses_Wh": round(losses_wh, 3),
            }
        )

    zip_df = pd.DataFrame(zip_rows)
    print("\n=== TABLE: 4-CASE ZIP COMPARISON (400 kVA BASELINE) ===")
    print(zip_df.to_string(index=False))
    # zip_df.to_csv(OUT_ROOT / "task2_zip_comparison.csv", index=False)

    c1_key = "Case 1: Constant Power"
    if c1_key in results:
        save_case1_plots_and_tables(results[c1_key])
    if len(results) >= 2 and c1_key in results:
        save_zip_comparison_plot(results, c1_key)

    # print(f"\nSaved figures to {FIG_DIR} and summary CSVs to {OUT_ROOT}.")
    print(f"\nSaved figures to {FIG_DIR}.")


if __name__ == "__main__":
    main()