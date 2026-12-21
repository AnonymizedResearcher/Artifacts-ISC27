from pathlib import Path
import os

# arguments parsing, just the experiment folder
import argparse
parser = argparse.ArgumentParser()
parser.add_argument("experiment_type")
args = parser.parse_args()
EXPERIMENT_TYPE = args.experiment_type

HOME = Path.home()

# Workflow pipeline dir
WORKFLOW_ROOT = <your_path_to_workflow_root>  # Replace with the actual path to your workflow root
# Workloads
WORKLOADS_ROOT = <your_path_to_workloads_root>  # Replace with the actual path to your workloads root
# Experiment dir
EXPERIMENT_ROOT = <your_path_to_experiment_root>  # Replace with the actual path to your experiment root
USER_NAME = <your_username>  # Replace with your actual username
# Result parallel file system dir
VAST_ROOT = <your_path_to_results_root>  # Replace with the actual path to your results root
# VAST_WORKLOADS_DIR
VAST_WORKLOADS_DIR = <your_path_where_benchmkars_were_built>  # Replace with the actual path where benchmarks were built

from paths import *

with open(f"{WORKFLOW_ROOT}/paths.sh", "w") as f:
    f.write(f'export WORKFLOW_ROOT="{WORKFLOW_ROOT}"\n')
    f.write(f'export WORKLOADS_ROOT="{WORKLOADS_ROOT}"\n')
    f.write(f'export EXPERIMENT_ROOT="{EXPERIMENT_ROOT}"\n')
    f.write(f'export VAST_ROOT="{VAST_ROOT}"\n')
    f.write(f'export VAST_WORKLOADS_DIR="{VAST_WORKLOADS_DIR}"\n')