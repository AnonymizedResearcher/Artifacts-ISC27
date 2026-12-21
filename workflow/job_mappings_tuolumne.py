#!/usr/bin/env python3

# -----------------------------------------------------------------------------
# Concrete job resource mappings for Tuolumne in CPX mode.
#
# Per node: 96 physical CPU cores and 24 logical GPUs.
# Each MPI rank requests 4 CPU cores and 1 logical GPU.
# H requests three times the total CPU cores and GPUs of L.
#
# Structure:
#   workload -> resource_class -> resource request
# or:
#   workload -> kernel -> resource_class -> resource request
#
# problem_class (A/C) is intentionally not part of this mapping.
# It determines the problem size in the workload script.

JOB_MAPPINGS = {
    'sleep': {
        'L': {
            'nodes': 1,
            'ntasks_per_node': 1,
            'cores_per_task': 4,
            'gpus_per_task': 1,
        },
        'H': {
            'nodes': 1,
            'ntasks_per_node': 3,
            'cores_per_task': 4,
            'gpus_per_task': 1,
        },
    },
    'raja-perf': {
        'Polybench_GEMM': {
            'L': {
                'nodes': 1,
                'ntasks_per_node': 1,
                'cores_per_task': 4,
                'gpus_per_task': 1,
            },
            'H': {
                'nodes': 1,
                'ntasks_per_node': 3,
                'cores_per_task': 4,
                'gpus_per_task': 1,
            },
        },
        'Stream_TRIAD': {
            'L': {
                'nodes': 1,
                'ntasks_per_node': 1,
                'cores_per_task': 4,
                'gpus_per_task': 1,
            },
            'H': {
                'nodes': 1,
                'ntasks_per_node': 3,
                'cores_per_task': 4,
                'gpus_per_task': 1,
            },
        },
        'Comm_HALO_EXCHANGE': {
            'L': {
                'nodes': 1,
                'ntasks_per_node': 2,
                'cores_per_task': 4,
                'gpus_per_task': 1,
            },
            'H': {
                'nodes': 2,
                'ntasks_per_node': 3,
                'cores_per_task': 4,
                'gpus_per_task': 1,
            },
        },
    },
    'kripke': {
        'L': {
            'nodes': 2,
            'ntasks_per_node': 1,
            'cores_per_task': 4,
            'gpus_per_task': 1,
        },
        'H': {
            'nodes': 2,
            'ntasks_per_node': 3,
            'cores_per_task': 4,
            'gpus_per_task': 1,
        },
    },
    'amg2023': {
        'L': {
            'nodes': 2,
            'ntasks_per_node': 1,
            'cores_per_task': 4,
            'gpus_per_task': 1,
        },
        'H': {
            'nodes': 2,
            'ntasks_per_node': 3,
            'cores_per_task': 4,
            'gpus_per_task': 1,
        },
    },
}