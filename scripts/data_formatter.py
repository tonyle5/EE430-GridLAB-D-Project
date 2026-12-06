import pandas as pd
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "inputs"
FILES = [ROOT / 'house_profile_1.csv', ROOT / 'house_profile_2.csv', ROOT / 'house_profile_3.csv']
PF = 0.95  # power factor


for f in FILES:
    df = pd.read_csv(f, comment='#', header=None)
    
    # UNCOMMENT LINES BASED ON NEED
    # df[0] = df[0].str.replace('2021-12-25', '2025-09-01')
    # df[1] = df[1].astype(float) * 1000
    # df[1] = df[1].astype(float) * (1/PF)
    # df = df.drop_duplicates(subset=0, keep="first")

    df.to_csv(f, header=False, index=False)
