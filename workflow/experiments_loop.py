#!/usr/bin/env python3

from pathlib import Path
import pandas as pd
import shutil
import json
import subprocess
import argparse


# -----------------------------------------------------------------------------
# Arguments
parser = argparse.ArgumentParser()
parser.add_argument('experiment_root')
parser.add_argument('vast_root')
parser.add_argument('computing_cluster')
parser.add_argument('workflow_path')
args = parser.parse_args()

experiment_root = args.experiment_root
vast_root = args.vast_root
computing_cluster = args.computing_cluster
workflow_path = args.workflow_path

experiment_dir = Path(experiment_root) / computing_cluster

# keep track
submitted = 0
overall_submitted = 0
skipped = 0

# -----------------------------------------------------------------------------
# Table with experiment sets
overview = pd.read_csv(
    experiment_dir / 'experiments_overview.csv'
)

# -----------------------------------------------------------------------------
# Iterate over the experiment sets
for _, experiment in overview.iterrows():

    # Folder names
    experiment_type = experiment['experiment']
    computing_cluster = experiment['computing_cluster']

    table_file = (
        Path(experiment_root)
        / computing_cluster
        / experiment_type
        / 'experiments_table.csv'
    )

    # Read the experiments table
    table = pd.read_csv(table_file)

    # -------------------------------------------------------------------------
    # Iterate over each experiment, one per row
    for _, row in table.iterrows():

        hash_ = row['hash']
        rep = row['rep']
        experiment_subdir = row['experiment_subdir']

        experiment_dir = (
            Path(vast_root)
            / experiment_subdir
            / f'{hash_}_{rep}'
        )

        success_file = experiment_dir / 'finished.log'

        # Already completed?
        if success_file.exists():
            skipped += 1
            continue

        # ---------------------------------------------------------------------
        # Create the experiment directory
        shutil.rmtree(
            experiment_dir,
            ignore_errors=True
        )

        experiment_dir.mkdir(
            parents=True,
            exist_ok=True
        )

        # ---------------------------------------------------------------------
        # Configuration files
        config_file = experiment_dir / '_config.json'
        system_resources_file = experiment_dir / '_system_resources.json'
        agg_resource_file = experiment_dir / '_agg_instance_resources.json'

        # ---------------------------------------------------------------------
        # Read the configuration column
        cfg = json.loads(
            row['config']
        )

        # ---------------------------------------------------------------------
        # Write the experiment configuration
        with open(config_file, 'w') as f:
            json.dump(
                cfg.get('config'),
                f,
                indent=4
            )

        # ---------------------------------------------------------------------
        # Write the system resources
        with open(system_resources_file, 'w') as f:
            json.dump(
                cfg.get('system'),
                f,
                indent=4
            )

        # -----------------------------------------------------------------------------
        # Create the aggregated instance resources for flux alloc
        # Flux alloc expresses resources as number of slots × resources per slot.
        # The default slot size is 1 core; --nodes distributes the requested slots
        # across the specified number of nodes.
        # https://flux-framework.readthedocs.io/projects/flux-core/en/latest/man1/flux-alloc.html

        hierarchy = cfg['config']['flux_hierarchy']['hierarchy']
        n_instances = cfg['config']['flux_hierarchy']['n_instances']

        system_nodes = cfg['system']['sys_nodes']
        max_cores_per_node = cfg['system']['max_cores_per_node']
        max_gpus_per_node = cfg['system']['max_gpus_per_node']

        # -----------------------------------------------------------------------------
        # Define the Flux allocation slot
        #
        # CPU system:
        #   1 slot = 1 core
        #
        # GPU system:
        #   1 slot = 1 GPU
        if max_gpus_per_node > 0:

            total_slots = max_gpus_per_node * system_nodes

            instance_cores_per_slot = (
                max_cores_per_node // max_gpus_per_node
            )
            instance_gpus_per_slot = 1

        else:

            total_slots = max_cores_per_node * system_nodes

            instance_cores_per_slot = 1
            instance_gpus_per_slot = 0


        # Equal resource share for each workload-submitting instance
        assert total_slots % n_instances == 0
        instance_slots = total_slots // n_instances


        agg_resources = {
            'instance_level': {
                '0': {
                    'instance_nodes': system_nodes
                }
            }
        }

        # -----------------------------------------------------------------------------
        # Determin the reources for each instance in the hierarchy
            # Level one gets all as it is the parent
            # Then each instance splits its resources among its kids and itself if it is processing jobs as well
        config = cfg['config']
        
        # Instance 1 receives all resources
        agg_resources['instance_level']['1'] = {
            'instance_nodes': system_nodes,
            'instance_cores_per_slot': instance_cores_per_slot,
            'instance_gpus_per_slot': instance_gpus_per_slot,
            'instance_slots': total_slots
        }

        # Allocate resources top-down
        for instance_id in range(1, len(config['instance_level'])):

            instance = config['instance_level'][str(instance_id)]

            # Find direct children
            children = [
                child_id
                for child_id, child in config['instance_level'].items()
                if child.get('parent_instance') == f'instance_{instance_id}'
            ]

            if not children:
                continue

            # Include parent share if it submits workloads
            shares = len(children) + int(instance.get('n_jobs', 0) > 0)

            parent_slots = agg_resources['instance_level'][str(instance_id)]['instance_slots']

            if parent_slots % shares != 0:
                raise ValueError(
                    f"Cannot divide {parent_slots} slots into {shares} equal shares"
                )

            instance_slots = parent_slots // shares

            # Assign equal resources to each child
            for child_id in children:

                agg_resources['instance_level'][child_id] = {
                    'instance_nodes': system_nodes,
                    'instance_cores_per_slot': instance_cores_per_slot,
                    'instance_gpus_per_slot': instance_gpus_per_slot,
                    'instance_slots': instance_slots
                }

        # # -----------------------------------------------------------------------------
        # # No hierarchy
        # # The single workload instance receives all resources.
        # if hierarchy == 'none':

        #     agg_resources['instance_level']['1'] = {
        #         'instance_nodes': system_nodes,
        #         'instance_cores_per_slot': instance_cores_per_slot,
        #         'instance_gpus_per_slot': instance_gpus_per_slot,
        #         'instance_slots': total_slots
        #     }

        # # -----------------------------------------------------------------------------
        # # Vertical hierarchy
        # # Every workload-submitting instance owns one equal share.
        # # Starting at the bottom, each parent additionally needs the resources
        # # required by its child.
        # elif hierarchy == 'vertical':

        #     for instance_id in range(1, n_instances + 1):

        #         # Number of resource shares required at this point in the hierarchy
        #         shares = n_instances - instance_id + 1

        #         agg_resources['instance_level'][str(instance_id)] = {
        #             'instance_nodes': system_nodes,
        #             'instance_cores_per_slot': instance_cores_per_slot,
        #             'instance_gpus_per_slot': instance_gpus_per_slot,
        #             'instance_slots': instance_slots * shares
        #         }

        # # -----------------------------------------------------------------------------
        # # Horizontal hierarchy
        # # Instance 1 is scheduler-only and contains all child allocations.
        # # Each child receives one equal resource share.
        # elif hierarchy == 'horizontal':

        #     # Scheduler-only parent
        #     agg_resources['instance_level']['1'] = {
        #         'instance_nodes': system_nodes,
        #         'instance_cores_per_slot': instance_cores_per_slot,
        #         'instance_gpus_per_slot': instance_gpus_per_slot,
        #         'instance_slots': total_slots
        #     }

        #     # Workload-submitting children
        #     for instance_id in range(2, n_instances + 2):

        #         agg_resources['instance_level'][str(instance_id)] = {
        #             'instance_nodes': system_nodes,
        #             'instance_cores_per_slot': instance_cores_per_slot,
        #             'instance_gpus_per_slot': instance_gpus_per_slot,
        #             'instance_slots': instance_slots
        #         }

        # else:
        #     raise ValueError(
        #         f"Unknown hierarchy: {hierarchy}"
        #     )

        # ---------------------------------------------------------------------
        # Sort instances before writing
        agg_resources['instance_level'] = dict(
            sorted(
                agg_resources['instance_level'].items(),
                key=lambda item: int(item[0])
            )
        )

        # ---------------------------------------------------------------------
        # Write aggregated instance resources
        with open(agg_resource_file, 'w') as f:
            json.dump(
                agg_resources,
                f,
                indent=4
            )

        # ---------------------------------------------------------------------
        # Call the experiment submission script
        #
        # It cannot be checked whether the return value is 0 or 1 for a
        # successful experiment, because submission to Slurm/Flux may itself
        # be successful while the experiment later fails.
        subprocess.run(
            [
                str(
                    Path(workflow_path)
                    / 'submit_experiment.sh'
                ),
                str(experiment_dir),
                str(hash_)
            ],
        )
        submitted += 1

        # # for test runs a break
        # if submitted >= 1:
        #     overall_submitted += submitted
        #     submitted = 0
        #     break


print(
    f'Experiment loop done: '
    f'Submitted: {max(overall_submitted, submitted)}, '
    f'Skipped: {skipped}, '
    f'Total: {submitted + skipped}'
)