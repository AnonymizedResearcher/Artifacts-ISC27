#!/usr/bin/env python3

# -----------------------------------------------------------------------------
# Concrete job resource mappings for Dane.
#
# Structure:
#   workload -> kernel -> resource_class -> resource request
#
# problem_class (A/C) is intentionally not part of this mapping. It is passed
# to the workload script and determines the workload-specific problem size.

JOB_MAPPINGS = {
    'sleep': {
        'L': {
            'nodes': 1,
            'ntasks_per_node': 1,
            'cores_per_task': 2,
            'gpus_per_task': 0,
        },
        'H': {
            'nodes': 1,         
            'ntasks_per_node': 1,
            'cores_per_task': 6,
            'gpus_per_task': 0,
        },
    },
    'raja-perf': {
        'Polybench_GEMM': {
            'L': {
                'nodes': 1,
                'ntasks_per_node': 1,
                'cores_per_task': 2,
                'gpus_per_task': 0,
            },
            'H': {
                'nodes': 1,
                'ntasks_per_node': 1,
                'cores_per_task': 6,
                'gpus_per_task': 0,
            },
        },
        'Stream_TRIAD': {
            'L': {
                'nodes': 1,
                'ntasks_per_node': 1,
                'cores_per_task': 2,
                'gpus_per_task': 0,
            },
            'H': {
                'nodes': 1,
                'ntasks_per_node': 1,
                'cores_per_task': 6,
                'gpus_per_task': 0,
            },
        },
        'Comm_HALO_EXCHANGE': {
            'L': {
                'nodes': 1,
                'ntasks_per_node': 2,
                'cores_per_task': 1,
                'gpus_per_task': 0,
            },
            'H': {
                'nodes': 2,
                'ntasks_per_node': 3,
                'cores_per_task': 1,
                'gpus_per_task': 0,
            },
        },
    },
    'amg2023': {
        'L': {
            'nodes': 2,
            'ntasks_per_node': 1,
            'cores_per_task': 2,
            'gpus_per_task': 0,
        },
        'H': {
            'nodes': 2,
            'ntasks_per_node': 3,
            'cores_per_task': 2,
            'gpus_per_task': 0,
        },
    },
    'kripke': {
        'L': {
            'nodes': 2,
            'ntasks_per_node': 1,
            'cores_per_task': 2,
            'gpus_per_task': 0,
        },
        'H': {
            'nodes': 2,
            'ntasks_per_node': 3,
            'cores_per_task': 2,
            'gpus_per_task': 0,
        },
    },    
}