#!/usr/bin/env python3

import argparse
import csv
import json
import random
from pathlib import Path

CONSTANT_SEED = 42

# -----------------------------------------------------------------------------
def model_jobs(args: argparse.Namespace):

    jobs_file_path = args.modeled_jobs_file_path
    num_jobs = args.num_jobs
    composition = json.loads(args.composition)
    level = int(args.level)

    # Read arrival times.
    with open(jobs_file_path, newline='') as csvfile:
        reader = csv.DictReader(csvfile)
        rows = list(reader)

    if len(rows) != num_jobs:
        raise ValueError(
            f'Jobs file contains {len(rows)} jobs, '
            f'but {num_jobs} jobs were requested.'
        )

    # Create job classes according to composition.
    job_classes = []

    for job_class, percentage in composition:
        count = round(num_jobs * percentage / 100)
        job_classes.extend([job_class] * count)

    # Distribute remaining jobs across classes depending on instance level.
    remaining = num_jobs - len(job_classes)

    if remaining > 0:
        if level == 2:
            job_classes.extend(['LL', 'LH', 'SL', 'SH'][:remaining])
        elif level == 3:
            job_classes.extend(['SL', 'SH', 'LL', 'LH'][:remaining])

    if len(job_classes) != num_jobs:
        raise ValueError(
            f'Composition generated {len(job_classes)} jobs, '
            f'but {num_jobs} jobs were requested.'
        )

    # Randomize job order reproducibly.
    rng = random.Random(CONSTANT_SEED)
    rng.shuffle(job_classes)

    # Translate:
    #
    # SL -> A, L
    # SH -> A, H
    # LL -> C, L
    # LH -> C, H

    for row, job_class in zip(rows, job_classes):

        row['problem_class'] = (
            'A' if job_class[0] == 'S' else 'C'
        )

        row['resource_class'] = job_class[1]

        # determine the time limit for each job based on calibrated problem class and overestimation factor
        if row['problem_class'] == 'A':
            row['time_limit'] = str(int(10 * args.overestimation)) + 's'
        elif row['problem_class'] == 'B':
            row['time_limit'] = str(int(30 * args.overestimation)) + 's'
        else:
            row['time_limit'] = str(int(60 * args.overestimation)) + 's'

    # Rewrite same file.
    fieldnames = [
        'job_index',
        'arrival_time',
        'problem_class',
        'resource_class',
        'time_limit'
    ]

    with open(jobs_file_path, 'w', newline='') as csvfile:
        writer = csv.DictWriter(
            csvfile,
            fieldnames=fieldnames,
            lineterminator='\n',
        )

        writer.writeheader()
        writer.writerows(rows)


# -----------------------------------------------------------------------------
def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        '--modeled-jobs-file-path',
        type=Path,
        required=True,
    )

    parser.add_argument(
        '--num-jobs',
        type=int,
        required=True,
    )

    parser.add_argument(
        '--composition',
        type=str,
        required=True,
    )

    parser.add_argument(
        '--overestimation',
        type=float,
        required=True,
    )

    parser.add_argument(
        '--level',
        type=str,
        required=True,
    )

    args = parser.parse_args()

    model_jobs(args)


# -----------------------------------------------------------------------------
if __name__ == '__main__':
    main()