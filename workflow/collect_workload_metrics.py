#!/usr/bin/env python3

import argparse
import csv
import json
import subprocess
from pathlib import Path


def collect_job_metrics(instance_job_path, jobs):
    """
    Collect metrics for all workload jobs inside a Flux instance
    using a single Flux proxy invocation.
    """

    job_ids = [job["jobid"] for job in jobs]

    commands = []

    for job_id in job_ids:
        commands.append(
            f'echo "JOB:{job_id}"; '
            f'flux job info "{job_id}" jobspec; '
            f'flux job info "{job_id}" eventlog; '
            f'flux job info "{job_id}" R'            
        )

    # collect in batches of 100 commands to avoid command line length limits
    outputs = []

    for i in range(0, len(commands), 100):
        command = "; ".join(commands[i:i + 100])

        outputs.append(
            subprocess.check_output(
                [
                    "flux",
                    "proxy",
                    instance_job_path,
                    "bash",
                    "-c",
                    f"'{command}'",
                ],
                text=True,
            )
        )

    output = "".join(outputs)

    # -------------------------------------------------------------------------
    # Split output into eventlogs for individual jobs

    eventlogs = {}
    jobspecs = {}
    allocations = {}
    current_job_id = None

    for line in output.splitlines():

        if line.startswith("JOB:"):
            current_job_id = line.removeprefix("JOB:")
            eventlogs[current_job_id] = []
            jobspecs[current_job_id] = None
            continue

        if line.strip() and current_job_id is not None:
            data = json.loads(line)

        if "attributes" in data:
            jobspecs[current_job_id] = data
        elif "execution" in data:
            allocations[current_job_id] = data
        else:
            eventlogs[current_job_id].append(data)

    # -------------------------------------------------------------------------
    # Extract metrics

    metrics = {}

    for job_id, eventlog in eventlogs.items():

        times = {}

        for event in eventlog:
            times[event["name"]] = event["timestamp"]

        finish = next(
            (
                event for event in eventlog
                if event["name"] == "finish"
            ),
            None,
        )

        exception = next(
            (
                event for event in eventlog
                if event["name"] == "exception"
                and event.get("context", {}).get("severity") == 0
            ),
            None,
        )

        exception_context = exception["context"] if exception else {}

        # Requested time
        requested_time = (
            jobspecs[job_id]["attributes"]["system"].get("duration")
        )

        # Requested resources
        resources = jobspecs[job_id]["resources"][0]

        if resources["type"] == "node":
            requested_nodes = resources["count"]
            resources = resources["with"][0]
        else:
            requested_nodes = 1

        requested_slots = resources["count"]

        requested_cores_per_slot = next(
            (r["count"] for r in resources["with"] if r["type"] == "core"),
            0,
        )

        requested_gpus_per_slot = next(
            (r["count"] for r in resources["with"] if r["type"] == "gpu"),
            0,
        )   

        # grab actual resources it was running on
        allocation = allocations.get(job_id, {})
        execution = allocation.get("execution", {})

        nodelist = execution.get("nodelist", "NA")

        cores = [
            {
                "rank": entry["rank"],
                "cores": entry["children"].get("core", "")
            }
            for entry in execution.get("R_lite", [])
        ]

        gpus = [
            {
                "rank": entry["rank"],
                "gpus": entry["children"].get("gpu", "")
            }
            for entry in execution.get("R_lite", [])
            if "gpu" in entry["children"]
        ]        

        # cpu afinity
        cpu_affinity = (
            jobspecs[job_id]
            .get("attributes", {})
            .get("system", {})
            .get("shell", {})
            .get("options", {})
            .get("cpu-affinity", "NA")
        )

        metrics[job_id] = {
            "submit_time": times.get("submit"),
            "alloc_time": times.get("alloc"),
            "start_time": times.get("start"),
            "finish_time": times.get("finish"),
            "clean_time": times.get("clean"),
            "requested_time": requested_time,
            "requested_nodes": requested_nodes,            
            "requested_slots_per_node": requested_slots,
            "requested_cores_per_slot": requested_cores_per_slot,
            "requested_gpus_per_slot": requested_gpus_per_slot,
            "cpu_affinity": cpu_affinity,            
            "allocated_nodes": nodelist,
            "allocated_cores": json.dumps(cores),
            "allocated_gpus": json.dumps(gpus),
            "exit_status":
                finish["context"]["status"]
                if finish is not None
                else None,
            "exception_type": exception_context.get("type", "NA"),
            "exception_severity": exception_context.get("severity", "NA"),
            "exception_note": exception_context.get("note", "NA"),
        }

    return metrics


# -----------------------------------------------------------------------------
def main():

    parser = argparse.ArgumentParser()

    parser.add_argument("instance_job_path")
    parser.add_argument("jobids_csv", type=Path)
    parser.add_argument("output_csv", type=Path)

    args = parser.parse_args()

    # -------------------------------------------------------------------------
    # Read jobs

    with open(args.jobids_csv) as f:
        jobs = list(csv.DictReader(f))

    if not jobs:
        return

    # -------------------------------------------------------------------------
    # Collect all job metrics through one Flux proxy

    metrics = collect_job_metrics(
        args.instance_job_path,
        jobs,
    )

    # -------------------------------------------------------------------------
    # Combine original job information with collected metrics

    rows = []

    for job in jobs:

        row = dict(job)
        row.update(metrics[job["jobid"]])
        rows.append(row)

    # -------------------------------------------------------------------------
    # Write output

    write_header = (
        not args.output_csv.exists()
        or args.output_csv.stat().st_size == 0
    )

    with open(args.output_csv, "a", newline="") as f:

        writer = csv.DictWriter(
            f,
            fieldnames=rows[0].keys(),
        )

        if write_header:
            writer.writeheader()

        writer.writerows(rows)


if __name__ == "__main__":
    main()