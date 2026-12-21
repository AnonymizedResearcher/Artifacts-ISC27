#!/usr/bin/env python3

# --------------------------------------------------
# Hardware for this experiment, i.e., for all jobs on all hierarchy levels
system = {
    'queue': 'pbatch',
    'slurm_time_limit': '00:10:00',  
    'flux_time_limit': '10m',  # on a flux managed system something like 0.5h=30m=1800s
    'slurm_time_limit_long': '00:30:00',
    'flux_time_limit_long': '30m',  # on a flux managed system something like 0.5h=30m=1800s
    'sys_nodes': 4,
    'max_cores_per_node': 108,
    'max_gpus_per_node': 0,
    'cpu_affinity': True,    
    'thread_hint': 'nomultithread',  # multithread option for slurm    
}

# --------------------------------------------------
# Repetitions
repetitions = 5

# Optionally enforce identical scheduler depths across all instances
# used for queue- and reservation depth experiments
# as otherewise the combinarotrial explosion is to large to handle
enforce_identical_sched_configs = True