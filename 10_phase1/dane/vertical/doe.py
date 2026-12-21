#!/usr/bin/env python3

# Here you set all the parameters for your experiments
# 1. It will genereat all possible combinations within an instance 
# 2. It will generate all possible combinations across all instances.
# Rules:
    # 1. Every level (also root) can be configured
    # 2. Every level but root can receive workloads.
    # 3. A level can be configured, but no workload can be submitted at that level.
    # 4. If a level is not configured {}, it will be skipped.
    # 5. If a level is configured, but any parent level is not configured, an error will be raised.

# --------------------------------------------------
# Hierarchy and instances
# hierarchy
    # none, only a parant
    # vertical, parent child, grand child...
    # horizontal, n_instance siblings at the same level
hierarchy = 'vertical'
# instancse
n_instances = 3
if hierarchy == 'none':
    n_instances = 1

scheduler = {
    'match_policy': ['first', 'low'],  
    'queue_policy': ['fcfs', 'hybrid'],
    # 'match_policy': ['first'],   
    # 'queue_policy': ['fcfs'],    
    'queue_depth': [32], # 32 is the default, but setting it shows it in the config
    'reservation_depth': [64], # 64 is the default, but setting it shows it in the config   
}

# job number per instance is set to have a similar number of 'waves' of jobs in the system for each hierarchy.
    # 140 per, 280 total. With 4 nodes, and 16 GPUs (as AMD has 4 logic ones), and jobs asking for 2 GPUs, we have 8 jobs running at a time, so 280/8 = 35 waves of jobs.
    # same for CPU system, 1000 per, 2000 total. With 112 cores and 4 nodes, each job asking for 8 cores, thats 56 jobs running at a time, so 2000/56 = 35 waves of jobs.
    # for GPU halo, it asks for even 4 GPU, so we reduced the number of jobs to 140 total.

# --------------------------------------------------
# Workloads
workload =  {
    'n_jobs': [640],  # jobs per instance, same for all instances
    'workload': ['sleep','kripke','amg2023','raja-perf%Polybench_GEMM%Base_OpenMP','raja-perf%Stream_TRIAD%Base_OpenMP','raja-perf%Comm_HALO_EXCHANGE%Base_OpenMP'],
    # 'workload': ['sleep'], 
    # Composition of the workload in terms of different job types and their proportions
        # SL: Small Problem, low resources, 
        # SH: Small Problem, high resources. 
        # LL: Large Problem, low resources. 
        # LH: Large Problem, high resources
    # the dominat shares how much of that class is dominant in the composition,
    # the other three are dsitributed equally: (100 - share) // 3)
    'composition': {
        'classes': ['SL', 'SH', 'LL', 'LH'],
        # 'classes': ['SL', 'SH'],
        'dominant_shares': [25,100],
        # 'dominant_shares': [70],
    },   
    'walltime_overestimation': [1.0]    
}

# For later, maybe change this and include submission = {}
# Then add submission to each instance submission_level_0 and so on

# --------------------------------------------------
# Instance 0 (root) parameter space: The default values
# Used by flux, this thing is fixed as working as the flux system instance
instance_0 = {
    'match_policy': ['first'],    
    'queue_policy': ['fcfs'],
    'queue_depth': [32], # 32 is the default, but setting it shows it in the config
    'reservation_depth': [64], # 64 is the default, but setting it shows it in the config   
}

# --------------------------------------------------
# Instance 1 parameter space: The parent (with or without submission)
instance_1 = {
    'parent_instance': ['instance_0'],
    'scheduler': scheduler,
}
if hierarchy != 'horizontal':
    instance_1['workload'] = workload

# --------------------------------------------------
# Instance 2-X parameter space: The children (either horizontal or vertical)
instance_2 = {}; instance_3 = {}; instance_4 = {}; instance_5 = {}

# manually set the instances, or use the loop below to generate them automatically
instance_2 = {
    'parent_instance': ['instance_1'],
    'scheduler': scheduler,
    'workload': workload,
}

instance_3 = {
    'parent_instance': ['instance_1'],
    'scheduler': scheduler,
    'workload': workload,
}

# if hierarchy != 'none':

#     last_instance = (
#         n_instances + 1
#         if hierarchy == 'horizontal'
#         else n_instances
#     )

#     for i in range(2, last_instance + 1):
#         globals()[f'instance_{i}'] = {
#             'parent_instance': [
#                 f'instance_{i - 1}'
#                 if hierarchy == 'vertical'
#                 else 'instance_1'
#             ],
#             'scheduler': scheduler,
#             'workload': workload,
#         }

# --------------------------------------------------
# Collect all instances
last_instance = (
    n_instances + 1
    if hierarchy == 'horizontal'
    else n_instances
)

levels = [
    globals()[f'instance_{i}']
    for i in range(last_instance + 1)
]