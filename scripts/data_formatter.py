from pathlib import Path
import pandas as pd

INPUT_DIR = Path(__file__).resolve().parent.parent / "inputs"
RAW_DIR = INPUT_DIR / "raw_data"
INPUT_DIR.mkdir(parents=True, exist_ok=True)

FILES = [
    "house_profile_1.csv",
    "house_profile_2.csv",
    "house_profile_3.csv",
    "water_draw_1.csv",
    "water_draw_2.csv",
    "water_draw_3.csv",
]
PF = 0.95  # lagging power factor

for name in FILES:
    raw_path = RAW_DIR / name
    out_path = INPUT_DIR / name

    df = pd.read_csv(raw_path, comment="#", header=None)

    # Strip non-numeric header row (present in house_profile_*.csv, absent in water_draw_*.csv)
    df[1] = pd.to_numeric(df[1], errors="coerce")
    df = df.dropna(subset=[1]).copy()

    df[0] = df[0].astype(str).str.strip()
    df = df.drop_duplicates(subset=0, keep="first")

    # Convert household demand from kW to VA at 0.95 PF; leave water_draw (GPM) unchanged
    if name.startswith("house_profile"):
        df[1] = df[1] * 1000.0 / PF

    df.to_csv(out_path, header=False, index=False)
    print(f"Saved {out_path} ({len(df)} rows)")