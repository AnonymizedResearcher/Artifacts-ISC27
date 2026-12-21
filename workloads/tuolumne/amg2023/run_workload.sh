#!/bin/bash

set -euo pipefail
ulimit -c 0

echo "----------------------------"
echo "Starting AMG workload."
echo "----------------------------"

source "$WORKLOADS_ROOT/common_func.sh"
parse_args "$@"

# -----------------------------------------------------------------------------
# Get global problem dimensions and MPI-grid function.
source "$WORKLOADS_ROOT/tuolumne/amg2023/problem_sizes/amg.sh"

# Executable available through the Spack environment activated once in
# workload_submit_pyAPI.sh, before warm-up and measured job submissions.
AMG_EXE="amg"

# -----------------------------------------------------------------------------
total_mpi_ranks=$((nodes * mpi_ranks_per_node))
compute_mpi_grid "$total_mpi_ranks"

# AMG expects LOCAL dimensions per MPI rank.
for dim in 0 1 2; do
    if (( zones[dim] % mpi_grid[dim] != 0 )); then
        echo "ERROR: Global zones ${zones[*]} are incompatible with MPI grid ${mpi_grid[*]}" >&2
        exit 1
    fi
done

n=(
    "$((zones[0] / mpi_grid[0]))"
    "$((zones[1] / mpi_grid[1]))"
    "$((zones[2] / mpi_grid[2]))"
)

# -----------------------------------------------------------------------------
# Run AMG.
# The job launcher starts the MPI ranks; this script runs within each rank.
# GPU support comes from the ROCm-enabled build.
# AMG's reports go to stdout, captured by the job launcher.
# export OMP_NUM_THREADS="$cores_per_mpi_rank"
export OMP_NUM_THREADS=1

echo "----------------------------"
echo "Configuration: AMG on Tuolumne"
conf_printer
echo "  Global zones    = ${zones[*]}"
echo "  Local zones     = ${n[*]}"
echo "  MPI grid        = ${mpi_grid[*]}"
echo "----------------------------"

echo "Running:"
echo "$AMG_EXE -n ${n[*]} -P ${mpi_grid[*]}"

"$AMG_EXE" \
    -n "${n[@]}" \
    -P "${mpi_grid[@]}"

echo "----------------------------"
echo "Finished AMG workload."
echo "----------------------------"