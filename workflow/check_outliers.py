#!/usr/bin/env python3

from pathlib import Path
import json
import shutil
import sys

import numpy as np
import pandas as pd

import argparse

parser = argparse.ArgumentParser(
    description='Detect outlier experiment repetitions.'
)

parser.add_argument(
    '--delete',
    action='store_true', # makes False the default
    help='Delete experiment directories detected as outliers.',
)

args = parser.parse_args()
# Set to False first if you only want to inspect what would be deleted
delete_outliers = args.delete

result_path = Path('/p/vast1/krummenacher1')
output_path = Path('/g/g92/krummenacher1/llnl/01_PMBS')
experiment_type = '01_PMBS'

systems = [
    'dane',
    'tuolumne',
]

exp_types = [
    'SO_P',
    'SO_C',
    'SO_M',
    'SW_P',
    'SW_C',
    'SW_M',
]

metric = 'L1_instance_total_time'

# Modified Z-score threshold based on MAD
outlier_threshold = 3.5
relative_threshold = 0.10

# Do not try to detect outliers with too few repetitions
min_repetitions = 5

def detect_outliers(
    values,
    z_threshold=3.5,
    relative_threshold=0.10,
):
    values = np.asarray(values, dtype=float)

    median = np.median(values)
    deviations = np.abs(values - median)
    mad = np.median(deviations)

    if mad == 0:
        return np.zeros(len(values), dtype=bool)

    modified_z = (
        0.6745 * (values - median) / mad
    )

    relative_deviation = (
        np.abs(values - median) / abs(median)
    )

    return (
        (np.abs(modified_z) > z_threshold) &
        (relative_deviation > relative_threshold)
    )


res_path = result_path / experiment_type

rows = []

for system in systems:
    for exp_type in exp_types:

        experiment_dir = res_path / system / exp_type

        if not experiment_dir.exists():
            continue

        experiment_folders = sorted(
            path
            for path in experiment_dir.iterdir()
            if path.is_dir()
        )

        for experiment_folder in experiment_folders:

            # Only inspect successfully completed experiments
            if not (experiment_folder / 'finished.log').exists():
                continue

            hash_, rep = experiment_folder.name.rsplit('_', 1)

            config_file = experiment_folder / '_config.json'
            instance_file = experiment_folder / 'metrics_instance.csv'

            if not config_file.exists():
                continue

            if not instance_file.exists():
                continue

            with open(config_file) as f:
                config = json.load(f)

            instance_df = pd.read_csv(instance_file)

            # L1 is the parent Flux instance and defines
            # the lifetime of the experiment
            level_instance = instance_df[
                instance_df['instance_level'] == 1
            ]

            if len(level_instance) != 1:
                print(
                    f'SKIP: expected one L1 instance, '
                    f'found {len(level_instance)}: '
                    f'{experiment_folder}'
                )
                continue

            level_instance = level_instance.iloc[0]

            total_time = (
                level_instance['clean_time']
                - level_instance['submit_time']
            )

            rows.append({
                'system': system,
                'exp_type': exp_type,
                'hash': hash_,
                'rep': int(rep),
                metric: total_time,
                'experiment_folder': experiment_folder,
            })


data_df = pd.DataFrame(rows)

if data_df.empty:
    print('No completed experiments found.')
    raise SystemExit(0)


outlier_rows = []

for (system, exp_type, hash_), group in data_df.groupby(
    ['system', 'exp_type', 'hash']
):

    if len(group) < min_repetitions:
        continue

    values = group[metric].to_numpy()

    outliers = detect_outliers(
        values,
        z_threshold=outlier_threshold,
        relative_threshold=relative_threshold
    )

    if not outliers.any():
        continue

    median = np.median(values)
    mad = np.median(np.abs(values - median))

    flagged = group.loc[outliers].copy()

    flagged['group_median'] = median
    flagged['group_mad'] = mad

    outlier_rows.append(flagged)


if not outlier_rows:
    print('No outliers detected.')
    raise SystemExit(0)


outliers_df = pd.concat(
    outlier_rows,
    ignore_index=True,
)

outliers_df = outliers_df.sort_values([
    'system',
    'exp_type',
    'hash',
    'rep',
])


# print()
# print('Detected outliers:')
# print()

# print(
#     outliers_df[
#         [
#             'system',
#             'exp_type',
#             'hash',
#             'rep',
#             metric,
#             'group_median',
#             'group_mad',
#         ]
#     ].to_string(index=False)
# )

print()
print(f'Number of outliers: {len(outliers_df)}')
print()


# Save report before deleting anything
report_path = output_path / 'outliers.csv'

outliers_df[
    [
        'system',
        'exp_type',
        'hash',
        'rep',
        metric,
        'group_median',
        'group_mad',
        'experiment_folder',
    ]
].to_csv(
    report_path,
    index=False,
)

print(f'Outlier report: {report_path}')


if delete_outliers:

    print()
    print('Deleting outlier experiment directories:')
    print()

    for _, row in outliers_df.iterrows():

        experiment_folder = Path(
            row['experiment_folder']
        )

        print(
            f'{row["system"]} '
            f'{row["exp_type"]} '
            f'{row["hash"]}_{row["rep"]}: '
            f'{row[metric]:.3f} s '
            f'(median {row["group_median"]:.3f} s)'
        )

        print(
            f'  rm -rf {experiment_folder}'
        )

        shutil.rmtree(
            experiment_folder
        )

    print()
    print(
        f'Deleted {len(outliers_df)} '
        f'outlier experiment directories.'
    )

else:

    print()
    print(
        'Dry run only: no experiment directories deleted.'
    )