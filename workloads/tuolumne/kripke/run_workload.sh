#!/bin/bash

set -euo pipefail
ulimit -c 0

echo "----------------------------"
echo "Starting Kripke workload."
echo "----------------------------"

source "$WORKLOADS_ROOT/common_func.sh"
parse_args "$@"

# -----------------------------------------------------------------------------
# Get global problem dimensions, iteration count, and MPI-grid function.
source "$WORKLOADS_ROOT/tuolumne/kripke/problem_sizes/kripke.sh"

total_mpi_ranks=$((nodes * mpi_ranks_per_node))
compute_mpi_grid "$total_mpi_ranks"

# Kripke decomposes the global zones internally.
# Each dimension must divide evenly across its MPI-grid dimension.
for dim in 0 1 2; do
    if (( zones[dim] % mpi_grid[dim] != 0 )); then
        echo "ERROR: Global zones ${zones[*]} are incompatible with MPI grid ${mpi_grid[*]}" >&2
        exit 1
    fi
done

# -----------------------------------------------------------------------------
# Executable available through the Spack environment activated once in
# workload_submit_pyAPI.sh, before warm-up and measured job submissions.
KRIPKE_EXE="kripke.exe"

# -----------------------------------------------------------------------------
# Fixed Kripke parameters.
arch="HIP"
groups=32
quad=96
pmethod="sweep"

# -----------------------------------------------------------------------------
# Run Kripke.
# The job launcher starts the MPI ranks; this script runs within each rank.
# Kripke's reports go to stdout, captured by the job launcher.
export OMP_NUM_THREADS="$cores_per_mpi_rank"

echo "----------------------------"
echo "Configuration: Kripke on Tuolumne"
conf_printer
echo "  Global zones    = ${zones[*]}"
echo "  MPI grid        = ${mpi_grid[*]}"
echo "  Iterations      = $iters"
echo "  Architecture    = $arch"
echo "  Energy groups   = $groups"
echo "  Directions      = $quad"
echo "  Solver method   = $pmethod"
echo "----------------------------"

echo "Running:"
echo "$KRIPKE_EXE --arch $arch --zones ${zones[0]},${zones[1]},${zones[2]} --procs ${mpi_grid[0]},${mpi_grid[1]},${mpi_grid[2]} --groups $groups --quad $quad --niter $iters --pmethod $pmethod"

env | sort | grep -Ei '^(PMI|PMIX|MPICH|FI_|FLUX_|SLURM_)'

"$KRIPKE_EXE" \
    --arch "$arch" \
    --zones "${zones[0]},${zones[1]},${zones[2]}" \
    --procs "${mpi_grid[0]},${mpi_grid[1]},${mpi_grid[2]}" \
    --groups "$groups" \
    --quad "$quad" \
    --niter "$iters" \
    --pmethod "$pmethod"

echo "----------------------------"
echo "Finished Kripke workload."
echo "----------------------------"