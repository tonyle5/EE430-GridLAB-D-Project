import re
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

# ---------- Helper to parse GridLAB-D complex strings ----------
def parse_real_power(series):
    """Extract real power (in Watts) from GridLAB-D polar (+mag+angd) or rect (+a+bj) strings."""
    vals = []
    for s in series.astype(str):
        s = s.strip()
        # Polar format: +1234.56+18.19d or +1234.56-18.19d
        m_polar = re.match(r'^([+-]?\d+(?:\.\d+)?(?:e[+-]?\d+)?)([+-]\d+(?:\.\d+)?(?:e[+-]?\d+)?)d$', s, re.I)
        if m_polar:
            mag = float(m_polar.group(1))
            ang_deg = float(m_polar.group(2))
            vals.append(mag * np.cos(np.radians(ang_deg)))
            continue
        # Rectangular format: +1234.56+345.67j or +1234.56+345.67i
        try:
            c = complex(s.replace('i', 'j'))
            vals.append(c.real)
        except ValueError:
            vals.append(np.nan)
    return np.array(vals)

# ---------- 1. Read GridLAB-D Recorder CSVs ----------
# Note: Adjust filename if your transformer recorder outputs to a different name in outputs/
xfmr = pd.read_csv("outputs/distribution_xfmr_data.csv", comment='#', header=None)
m1 = pd.read_csv("outputs/meter_data1.csv", comment='#', header=None)
m2 = pd.read_csv("outputs/meter_data2.csv", comment='#', header=None)
m3 = pd.read_csv("outputs/meter_data3.csv", comment='#', header=None)

# ---------- 2. Parse Timestamps & Align Data ----------
# Columns in transformer_data.csv:
# 0: timestamp, 1: power_in, 2: power_out, 3: current_in_C, 4: current_out_A, 5: current_out_B
xfmr_df = pd.DataFrame({
    "time": pd.to_datetime(xfmr.iloc[:, 0].str.replace(" PST", "", regex=False)),
    "P_xfmr_in_kW": parse_real_power(xfmr.iloc[:, 1]) / 1000.0
})

# Columns in meter_dataX.csv:
# 0: timestamp, 1: v1, 2: v2, 3: i1, 4: i2, 5: measured_real_power (W), 6: measured_power (VA)
df_m1 = pd.DataFrame({
    "time": pd.to_datetime(m1.iloc[:, 0].str.replace(" PST", "", regex=False)),
    "P_h1_kW": pd.to_numeric(m1.iloc[:, 5], errors="coerce") / 1000.0
})
df_m2 = pd.DataFrame({
    "time": pd.to_datetime(m2.iloc[:, 0].str.replace(" PST", "", regex=False)),
    "P_h2_kW": pd.to_numeric(m2.iloc[:, 5], errors="coerce") / 1000.0
})
df_m3 = pd.DataFrame({
    "time": pd.to_datetime(m3.iloc[:, 0].str.replace(" PST", "", regex=False)),
    "P_h3_kW": pd.to_numeric(m3.iloc[:, 5], errors="coerce") / 1000.0
})

# Merge on aligned timestamps
df = (
    xfmr_df
    .merge(df_m1, on="time", how="inner")
    .merge(df_m2, on="time", how="inner")
    .merge(df_m3, on="time", how="inner")
)

# Sum of the three service-meter real powers and transformer loss difference
df["P_sum_meters_kW"] = df["P_h1_kW"] + df["P_h2_kW"] + df["P_h3_kW"]
df["P_loss_W"] = (df["P_xfmr_in_kW"] - df["P_sum_meters_kW"]) * 1000.0

# ---------- 3. Numerical Power & Energy Checks (Task 2.1 & 2.3) ----------
dt_hours = 1.0 / 60.0  # 60-second recording interval
e_xfmr_kwh = (df["P_xfmr_in_kW"] * dt_hours).sum()
e_meters_kwh = (df["P_sum_meters_kW"] * dt_hours).sum()
e_loss_kwh = e_xfmr_kwh - e_meters_kwh

print("=== Source-to-Service Power & Energy Balance ===")
print(f"Peak House 1 Real Power:        {df['P_h1_kW'].max():.3f} kW")
print(f"Peak House 2 Real Power:        {df['P_h2_kW'].max():.3f} kW")
print(f"Peak House 3 Real Power:        {df['P_h3_kW'].max():.3f} kW")
print(f"Coincident Peak (3 Meters):     {df['P_sum_meters_kW'].max():.3f} kW")
print(f"Peak Transformer Input Power:   {df['P_xfmr_in_kW'].max():.3f} kW")
print(f"Peak Transformer Loss:          {df['P_loss_W'].max():.2f} W (Mean: {df['P_loss_W'].mean():.2f} W)")
print(f"Total Transformer Input Energy: {e_xfmr_kwh:.3f} kWh")
print(f"Total 3-House Meter Energy:     {e_meters_kwh:.3f} kWh")
print(f"Total Transformer Losses:       {e_loss_kwh:.3f} kWh ({(e_loss_kwh / e_xfmr_kwh) * 100:.2f}%)")

# ---------- 4. Plot on the Same Time Axis ----------
fig, (ax1, ax2) = plt.subplots(
    2, 1, figsize=(11, 6.5), sharex=True, gridspec_kw={"height_ratios": [2.5, 1]}
)

# Top panel: Transformer-input real power vs. Sum of 3 service meters
ax1.plot(df["time"], df["P_xfmr_in_kW"], label="Transformer Input Real Power ($P_{in}$)", linewidth=1.6, color="#1f77b4")
ax1.plot(df["time"], df["P_sum_meters_kW"], "--", label="Sum of 3 Service Meters ($P_{H1} + P_{H2} + P_{H3}$)", linewidth=1.3, color="#ff7f0e")
ax1.set_ylabel("Real Power (kW)")
ax1.set_title("Transformer-Input Real Power vs. Sum of Three Service-Meter Real Powers")
ax1.legend(loc="upper right")
ax1.grid(True, alpha=0.35)

# Bottom panel: Difference = Transformer Losses (P_in - Sum of Meters)
ax2.plot(df["time"], df["P_loss_W"], color="#d62728", linewidth=1.2, label="Power Difference / Transformer Losses ($P_{in} - \\sum P_{meter}$)")
ax2.set_ylabel("Losses (W)")
ax2.set_xlabel("Time")
ax2.legend(loc="upper right")
ax2.grid(True, alpha=0.35)

ax2.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))
plt.tight_layout()
plt.savefig("graphs/transformer_vs_service_power.png", dpi=300, bbox_inches="tight")
plt.show()

# import pandas as pd
# import matplotlib.pyplot as plt

# # ---------- Read CSV files ----------
# house_profile_1 = pd.read_csv("inputs/house_profile_1.csv", comment='#', header=None)
# water_draw = pd.read_csv("inputs/water_draw1.csv", comment='#', header=None)
# meter_data1 = pd.read_csv("outputs/meter_data1.csv", comment='#', header=None)
# water_heater1 = pd.read_csv("outputs/water_heater1.csv", comment='#', header=None)

# # ---------- Timestamps ----------
# profile_time = pd.to_datetime(house_profile_1.iloc[:, 0])
# draw_time = pd.to_datetime(water_draw.iloc[:, 0])
# meter_time = pd.to_datetime(meter_data1.iloc[:, 0].str.replace(" PST", "", regex=False))
# wh_time = pd.to_datetime(water_heater1.iloc[:, 0].str.replace(" PST", "", regex=False))




# # ---------- GridLAB-D value parsing ----------
# # Voltage is POLAR ("120.089+120d" = 120.089 V at 120 deg): magnitude is the first number.
# voltage = pd.to_numeric(
#     meter_data1.iloc[:, 1].str.extract(r'^\s*([+-]?[\d.]+(?:[eE][+-]?\d+)?)')[0]
# )

# # Current is RECTANGULAR ("-9.29749+16.2751j"): complex magnitude is correct.
# current = meter_data1.iloc[:, 3].str.strip().apply(complex).abs()

# real_power = pd.to_numeric(meter_data1.iloc[:, 5])      # W
# wh_load = pd.to_numeric(water_heater1.iloc[:, 2])       # kW

# # ---------- Plots ----------
# fig, axes = plt.subplots(6, 1, figsize=(14, 16), sharex=True)

# axes[0].plot(profile_time, house_profile_1.iloc[:, 1])
# axes[0].set_title("House 1 Demand")
# axes[0].set_ylabel("Power (W)")

# axes[1].plot(draw_time, water_draw.iloc[:, 1])
# axes[1].set_title("Water Draw")
# axes[1].set_ylabel("Demand (GPM)")

# axes[2].plot(meter_time, voltage)
# axes[2].set_title("Meter Voltage")
# axes[2].set_ylabel("Voltage (V)")
# # axes[2].set_ylim(118, 122)   # uncomment to show the sag at true scale

# axes[3].plot(meter_time, current)
# axes[3].set_title("Meter Current")
# axes[3].set_ylabel("Current (A)")

# axes[4].plot(meter_time, real_power)
# axes[4].set_title("Meter Real Power")
# axes[4].set_ylabel("Power (W)")

# axes[5].plot(wh_time, wh_load)
# axes[5].set_title("Water Heater Actual Load")
# axes[5].set_ylabel("Load (kW)")
# axes[5].set_xlabel("Timestamp")

# for ax in axes:
#     ax.grid(True)

# plt.xticks(rotation=45)
# plt.tight_layout()
# plt.show()