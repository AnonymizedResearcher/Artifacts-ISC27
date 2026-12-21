#!/bin/bash

set -euo pipefail
trap 'rc=$?; echo "ERROR: line $LINENO: $BASH_COMMAND (exit=$rc)" >&2' ERR

job_start=$(date +%s.%N)

log_time() {
    local now=$(date +%s.%N)
    printf '[TIMING] rank=%s time=%s elapsed=%s: %s\n' \
        "${FLUX_TASK_RANK:-NA}" \
        "$now" \
        "$(awk -v now="$now" -v start="$job_start" 'BEGIN {printf "%.3f", now-start}')" \
        "$1"
}

if [[ "${FLUX_TASK_RANK:-0}" == "0" ]]; then
    echo "----------------------------"
    echo "Starting workload"
    echo "----------------------------"
fi

source "$WORKLOADS_ROOT/common_func.sh"
parse_args "$@"

# -----------------------------------------------------------------------------
# Get the problem size for this kernel and problem class.
source "$WORKLOADS_ROOT/dane/amg2023/problem_sizes/amg.sh"

# AMG executable. In the environment activated within workload_submit_pyAPI.sh.
# AMG_EXE="$VAST_WORKLOADS_DIR/dane/amg/dane/amg/workspace/software/spack/amg2023/ramble/bin/amg"
AMG_EXE="amg"


# -----------------------------------------------------------------------------
# Set output directory, but only for the first job of the bulsubmit
# --job-index is set by the submit_workload.sh script, and is used to determine if this is the first job of the bulk submission or not. The first job will create the output directory, and all other jobs will use a temporary directory that will be deleted after the job is done.
if [[ "$job_index" == "1" ]]; then
    amg_outdir="$outdir/amg-output"
    mkdir -p "$amg_outdir"
else
    amg_outdir=$(mktemp -d /var/tmp/amg.XXXXXX)
    # trap 'rm -rf "$amg_outdir"' EXIT
fi

# -----------------------------------------------------------------------------
# Run AMG
export OMP_NUM_THREADS="$cores_per_mpi_rank"

# -----------------------------------------------------------------------------
# Determine local problem sizes (see method and notes in amg.sh)
total_ranks=$((nodes * mpi_ranks_per_node))
compute_mpi_grid "$total_ranks"
# compute local problem sizes
read -r nx ny nz <<< "${global_problem_size[*]}"
n=(
    "$((nx / mpi_grid[0]))"
    "$((ny / mpi_grid[1]))"
    "$((nz / mpi_grid[2]))"
)

# print configureation

if [[ "${FLUX_TASK_RANK:-0}" == "0" ]]; then
    echo "----------------------------"
    echo "Configuration: AMG on Dane"
    conf_printer
    echo "----------------------------"

    echo "----------------------------"
    echo "Running:"
    echo "amg -n ${n[*]} -P ${mpi_grid[*]} --outdir $amg_outdir"
fi

log_time "AMG started"

"$AMG_EXE" \
    -n "${n[@]}" \
    -P "${mpi_grid[@]}" \
    --outdir "$amg_outdir"

log_time "AMG finished"  

if [[ "${FLUX_TASK_RANK:-0}" == "0" ]]; then
    echo "----------------------------"
    echo "Finished AMG workload."
    echo "----------------------------"
fi