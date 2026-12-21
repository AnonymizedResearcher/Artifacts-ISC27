#!/bin/bash

# Submit workload jobs individually with controlled arrival times using the
# Flux Python API. One persistent Python submitter is started per hierarchy
# level that has workload submission.

# this script constructs the lunch command (cmd)
# IMPORTANT: The submission jobs are launched non-blocking with & asynchronously in a background process

# all jobs submitted to each level are found in the directory of each experiment run,
    # e.g., jobs_L0.csv, jobs_L1.csv, etc.

# How are the files created:
    # 1. models the arrival times and the jobs, then submits them to the flux hierarchy. 
        # constant seed for reproducibility
    # 2. set the job composition based on shares of each as defined in config file.
            # SL: Small Problem, low resources, 
            # SH: Small Problem, high resources. 
            # LL: Large Problem, low resources. 
            # LH: Large Problem, high resources
        # a) problem class: A or C (e.g., A = small problem, C = large problem)
        # b) resource request per job: low or high (e.g., low = 1 node, high = 4 nodes)
        # Once the compisition is set, the jobs are shuffled and submitted to the flux hierarchy with the modeled arrival times.

# How are they used used: 
    # 3. Submit the jobs_L1.csv to the timed_submit.py script
        # which will submit the jobs to the flux hierarchy using the Flux Python API commands
        # needs job_mappings_<cluster>.py to map the resource request for each workload to the actual resource request for the cluster.
        # timed_submit.py will call the run_workload.sh script for each workload with the actual resource request.
    # 4. The problem size is transleted only when the actual workload call is made
        # i.e., inside the run_workload.sh script for each workload as defined according to workload/../problem_sizes/<kernel>.sh.
        # The problem size script is sourced by the run_workload.sh script for that workload.

set -euo pipefail

EXPERIMENT_DIR="$1"
HASH="$2"
COMPUTING_CLUSTER=$(hostname -s | sed 's/[0-9]*$//')

# fixed submission time
SUBMISSION_TIME_SECONDS=60

# -----------------------------------------------------------------------------
# Input files
CONFIG_FILE="$EXPERIMENT_DIR/_config.json"
HIERARCHY_FILE="$EXPERIMENT_DIR/_hierarchy.json"
SYSTEM_FILE="$EXPERIMENT_DIR/_system_resources.json"
COMPUTING_CLUSTER=$(hostname -s | sed 's/[0-9]*$//')

# Output files of submitted jobs
BULKJOBS_DIR="$EXPERIMENT_DIR/bulkjobs"
# for the bulksubmit submission timings.
TIMING_FILE="$BULKJOBS_DIR/submission_timings.csv"

mkdir -p "$BULKJOBS_DIR"

# -----------------------------------------------------------------------------
# Check configuration

if [[ ! -f "$CONFIG_FILE" ]]; then
    echo "Error: configuration file not found:"
    echo "  $CONFIG_FILE"
    exit 1
fi

# -----------------------------------------------------------------------------
# Check hierarchy information

if [[ ! -f "$HIERARCHY_FILE" ]]; then
    echo "Error: hierarchy file not found:"
    echo "  $HIERARCHY_FILE"
    exit 1
fi

# -----------------------------------------------------------------------------
# Check system_resources.json
if [[ ! -f "$SYSTEM_FILE" ]]; then
    echo "Error: system resources file not found:"
    echo "  $SYSTEM_FILE"
    exit 1
fi

cpu_affinity="false"
cpu_affinity=$(jq -r \
    'if .cpu_affinity == null then "false" else .cpu_affinity end' \
    "$SYSTEM_FILE")

# -----------------------------------------------------------------------------
# Determine hierarchy depth

LOWEST_LEVEL=$(jq -r \
    ".instance_level | keys | map(tonumber) | max" \
    "$CONFIG_FILE")

declare -A JOB_INSTANCE_PATHS
declare -A SUBMIT_COMMANDS

# =============================================================================
# 1. Build one Python submission command for every level with workload submission

for level in $(seq 0 "${LOWEST_LEVEL}")
do
    echo "Processing level $level"
    # -------------------------------------------------------------------------
    # Parse config arguments
    n_jobs=$(jq -r --arg level "$level" \
        '.instance_level[$level].n_jobs // empty' \
        "$CONFIG_FILE")
    composition=$(jq -r --arg level "$level" \
        '.instance_level[$level].composition' \
        "$CONFIG_FILE")
    workload=$(jq -r --arg level "$level" \
        '.instance_level[$level].workload' \
        "$CONFIG_FILE")  
    overestimation=$(jq -r --arg level "$level" \
        '.instance_level[$level].walltime_overestimation' \
        "$CONFIG_FILE")           
    
    # -------------------------------------------------------------------------
    # Skip levels without workload submission
    if [[ -z "$n_jobs" ]]; then
        echo "Level $level has no submission, skipping."
        continue
    fi

    # -------------------------------------------------------------------------
    # Parse hierarchy information
    nodes=$(jq -r --arg level "$level" \
        '.instance_level[$level].instance_nodes' \
        "$HIERARCHY_FILE")    
    job_instance_path=$(jq -r --arg level "$level" \
        '.instance_level[$level].job_instance_path' \
        "$HIERARCHY_FILE")

    JOB_INSTANCE_PATHS[$level]="$job_instance_path"
    job_prefix="$HASH-L${level}"

    # ---------------------------------------------------------------------------
    # Save the concrete resource mappings used for this experiment.
    python3 -c "import json, runpy; print(json.dumps(runpy.run_path('$WORKFLOW_ROOT/job_mappings_${COMPUTING_CLUSTER}.py')['JOB_MAPPINGS'], indent=4))" \
        > "$EXPERIMENT_DIR/_job_resource_requests.json"

    # -------------------------------------------------------------------------
    # Model the jobs: Arrival times and each job's characteristics
    # File for the jobs
    JOBS_FILE="$BULKJOBS_DIR/jobs_L${level}.csv"

    # model arrival time for each level as depending on the number of jobs
    python3 "$WORKFLOW_ROOT/arrival_times_modeler.py" \
        --modeled-jobs-file-path "$JOBS_FILE" \
        --num-jobs $n_jobs \
        --model-time $SUBMISSION_TIME_SECONDS

    # model each job
    python3 "$WORKFLOW_ROOT/job_modeler.py" \
        --modeled-jobs-file-path "$JOBS_FILE" \
        --num-jobs $n_jobs \
        --composition "$composition" \
        --overestimation "$overestimation" \
        --level "$level" 

    # -------------------------------------------------------------------------
    # Split workload if it contains %, e.g. workload%kernel%variant
    IFS='%' read -r workload kernel variant <<< "$workload"

    # -------------------------------------------------------------------------
    # Submit command
    SUBMISSION_TIMES="$BULKJOBS_DIR/submission_times_L${level}.csv"

    cmd=(
        flux python "$WORKFLOW_ROOT/timed_submit.py"
        --modeled-jobs-file-path "$JOBS_FILE"
        --submission-times "$SUBMISSION_TIMES"
        --job-mappings-file "$WORKFLOW_ROOT/job_mappings_${COMPUTING_CLUSTER}.py"
        --workload "$workload"
        --job-name "$job_prefix"
        --output "$BULKJOBS_DIR/L${level}_job.out"
        --error "$BULKJOBS_DIR/L${level}_job.err"
        --cpu-affinity-boolean "$cpu_affinity"
    )
    # the job --output and --error are replaced later in timed_submit.py

    # Optional information needed by timed_submit.py.
    [[ -n "$kernel" ]] && cmd+=(--kernel "$kernel")
    [[ -n "$variant" ]] && cmd+=(--variant "$variant")

    # Workload command.
    cmd+=(
        "$WORKLOADS_ROOT/$COMPUTING_CLUSTER/$workload/run_workload.sh"
        --outdir "$BULKJOBS_DIR"
    )

    # Store the shell-escaped command for this level.
    printf -v SUBMIT_COMMANDS[$level] '%q ' "${cmd[@]}"
done

# =============================================================================
# Configure non-overlapping Cray PMI port ranges for each submitting instance.

if [[ "$COMPUTING_CLUSTER" == "tuolumne" ]]; then

    for level in $(seq 0 "$LOWEST_LEVEL"); do
        [[ -n "${SUBMIT_COMMANDS[$level]+x}" ]] || continue

        port_min=$((10000 + level * 1000))
        port_max=$((10999 + level * 1000))

        echo "Level $level: Configuring PMI ports $port_min-$port_max"

        if [[ "$level" -eq 0 ]]; then
            flux jobtap remove cray-pmi-bootstrap.so
            flux jobtap load cray-pmi-bootstrap.so \
                port-min="$port_min" \
                port-max="$port_max"
        else
            flux proxy "${JOB_INSTANCE_PATHS[$level]}" \
                flux jobtap remove cray-pmi-bootstrap.so

            flux proxy "${JOB_INSTANCE_PATHS[$level]}" \
                flux jobtap load cray-pmi-bootstrap.so \
                port-min="$port_min" \
                port-max="$port_max"
        fi
    done

fi

# ============================================================================
# 2. Activate the workload environment once before starting any submitters.
# All submitting levels use the same workload in these experiments.
experiment_workload=$(jq -r '
    [.instance_level[]
     | select(.n_jobs != null)
     | .workload
     | split("%")[0]]
    | unique
    | if length == 1 then .[0]
      else error("Expected one workload across submitting levels")
      end
' "$CONFIG_FILE")

if [[ "$experiment_workload" != "sleep" ]]; then
    case "$experiment_workload" in
        raja-perf)
            workload_directory="raja-perf"
            spack_environment="raja_perf"
            ;;
        amg2023|amg)
            workload_directory="amg"
            spack_environment="amg2023"
            ;;
        kripke)
            workload_directory="kripke"
            spack_environment="kripke"
            ;;
        *)
            echo "Unknown Spack environment for workload: $experiment_workload" >&2
            exit 1
            ;;
    esac

    workload_root="$VAST_WORKLOADS_DIR/$COMPUTING_CLUSTER/$workload_directory"

    . "$workload_root/spack/share/spack/setup-env.sh"

    spack env activate \
        "$workload_root/$COMPUTING_CLUSTER/$workload_directory/workspace/software/spack/$spack_environment"
fi


# =============================================================================
# 3. Warm up before starting timed submissions.
# While testing and calibrating, we noticed that the first job always had longer then the rest
# This is to ensure that the system is properly initialized before the timed submissions begin.
for level in $(seq 0 "$LOWEST_LEVEL"); do
    [[ -n "${SUBMIT_COMMANDS[$level]+x}" ]] || continue

    nodes=$(jq -r --arg level "$level" \
        '.instance_level[$level].instance_nodes' \
        "$HIERARCHY_FILE")

    workload_spec=$(jq -r --arg level "$level" \
        '.instance_level[$level].workload' \
        "$CONFIG_FILE")

    IFS='%' read -r workload kernel variant <<< "$workload_spec"

    warmup_outdir="$BULKJOBS_DIR/warmup_L${level}"
    mkdir -p "$warmup_outdir"

    # Default warm-up configuration for CPU workloads.
    ranks_per_node=1
    cores_per_rank=1
    gpus_per_rank=0

    # On Tuolumne, exercise every available GPU.
    if [[ "$COMPUTING_CLUSTER" == "tuolumne" ]]; then

        if [[ "$level" -eq 0 ]]; then
            total_gpus=$(flux resource list -s free -no '{ngpus}')
        else
            total_gpus=$(flux proxy "${JOB_INSTANCE_PATHS[$level]}" \
                flux resource list -s free -no '{ngpus}')
        fi

        ranks_per_node=$((total_gpus / nodes))
        cores_per_rank=4
        gpus_per_rank=1

    fi

    total_ranks=$((nodes * ranks_per_node))

    # Submit warm-up through the Flux Python API.
    warmup_cmd=(
        flux python "$WORKFLOW_ROOT/warmup_submit.py"
        -N "$nodes"
        -n "$total_ranks"
        -c "$cores_per_rank"
    )

    if [[ "$COMPUTING_CLUSTER" == "tuolumne" ]]; then
        warmup_cmd+=(-g "$gpus_per_rank")
    fi

    warmup_cmd+=(
        "$WORKLOADS_ROOT/$COMPUTING_CLUSTER/$workload/run_workload.sh"
        --job-index 1
        --outdir "$warmup_outdir"
        --problem-class A
        --nodes "$nodes"
        --mpi-ranks-per-node "$ranks_per_node"
        --cores-per-mpi-rank "$cores_per_rank"
        --gpus-per-mpi-rank "$gpus_per_rank"
    )

    [[ -n "$kernel" ]] && warmup_cmd+=(--kernel "$kernel")
    [[ -n "$variant" ]] && warmup_cmd+=(--variant "$variant")

    echo "Starting warm-up on level $level"

    if [[ "$level" -eq 0 ]]; then
        if ! "${warmup_cmd[@]}" > "$warmup_outdir/run.log" 2>&1; then
            echo "ERROR: Warm-up failed on level $level; see $warmup_outdir/run.log" >&2
            exit 1
        fi
    else
        if ! flux proxy "${JOB_INSTANCE_PATHS[$level]}" \
            "${warmup_cmd[@]}" > "$warmup_outdir/run.log" 2>&1; then
            echo "ERROR: Warm-up failed on level $level; see $warmup_outdir/run.log" >&2
            exit 1
        fi
    fi

    echo "Warm-up completed on level $level"
done

echo "Warm-up complete. Starting timed submissions."


# =============================================================================
# 4. Run all submission processes concurrently, one per level.

declare -a SUBMISSION_PIDS=()
declare -a SUBMISSION_LEVELS=()

for level in $(seq 0 "${LOWEST_LEVEL}")
do
    if [[ -z "${SUBMIT_COMMANDS[$level]+x}" ]]; then
        continue
    fi

    JOB_IDS_RAW="$BULKJOBS_DIR/jobids_L${level}.raw"

    echo "Starting submission on level $level"

    # Reconstruct the already shell-escaped command as an argv array.
    eval "cmd=( ${SUBMIT_COMMANDS[$level]} )"

    # -------------------------------------------------------------------------
    # on level 0 no proxy possible to submit
    if [[ "$level" -eq 0 ]]; then

        # Instrumentation: record the submission time
        START_TIME=$(date +%s.%N)

        # Non blocking launch with &
        "${cmd[@]}" > "$JOB_IDS_RAW" &
        pid=$!

        END_TIME=$(date +%s.%N)

    else

        # Instrumentation: record the submission time
        START_TIME=$(date +%s.%N)

        # Non blocking launch with &
        flux proxy "${JOB_INSTANCE_PATHS[$level]}" \
            "${cmd[@]}" > "$JOB_IDS_RAW" &
        pid=$!

        END_TIME=$(date +%s.%N)
    fi
    
    # for the submitted jobs 
    SUBMISSION_PIDS+=("$pid")
    SUBMISSION_LEVELS+=("$level")
    echo "Level $level submission process started (PID $pid)"

    # for the flux proxy instrumentation
    SUBMISSION_TIMINGS+=("${level},${START_TIME},${END_TIME}")
done

# write them to file
{
    echo "level,command_start,command_return"
    printf '%s\n' "${SUBMISSION_TIMINGS[@]}"
} > "$TIMING_FILE"

# =============================================================================
# 5. Wait for all submission processes to finish and check return codes
submission_failed=0

for i in "${!SUBMISSION_PIDS[@]}"
do
    pid="${SUBMISSION_PIDS[$i]}"
    level="${SUBMISSION_LEVELS[$i]}"

    if wait "$pid"; then
        echo "Level $level: Jobs submitted."
    else
        rc=$?
        echo "Error: submission process for level $level failed (rc=$rc)." >&2
        submission_failed=1
    fi
done

# =============================================================================
# 6. Basic sanity check: compare number of returned job IDs with expected number

for level in "${SUBMISSION_LEVELS[@]}"
do
    JOB_IDS_RAW="$BULKJOBS_DIR/jobids_L${level}.raw"

    expected_jobs=$(jq -r --arg level "$level" \
        '.instance_level[$level].n_jobs' \
        "$CONFIG_FILE")

    if [[ -f "$JOB_IDS_RAW" ]]; then
        submitted_jobs=$(wc -l < "$JOB_IDS_RAW")
        submitted_jobs=$(echo "$submitted_jobs" | tr -d '[:space:]')
    else
        submitted_jobs=0
    fi

    echo "Level $level:"
    echo "  expected job IDs: $expected_jobs"
    echo "  returned job IDs: $submitted_jobs"

    if [[ "$submitted_jobs" -ne "$expected_jobs" ]]; then
        echo "Warning: level $level returned $submitted_jobs job IDs; expected $expected_jobs." >&2
        submission_failed=1
    fi
done

# =============================================================================
# 7. Result

if [[ "$submission_failed" -ne 0 ]]; then
    echo "One or more workload submissions failed." >&2
    exit 1
fi

echo "All workload jobs submitted."
