#!/usr/bin/env python3

# Script to generate the configuration of all experiments
import itertools
from pathlib import Path
import pandas as pd
import json
import hashlib

from importlib.util import spec_from_file_location, module_from_spec

# --------------------------------------------------
# Arguments
import argparse

parser = argparse.ArgumentParser()
parser.add_argument('experiment_root')
parser.add_argument('computing_cluster')
parser.add_argument('experiment')
args = parser.parse_args()

experiment_root = args.experiment_root
computing_cluster = args.computing_cluster
experiment = args.experiment

experiment_dir = Path(experiment_root) / computing_cluster / experiment

# --------------------------------------------------
# Output files
experiment_table_file = experiment_dir / 'experiments_table.csv'
overview_file = Path(experiment_root) / computing_cluster / 'experiments_overview.csv'

# --------------------------------------------------
# Source system file
doe_system_file = Path(experiment_root) / computing_cluster / 'doe_system.py'
spec = spec_from_file_location('doe_system', doe_system_file)
module = module_from_spec(spec)
spec.loader.exec_module(module)

system = module.system
repetitions = module.repetitions
enforce_identical_sched_configs = False
# Optionally enforce identical scheduler depths across all instances
if hasattr(module, 'enforce_identical_sched_configs'):
    enforce_identical_sched_configs = module.enforce_identical_sched_configs

# reference nodes in sweep experiments. Used to scale #jobs in node scaling experiments
reference_nodes = 4

# --------------------------------------------------
# Source the factors file
doe_file = experiment_dir / 'doe.py'
spec = spec_from_file_location('doe', doe_file)
module = module_from_spec(spec)
spec.loader.exec_module(module)

# --------------------------------------------------
# Access the factors
levels = module.levels

# --------------------------------------------------
# Generate the Cartesian product within each instance
instances = []
seen_empty = False

for level, instance in enumerate(levels):

    # If no parameters are specified for this level, mark it as empty
    if not instance:
        seen_empty = True
        continue

    # If an instance is configured after an empty instance --> Error
    elif seen_empty:
        raise ValueError(
            f"Level {level} is configured, but a parent level is missing."
        )

    # --------------------------------------------------
    # Root instance has no nested scheduler/workload
    if level == 0:

        keys = list(instance.keys())

        configs = [
            dict(zip(keys, values))
            for values in itertools.product(*instance.values())
        ]

    # --------------------------------------------------
    # All other instances
    else:

        # Parent instance
        parent_instances = instance.get('parent_instance', [None])

        # Scheduler parameter space
        scheduler = instance.get('scheduler', {})
        scheduler_keys = list(scheduler.keys())

        scheduler_configs = [
            dict(zip(scheduler_keys, values))
            for values in itertools.product(*scheduler.values())
        ]

        # No scheduler parameters specified
        if not scheduler_configs:
            scheduler_configs = [{}]

        # Workload parameter space
        workload = instance.get('workload', {})

        # Create composition spec and write it to the workload
        # balanced
            # [('SL', 25), ('SH', 25), ('LL', 25), ('LH', 25)],
        # single class
        # [('SL', 0), ('SH', 0), ('LL', 0), ('LH', 100)], 
        # dominant classes      
            # [('SL', 10), ('SH', 70), ('LL', 10), ('LH', 10)], 
        all_classes = ['SL', 'SH', 'LL', 'LH']
        composition_spec = workload.get('composition')

        if composition_spec:

            dominant_classes = composition_spec['classes']
            dominant_shares = composition_spec['dominant_shares']

            compositions = []

            for dominant_share in dominant_shares:

                # Balanced composition only once
                if dominant_share == 25:
                    compositions.append([
                        (job_class, 25)
                        for job_class in all_classes
                    ])
                    continue

                other_share = (100 - dominant_share) // (len(all_classes) - 1)
                # in case not evenly divisible, adjust the dominant class to absorb the remainder
                dominant_share = 100 - other_share * (len(all_classes) - 1)

                # Only generate requested dominant classes
                for dominant_class in dominant_classes:

                    composition = [
                        (
                            job_class,
                            dominant_share
                            if job_class == dominant_class
                            else other_share
                        )
                        for job_class in all_classes
                    ]

                    compositions.append(composition)

            workload = dict(workload)
            workload['composition'] = compositions              

        # Generate the Cartesian product of workload configurations
        workload_keys = list(workload.keys())

        workload_configs = [
            dict(zip(workload_keys, values))
            for values in itertools.product(*workload.values())
        ]

        # No workload on this instance
        if not workload_configs:
            workload_configs = [{}]

        # Reduce jobs for multi-node workloads to maintain comparable scheduling waves.
        for workload_config in workload_configs:
            workload = workload_config.get('workload', '')

            if (
                'amg2023' in workload
                or 'kripke' in workload
                or (
                    system['max_gpus_per_node'] > 0
                    and 'Comm_HALO_EXCHANGE' in workload
                )
            ):
                workload_config['n_jobs'] //= 2

        # --------------------------------------------------
        # Combine and flatten parent, scheduler, and workload
        configs = []

        for parent_instance, scheduler_config, workload_config in itertools.product(
            parent_instances,
            scheduler_configs,
            workload_configs
        ):

            config = {
                'parent_instance': parent_instance,
                **scheduler_config,
                **workload_config,
            }

            configs.append(config)

    instances.append(configs)

# --------------------------------------------------
# Generate experiments: Cartesian product across instances
rows = []

for assignment in itertools.product(*instances):

    # --------------------------------------------------
    # Enforce restrictions

    # For now, all instances receiving workloads must use
    # the same workload and workload composition.
    valid = True

    same_across_instances = [
        'workload',
        'composition',
    ]

    for parameter in same_across_instances:

        values = [
            cfg[parameter]
            for cfg in assignment
            if parameter in cfg
        ]

        # composition is a list and therefore cannot be checked with set()
        if values and any(value != values[0] for value in values[1:]):
            valid = False
            break

    if not valid:
        continue

    # --------------------------------------------------
    # Sibling instances must have identical scheduler configurations
    for i, instance in enumerate(assignment):
        parent = instance.get('parent_instance')

        if parent is None:
            continue

        for sibling in assignment[i + 1:]:
            if sibling.get('parent_instance') == parent:
                if (
                    instance['match_policy'] != sibling['match_policy']
                    or instance['queue_policy'] != sibling['queue_policy']
                    or instance['queue_depth'] != sibling['queue_depth']
                    or instance['reservation_depth'] != sibling['reservation_depth']
                ):
                    valid = False
                    break

        if not valid:
            break

    # --------------------------------------------------
    # Optionally enforce identical scheduler depths across all instances
    if valid and enforce_identical_sched_configs:
        sched_configs = {
            (
                instance['match_policy'],
                instance['queue_policy'],
                instance['queue_depth'],
                instance['reservation_depth'],
            )
            for instance in assignment
            if instance.get('parent_instance') is not None
        }

        if len(sched_configs) > 1:
            valid = False

    if not valid:
        continue
    # if not, this is a combinatorial explosion with: 4 scheduler configs, 27 workload congigs, and 5 repetitions
    # k is the number of instances to confiugre:
        # none (k=1): root -- parent
        # vertical (k=2): root -- parent -- child1 (both do work)
        # horizontal (k=3): root -- parent -- child1 -- child2 (parent does no work, children do work)
        # --> all childrenhave the same
    # N = 4**k * 27 * 5

    # --------------------------------------------------
    # Sleep workload only with 100% or 25% shares
    if any(
        cfg.get('workload') == 'sleep'
        and not any(share in (100, 25) for _, share in cfg['composition'])
        for cfg in assignment
    ):
        continue

    # --------------------------------------------------
    # Nodes
    # System sizes and repetitions
    sys_nodes_list = system['sys_nodes']

    # Maintain backward compatibility with scalar values
    if not isinstance(sys_nodes_list, list):
        sys_nodes_list = [sys_nodes_list]

    for sys_nodes in sys_nodes_list:
        # Repetitions
        for rep in range(1, repetitions + 1):

            # --------------------------------------------------
            # Adapt time limit based on problem classes in composition
            experiment_system = dict(system)
            # change sys nodes
            experiment_system['sys_nodes'] = sys_nodes

            composition = next(
                cfg['composition']
                for cfg in assignment
                if 'composition' in cfg
            )

            # L* classes use problem class C.
            # If any L* jobs are present, allow 10 minutes.
            has_large_problem = any(
                job_class.startswith('L') and percentage > 0
                for job_class, percentage in composition
            )

            # Increase experiment time if it has large problems, otherwise use the default time limit.
            # ≠ each jobs time limit which is set in timed_submit.py
            if has_large_problem:
                experiment_system['slurm_time_limit'] = system['slurm_time_limit_long']
                experiment_system['flux_time_limit'] = system['flux_time_limit_long']

            # Combined everything
            config = {
                'system': experiment_system,
                'config': {
                    'flux_hierarchy': {
                        'hierarchy': module.hierarchy,
                        'n_instances': module.n_instances,
                    },                
                    'instance_level': {}
                }
            }

            for level, cfg in enumerate(assignment):

                # scale number of jobs (n_jobs) in for all instance_level in cfg based on the number of system nodes
                # to maintain a similar number of scheduling waves across experiments
                if 'n_jobs' in cfg:
                    cfg = dict(cfg)
                    cfg['n_jobs'] = int(cfg['n_jobs'] * sys_nodes / reference_nodes)

                config['config']['instance_level'][str(level)] = cfg

            # --------------------------------------------------
            # Generate hash
            # Use only the experiment configuration, number of system nodes,
            # and CPU affinity. Other system parameters do not distinguish
            # experiments within the same system/experiment directory.
            hash_config = {
                'config': config['config'],
                'sys_nodes': sys_nodes,
                'cpu_affinity': system['cpu_affinity'],
            }

            hash_string = json.dumps(hash_config, sort_keys=True)
            hash_value = hashlib.sha1(hash_string.encode()).hexdigest()[:10]

            rows.append({
                'hash': hash_value,
                'config': json.dumps(config, sort_keys=True),
                'rep': rep,
                'experiment_subdir': f'{computing_cluster}/{experiment}',
            })

# --------------------------------------------------
# DataFrame
df = pd.DataFrame(rows)

# --------------------------------------------------
# Export
df.to_csv(experiment_table_file, index=False)

# --------------------------------------------------
# Write the number of experiments into the overview CSV
n_experiments = len(df)

try:
    overview = pd.read_csv(overview_file)
except FileNotFoundError:
    overview = pd.DataFrame(
        columns=['computing_cluster', 'experiment', 'n_experiments']
    )

# Replace existing entry or append a new one
overview = overview[overview['experiment'] != experiment]

overview.loc[len(overview)] = {
    'computing_cluster': computing_cluster,
    'experiment': experiment,
    'n_experiments': n_experiments,
}

overview.to_csv(overview_file, index=False)