#!/bin/bash

set -euo pipefail
trap 'rc=$?; echo "ERROR: line $LINENO: $BASH_COMMAND (exit=$rc)" >&2' ERR

job_start=$(date +%s.%N)

log_time() {
    local now
    now=$(date +%s.%N)

    printf '[TIMING] rank=%s time=%s elapsed=%s: %s\n' \
        "${FLUX_TASK_RANK:-${SLURM_PROCID:-NA}}" \
        "$now" \
        "$(awk -v now="$now" -v start="$job_start" \
            'BEGIN {printf "%.3f", now-start}')" \
        "$1"
}

rank="${FLUX_TASK_RANK:-${SLURM_PROCID:-0}}"

if [[ "$rank" == "0" ]]; then
    echo "----------------------------"
    echo "Starting Kripke workload."
    echo "----------------------------"
fi

source "$WORKLOADS_ROOT/common_func.sh"
parse_args "$@"

# -----------------------------------------------------------------------------
# Get global zones, iteration count, and MPI-grid function.
source "$WORKLOADS_ROOT/dane/kripke/problem_sizes/kripke.sh"

# Executable from the environment activated in workload_submit_pyAPI.sh.
KRIPKE_EXE="kripke.exe"

# -----------------------------------------------------------------------------
# MPI and OpenMP configuration.
export OMP_NUM_THREADS="$cores_per_mpi_rank"

total_ranks=$((nodes * mpi_ranks_per_node))
compute_mpi_grid "$total_ranks"

# Kripke accepts GLOBAL dimensions and decomposes them internally.
for dim in 0 1 2; do
    if (( zones[dim] % mpi_grid[dim] != 0 )); then
        echo "ERROR: Global zones ${zones[*]} are incompatible with MPI grid ${mpi_grid[*]}" >&2
        exit 1
    fi
done

# -----------------------------------------------------------------------------
# Fixed Kripke parameters.
arch="OpenMP"
groups=32
quad=96
pmethod="sweep"

if [[ "$rank" == "0" ]]; then
    echo "----------------------------"
    echo "Configuration: Kripke on Dane"
    conf_printer
    echo "  Global zones    = ${zones[*]}"
    echo "  MPI grid        = ${mpi_grid[*]}"
    echo "  Iterations      = $iters"
    echo "  Architecture    = $arch"
    echo "----------------------------"

    echo "Running:"
    echo "$KRIPKE_EXE --arch $arch --zones ${zones[0]},${zones[1]},${zones[2]} --procs ${mpi_grid[0]},${mpi_grid[1]},${mpi_grid[2]} --groups $groups --quad $quad --niter $iters --pmethod $pmethod"
fi

# -----------------------------------------------------------------------------
# Run Kripke. Reports go to stdout, captured by the job launcher.
log_time "Kripke started"

# Capture MPI/PMI environment for diagnosing initialization failures.
{
    echo "===== MPI/PMI DEBUG ====="
    echo "Host: $(hostname)"
    echo "PID: $$"
    echo "Flux rank: ${FLUX_TASK_RANK:-NA}"
    date -Ins
    env | sort | grep -E '^(PMI|PMIX|MPICH|CRAY_PMI|FLUX_|PALS_)' || true
    echo "===== END MPI/PMI DEBUG ====="
} >&2

"$KRIPKE_EXE" \
    --arch "$arch" \
    --zones "${zones[0]},${zones[1]},${zones[2]}" \
    --procs "${mpi_grid[0]},${mpi_grid[1]},${mpi_grid[2]}" \
    --groups "$groups" \
    --quad "$quad" \
    --niter "$iters" \
    --pmethod "$pmethod"

log_time "Kripke finished"

if [[ "$rank" == "0" ]]; then
    echo "----------------------------"
    echo "Finished Kripke workload."
    echo "----------------------------"
fi