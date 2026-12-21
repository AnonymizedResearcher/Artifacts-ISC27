#!/usr/bin/env python3

import csv
import json
from pathlib import Path
from collections import Counter
import sys

ROOT = <your_path_to_root>  # Replace <your_path_to_root> with the actual path
RES = <your_parth_to_results>  # Replace <your_path_to_results> with the actual path

# EXP = "10_phase1"
# EXP = "11_phase2"
# EXP = "12_phase3"
# SYS = "dane"

# Experiment loop done: Submitted: 32, Skipped: 168, Total: 200

EXP = "10_phase1_gpu"
SYS = "tuolumne"

OUTPUT = ROOT / EXP / SYS / "failed_jobs.csv"

HIERARCHIES = ("none", "horizontal", "vertical")
# HIERARCHIES = ("vertical",)

failures = []
total_jobs = 0

for hierarchy in HIERARCHIES:
    hierarchy_dir = RES / EXP / SYS / hierarchy

    print(f"Searching: {hierarchy_dir}")
    print(f"Files found: {len(list(hierarchy_dir.rglob('metrics_workload.csv')))}")

    for metrics_file in sorted(hierarchy_dir.rglob("metrics_workload.csv")):
        experiment = metrics_file.parent.name

        # get nodelist from metrics_hieararchy.json
        hierarchy_file = hierarchy_dir / experiment / "metrics_hierarchy.json"
        if hierarchy_file.exists():
            with hierarchy_file.open() as f:
                hierarchy_data = json.load(f)
                nodelist = hierarchy_data.get("instance_level",{}).get("0",{}).get("resource_list",{}).get("nodelist", "NA")
        else:
            nodelist = "NA"


        with metrics_file.open(newline="") as f:
            reader = csv.DictReader(f)

            for job in reader:
                total_jobs += 1
                exit_status = int(job["exit_status"])

                if exit_status != 0:

                    # If there were failed jobs, mark the experiment as failed by removing the finished.log file
                    finished_log = metrics_file.parent / "finished.log"
                    if finished_log.exists():
                        finished_log.unlink()
                        print(f"Removed: {finished_log}")

                    failures.append({
                        "hierarchy": hierarchy,
                        "experiment": experiment,
                        "instance_level": job["instance_level"],
                        "job_index": job["job_index"],
                        "exit_status": exit_status,
                        "exception_type": job["exception_type"],
                        "exception_severity": job["exception_severity"],
                        "exception_note": job["exception_note"],                       
                        "workload": job["workload"],
                        "problem_class": job["problem_class"],
                        "resource_class": job["resource_class"],
                        "requested_time": job["requested_time"],
                        "requested_nodes": job["requested_nodes"],
                        "requested_slots_per_node": job["requested_slots_per_node"],
                        "requested_cores_per_slot": job["requested_cores_per_slot"],
                        "requested_gpus_per_slot": job["requested_gpus_per_slot"],
                        "allocated_nodes": job["allocated_nodes"],
                        "allocated_cores": job["allocated_cores"],
                        "allocated_gpus": job["allocated_gpus"],
                    })

# write files of failed jobs
with OUTPUT.open("w", newline="") as f:
    writer = csv.DictWriter(
        f,
        fieldnames=[
            "hierarchy",
            "experiment",
            "job_index",
            "instance_level",
            "exit_status",
            "exception_type",
            "exception_severity",
            "exception_note",
            "workload",
            "problem_class",
            "resource_class",            
            "requested_time",
            "requested_nodes",
            "requested_slots_per_node",
            "requested_cores_per_slot",
            "requested_gpus_per_slot",
            "allocated_nodes",
            "allocated_cores",
            "allocated_gpus",
        ],
    )
    writer.writeheader()
    writer.writerows(failures)

# Write failed experiments with failure counts
EXPERIMENTS_OUTPUT = ROOT / EXP / SYS / "failed_jobs_in_experiments.csv"

failed_experiments = Counter(
    (job["hierarchy"], job["experiment"], job["workload"])
    for job in failures
)

sorted_experiments = sorted(
    failed_experiments.items(),
    key=lambda item: item[1],
    reverse=True,
)

with EXPERIMENTS_OUTPUT.open("w", newline="") as f:
    writer = csv.writer(f)
    writer.writerow(["hierarchy", "experiment", "workload" ,"failed_jobs",])

    for (hierarchy, experiment, workload), count in sorted_experiments:
        writer.writerow([hierarchy, experiment, workload , count])

print(f"Found {len(failed_experiments)} unique experiments with failed jobs.")
# print(f"Results written to {EXPERIMENTS_OUTPUT}")

print(f"Found {total_jobs:,} total jobs.")
print(f"Found {len(failures):,} failed jobs.")
print(f"Failure rate: {len(failures) / total_jobs:.2%}" if total_jobs else "No jobs found.")
# print(f"Results written to {OUTPUT}")

# summary statistics
counts = Counter(
    (job["problem_class"], job["resource_class"])
    for job in failures
)
print("--------------------------------")
print("Failed jobs by problem class and resource class:")
for combination in ("AL", "AH", "CL", "CH"):
    print(f"{combination}: {counts[(combination[0], combination[1])]:,}")
print("================================")    