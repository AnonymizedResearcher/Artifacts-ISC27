#!/usr/bin/env python3

# Script that models arrival times for a workload and generates a CSV file with the arrival times.
# for now its a simple linear model

import argparse
from pathlib import Path
import csv
import random

CONSTANT_SEED = 42

#-------------------------------------------------------------------------------
def model_arrival_times(args: argparse.Namespace):
    """
    Model arrival times for a workload and generate a CSV file with the arrival times.
    Using a poisson process for modeling arrival times.
    """

    out_file_path = args.modeled_jobs_file_path
    num_jobs = args.num_jobs
    model_time = args.model_time

    arrival_rate = num_jobs / model_time

    # mean of the poisson process with arrival rate lambda results in a mean inter-arrival time of 1/lambda.
    # 500 jobs, 60 seconds, arrival rate = 500/60 ≈ 8.33 jobs per second.
    # Inter-arrival time mean 0.12 seconds (1/8.33)
    rng = random.Random(CONSTANT_SEED)

    arrival_time = 0.0

    with open(out_file_path, 'w', newline='') as csvfile:
        writer = csv.writer(csvfile, lineterminator='\n')

        writer.writerow([
            'job_index',
            'arrival_time',
        ])

        for job_index in range(1, num_jobs + 1):
            writer.writerow([
                job_index,
                f'{arrival_time:.6f}',
            ])

            inter_arrival_time = rng.expovariate(arrival_rate)
            arrival_time += inter_arrival_time

#-------------------------------------------------------------------------------
def model_arrival_times_linear(args: argparse.Namespace):
    """Model arrival times for a workload using a linear model."""

    # For now, we will use a simple linear model for arrival times.
    # In the future, this can be replaced with a more sophisticated model.

    # Example: Generate arrival times for 10 jobs with a linear increase of 5 seconds between each job.
    out_file_path = args.modeled_jobs_file_path
    num_jobs = args.num_jobs
    base_time = args.model_time

    print(num_jobs, base_time)

    increment = base_time / num_jobs  # Simple linear increment

    with open(out_file_path, 'w', newline='') as csvfile:
        writer = csv.writer(csvfile, lineterminator='\n')
        for job_id in range(1, num_jobs + 1):
            arrival_time = (job_id - 1) * increment
            writer.writerow([job_id, f"{arrival_time:.6f}"])            


# -----------------------------------------------------------------------------
def main():

    parser = argparse.ArgumentParser()

    parser.add_argument('--modeled-jobs-file-path', type=Path, default=Path('arrivals.csv'))
    parser.add_argument('--num-jobs', type=int, default=1000)
    parser.add_argument('--model-time', type=int, default=60)
    # parser.add_argument('level', type=int)

    args = parser.parse_args()

    model_arrival_times(args)


# -----------------------------------------------------------------------------
if __name__ == '__main__':
    main()
