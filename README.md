## Run the Simulations
Run each ZIP case using its wrapper file:

```bash
gridlabd case1_P.glm
gridlabd case2_I.glm
gridlabd case3_Z.glm
gridlabd case4_ZIP.glm
```

*(Running `gridlabd main.glm` directly uses the `#ifndef` failsafe defaults in `constants.glm` and runs Case 1 into `outputs/case1_P/`.)*

---

## Generated Outputs

Each run writes 7 CSV files at 1-minute resolution into its respective `outputs/case*/` folder:
- `distribution_xfmr_data.csv` - Transformer `power_in`, `power_out`, and primary/secondary currents
- `meter_data1.csv` – `meter_data3.csv` - Service voltages, currents, real power, and apparent power
- `water_heater1.csv` – `water_heater3.csv` - Tank temperature, electrical load, and hot-water draw

---