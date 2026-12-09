import os
import subprocess

# Configure each simulation:
# Tuple order: (glm_file, out_dir, NEW_TRANSFORMER, P_FRAC, I_FRAC, Z_FRAC)
# Pass None for any argument you want to skip, or omit trailing items completely.
simulations = [
    # Task 1
    ("main.glm"),

    # Task 2
    ("case1_P.glm"),
    ("case2_I.glm"),
    ("case3_Z.glm"),
    ("case4_ZIP.glm"),

    # Task 3 10kVA, Order: (FILE_NAME, OUT_DIR, NEW_TRANSFORMER, P_FRAC, I_FRAC, Z_FRAC)
    ("main.glm",   "outputs/new_transformer/10kVA/case1_P",   "0.0", "1.0", "0.0", "0.0"),
    ("main.glm",   "outputs/new_transformer/10kVA/case2_I",   "0.0", "0.0", "1.0", "0.0"),
    ("main.glm",   "outputs/new_transformer/10kVA/case3_Z",   "0.0", "0.0", "0.0", "1.0"),
    ("main.glm", "outputs/new_transformer/10kVA/case4_ZIP",   "0.0", "0.3", "0.3", "0.4"),

    # Task 3 15kVA, Order: (FILE_NAME, OUT_DIR, NEW_TRANSFORMER, P_FRAC, I_FRAC, Z_FRAC)
    ("main.glm",   "outputs/new_transformer/15kVA/case1_P",   "1.0", "1.0", "0.0", "0.0"),
    ("main.glm",   "outputs/new_transformer/15kVA/case2_I",   "1.0", "0.0", "1.0", "0.0"),
    ("main.glm",   "outputs/new_transformer/15kVA/case3_Z",   "1.0", "0.0", "0.0", "1.0"),
    ("main.glm", "outputs/new_transformer/15kVA/case4_ZIP",   "1.0", "0.3", "0.3", "0.4"),
]

# Maps tuple index (starting at index 2) to its GridLAB-D -D variable name
d_flag_names = [
    "NEW_TRANSFORMER",  # index 2
    "P_FRAC",           # index 3
    "I_FRAC",           # index 4
    "Z_FRAC",           # index 5
]

for item in simulations:
    # Handle plain string entries as 1-item tuples
    if isinstance(item, str):
        item = (item,)

    glm_file = item[0]
    output_dir = item[1] if len(item) > 1 else None

    command = ["gridlabd"]
    status_parts = [f"Starting {glm_file}"]

    # Create folder and add OUT_DIR if provided
    if output_dir is not None:
        os.makedirs(output_dir, exist_ok=True)
        command.extend(["-D", f"OUT_DIR={output_dir}"])
        status_parts.append(f"OUT_DIR={output_dir}")

    # Loop through optional -D flags (NEW_TRANSFORMER, P_FRAC, I_FRAC, Z_FRAC)
    for idx, flag_name in enumerate(d_flag_names, start=2):
        if len(item) > idx and item[idx] is not None:
            val = item[idx]
            command.extend(["-D", f"{flag_name}={val}"])
            status_parts.append(f"{flag_name}={val}")

    command.append(glm_file)
    print(f"--- {' | '.join(status_parts)} ---")

    try:
        result = subprocess.run(
            command,
            check=True,
            text=True,
            capture_output=True
        )
        print(f"Successfully finished {glm_file}.\n")

    except subprocess.CalledProcessError as e:
        print(f"Error running {glm_file} (Return code {e.returncode}):")
        print(e.stderr)
        continue

    except FileNotFoundError:
        print("Error: 'gridlabd' command not found. Check your system PATH.")
        break

print("All simulations processed.")