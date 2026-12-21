
#!/usr/bin/env python3

import argparse
import csv
import json
import subprocess
from pathlib import Path


# -----------------------------------------------------------------------------
# Helpers
def run(cmd):
    """Run a command and return stdout."""
    return subprocess.check_output(cmd, text=True)


def get_job_info(jobid, field, parent_path=None):
    """Get a Flux job information field from its parent instance."""

    cmd = ['flux', 'job', 'info', jobid, field]

    if parent_path is not None:
        cmd = ['flux', 'proxy', parent_path] + cmd

    return run(cmd)


def parse_eventlog(eventlog):
    """Parse a Flux eventlog into metrics."""

    events = [
        json.loads(line)
        for line in eventlog.splitlines()
        if line.strip()
    ]

    times = {}
    exit_status = None

    for event in events:

        times[event['name']] = event['timestamp']

        if event['name'] == 'finish':
            exit_status = event['context']['status']

    return {
        'submit_time': times.get('submit'),
        'alloc_time': times.get('alloc'),
        'start_time': times.get('start'),
        'finish_time': times.get('finish'),
        'clean_time': times.get('clean'),
        'exit_status': exit_status,
    }

# -----------------------------------------------------------------------------
def collect_instance_job_metrics(jobid, parent_path=None):
    """Collect metrics, requested resources, and allocated resources."""

    # Collect Flux job information
    jobspec = json.loads(get_job_info(jobid, 'jobspec', parent_path))
    eventlog = get_job_info(jobid, 'eventlog', parent_path)
    allocation = json.loads(get_job_info(jobid, 'R', parent_path))

    metrics = parse_eventlog(eventlog)

    # -------------------------------------------------------------------------
    # Requested time
    requested_time = (
        jobspec['attributes']['system'].get('duration')
    )

    # -------------------------------------------------------------------------
    # Requested resources
    resources = jobspec['resources'][0]

    if resources['type'] == 'node':
        requested_nodes = resources['count']
        resources = resources['with'][0]
    else:
        requested_nodes = 1

    requested_slots = resources['count']

    requested_cores_per_slot = next(
        (
            r['count']
            for r in resources['with']
            if r['type'] == 'core'
        ),
        0,
    )

    requested_gpus_per_slot = next(
        (
            r['count']
            for r in resources['with']
            if r['type'] == 'gpu'
        ),
        0,
    )

    # -------------------------------------------------------------------------
    # Allocated resources
    execution = allocation.get('execution', {})

    nodelist = execution.get('nodelist', 'NA')

    cores = [
        {
            'rank': entry['rank'],
            'cores': entry['children'].get('core', ''),
        }
        for entry in execution.get('R_lite', [])
    ]

    gpus = [
        {
            'rank': entry['rank'],
            'gpus': entry['children'].get('gpu', ''),
        }
        for entry in execution.get('R_lite', [])
        if 'gpu' in entry['children']
    ]

    # -------------------------------------------------------------------------
    # CPU affinity option from the jobspec
    cpu_affinity = (
        jobspec
        .get('attributes', {})
        .get('system', {})
        .get('shell', {})
        .get('options', {})
        .get('cpu-affinity', 'NA')
    )

    # -------------------------------------------------------------------------
    # Combine metrics
    metrics.update({
        'requested_time': requested_time,
        'requested_nodes': requested_nodes,
        'requested_slots_per_node': requested_slots,
        'requested_cores_per_slot': requested_cores_per_slot,
        'requested_gpus_per_slot': requested_gpus_per_slot,
        'allocated_nodes': nodelist,
        'allocated_cores': json.dumps(cores),
        'allocated_gpus': json.dumps(gpus),
        'cpu_affinity': cpu_affinity,
    })

    return metrics


# -----------------------------------------------------------------------------
def collect_instance_metrics(hierarchy_file, level, output_file):

    hierarchy = json.loads(hierarchy_file.read_text())

    rows = []

    print(f'Collecting metrics for instance level {level}')

    instance = hierarchy['instance_level'][str(level)]
    parent_level = instance['parent_instance'].removeprefix('instance_')
    parent = hierarchy['instance_level'][parent_level]

    parent_path = (
        parent['job_instance_path']
        if parent.get('job_instance_path')
        else None
    )

    row = {}

    row['instance_level'] = level

    # Keep hierarchy information
    row.update(instance)

    # Collect Flux metrics
    row.update(
        collect_instance_job_metrics(
            instance['job_instance_id'],
            parent_path,
        )
    )

    # add core mapping which is collected in collect_instance_core_mapping.py and stored in a json file
    mapping_file = output_file.parent / 'system' / f'L{level}_core_mapping.json'

    with open(mapping_file) as f:
        row['core_mapping'] = json.dumps(json.load(f))    

    rows.append(row)

    if rows:

        file_exists = (
            output_file.exists()
            and output_file.stat().st_size > 0
        )

        with open(output_file, 'a', newline='') as f:

            writer = csv.DictWriter(
                f,
                fieldnames=rows[0].keys(),
            )

            if not file_exists:
                writer.writeheader()

            writer.writerows(rows)


# -----------------------------------------------------------------------------
def main():

    parser = argparse.ArgumentParser()

    parser.add_argument('hierarchy_json', type=Path)
    parser.add_argument('output_csv', type=Path)
    parser.add_argument('level', type=int)

    args = parser.parse_args()

    collect_instance_metrics(
        args.hierarchy_json,
        args.level,
        args.output_csv,
    )


# -----------------------------------------------------------------------------
if __name__ == '__main__':
    main()
