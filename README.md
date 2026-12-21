# Artifacts

The following is a description of artifact for the paper "Investigating Job Scheduling Configurations in Flux Hierarchies" under review.

**Note 1**: For reproducibility, the file system paths in the scripts need to be adapted accordingly.

**Note 2**: The artifacts do not include experimental results. These must be reproduced by executing the experiments according to the instructions provided in this README.

## Table of Contents

- [*Content of the repository*](#content-of-the-repository)
  - [*Experiments*](#experiments)
  - [*Workflow*](#workflow)
  - [*Workloads*](#workloads)
- [*References*](#references)

## Content of the repository

### Experiments

- TABLE I gives an overview of the factorial design of the experiments:

![*Table I*](TableI.png)

- We conducted four sets of experiments:
  - **Set I: Scheduling configuration on Dane** Evaluation of scheduling configurations across benchmarks and workload compositions on [*Dane*](/10_phase1/dane) [*1*]  using four nodes, with identical child configurations and independently varying parent configurations.
  - **Set II: Scheduling configuration on Tuolumne** Same as Set I with reduce configuration space but on [*Tuolumne*](/10_phase1_gpu/tuolumne) [*2*].
  - **Set III: Queue and reservation depth analysis:** Evaluation of different queue and reservation depth combinations on [*Dane*](/11_phase2/dane) using four nodes and identical scheduling configurations across all instances.
  - **Set IV: Scalability study:** Weak scaling on [*Dane*](/12_phase3/dane) by proportionally increasing the number of nodes and workload jobs while keeping the number of Flux instances constant.

- For each experiment set, there are:
  - A [*`doe.py`*](/10_phase1/dane/horizontal/doe.py) file defining the factorial combinations for the scheduler, hierarchy, and workload configurations. There is one for each hierarchical setting (horizontal, vertical, and none).
  - A [*`doe_system.py`*](/10_phase1/dane/doe_system.py) file for the computing system and the resource and job management systems.
  - An [*`experiments_table.csv`*](/10_phase1/dane/horizontal/experiments_table.csv) file listing all executed experiment configurations for that specific experiment set and hierarchical setting (horizontal, vertical, and none).
  - An [*`experiments_overview.csv`*](/experiments/dane/experiments_overview.csv) file showing the number of experiments per hierarchical setting.
  - Summary files of success checks for entire experiments: [*`success_summary.txt`*](/10_phase1/dane/success_summary.txt/).
  - Summary files of success checks for individual jobs within an experiment: [*`failed_jobs.csv`*](/10_phase1/dane/failed_jobs.csv/).

It is noteworthy that the result folders are identified by a hash of the experiment configuration and its repetition number. The mapping of the hash to the experiment configuration is provided in the [*`experiments_table.csv`*](/10_phase1/dane/horizontal/experiments_table.csv) file.

### [*Workflow*](workflow)

- To execute the experiments, the [*`doe.py`*](/10_phase1/dane/horizontal/doe.py) and [*`doe_system.py`*](/10_phase1/dane/doe_system.py) files need to exist.

- If so, the script [*`run.sh`*](/workflow/run.sh) executes the specified experiments as shown in the visualization of the experimental pipeline.

<img src="pipeline.svg" alt="Experimental Pipeline" style="background-color: white;" width="100%">

- To be able to execute the workflow, the [*workloads*](/workloads/) need to have been built. See below for instructions.

- In addition, the paths in [*`paths.py`*](/workflow/paths.py) and [*`run.sh`*](/workflow/run.sh) need to be updated according to your environment. The pipeline is executed accordingly.

- Upon successful execution, each experiment will generate a `finished.txt` file. There are two scripts to check the success of the experiments:
  - [*`check_sweep_success.sh`*](/workflow/check_sweep_success.sh) checks for the existence of `finished.txt` files for all experiments.
  - [*`check_sweep_job_success.py`*](/workflow/check_sweep_job_success.py) checks each and every individual job within an experiment for its exit status.

### [*Workloads*](workloads)

- For each benchmark and system, there is a wrapper script [*`run_workload.sh`*](/workloads/dane/raja-perf/run_workload.sh) to execute the specific workload called during the execution of the [*workflow*](/workflow/).

- For this to work, the benchmarks need to have been built by cloning Benchpark [*3*] and using [*`build_workloads.sh`*](/workflow/build_workloads.sh).

- The scripts to calibrate the problem sizes for each workload are provided in [*Dane calibration*](/workloads/dane/_calibration/) and [*Tuolumne calibration*](/workloads/tuolumne/_calibration/). The calibration scripts are used to determine the problem sizes for each benchmark and system give the desired time limit for each problem size class A and C.


## References

[*1*] HPC @ LLNL Dane. <https://hpc.llnl.gov/hardware/compute-platforms/dane>. Accessed December 8, 2026.

[*2*] HPC @ LLNL Tuolumne. <https://hpc.llnl.gov/hardware/compute-platforms/tuolumne>. Accessed December 8, 2026.

[*3*] Benchpark GitHub Repository. <https://github.com/llnl/benchpark>. Accessed December 8, 2026.
