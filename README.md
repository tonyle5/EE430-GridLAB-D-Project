# GridLAB-D Residential Load Modeling

EE 430/530 - Analytical Methods for Power Systems

Authors:

* Tony Le
* Soham Kalbag

This project models three residential homes each having its own electric water heater over a 24-hour period. It compares four ZIP configuration to determine distribution transformer sizing.

### 1. Setup

Install GridLAB-D (version 5.3.0), Python 3 (Python 3.13), and Git. `gridlabd`, `python`, `git` must be on PATH/bin.

```sh
git clone https://github.com/tonyle5/EE430-GridLAB-D-Project
cd EE430-GridLAB-D-Project
python -m pip install numpy pandas matplotlib
```

## Run the Simulations

Run all simulations by running the following command:
```sh
python run_sims.py
```

Running this file executes the following simulations:
* Task1 (constant power)
* Task2 ZIP loads (4 ZIP cases)
* Task3 10kVA and 15kVA transformer simulation with ZIP loads
---

## Run Analysis
### Task 2:
Run `python analyze_task2.py`. Read console output for 4-case zip comparison and look in `graphs/` folder for generated graphs comparing ZIP loads.

### Task 3:

Run `python transformer_analysis.py` to get coincident power data from console.

Run `python analyze_task3.py` to generate candidate transformer comparison table in the console and output graphs for comparing the 10kVA and 15kVA transformers in the `graphs/` folder.

## Files
| File or directory | Purpose |
| :--- | :--- |
| `main.glm` | Base simulation model including clock, modules, solver, recorders, and core topology |
| `case1_P.glm`–`case4_ZIP.glm` | Case-specific simulation configurations for P, I, Z, and composite ZIP load models |
| `constants.glm` | Shared parameters including ZIP fractions, transformer ratings, and output paths |
| `house1.glm`–`house3.glm` | Residential loads, triplex meters, and water heaters |
| `primary_topology.glm` | Primary feeder topology and overhead/underground line segments |
| `line_configs.glm` | Conductor and spacing configurations for primary and triplex lines |
| `substation_transformer.glm` | Upstream substation transformer |
| `distribution_xfmr.glm` | Shared residential distribution transformer |
| `inputs/raw_data/` | Original raw demand and water draw datasets |
| `inputs/` | Formatted GridLAB-D player CSV files (`house_profile_*.csv`, `water_draw_*.csv`) |
| `outputs/` | Simulation CSV outputs organized by load case (`case1_P`–`case4_ZIP`) and transformer sizing (`10kVA`, `15kVA`) |
| `graphs/` | Generated analysis plots and comparison figures |
| `scripts/` | Python scripts for data formatting, batch simulation execution, and results analysis |

## Input Data Formatting

```sh
python scripts/data_formatter.py
```

This script validates the 6 input CSV files, converts household power from kW to VA with a 0.95 lagging power factor and formats timestamps for GridLAB-D. It also removes any duplicate data/timestamps.

## Acknowledgements

The project is based on [IEEE four-node feeder starter model](https://github.com/MidrarAdham/IEEE_4_Node_Feeder_Exercise) and input data is from course-provided demand datasets.

Google Gemini was used as the primary tool to generate plotting scripts and to troubleshoot code.
