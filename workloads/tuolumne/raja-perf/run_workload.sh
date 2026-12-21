#!/bin/bash

set -euo pipefail
ulimit -c 0

echo "----------------------------"
echo "Starting RAJA-Perf workload."
echo "----------------------------"

source "$WORKLOADS_ROOT/common_func.sh"
parse_args "$@"

# -----------------------------------------------------------------------------
# Get the problem size and repetition factor for this kernel and problem class.
# Default to the kernel's standard repetition count scaled by a factor of 1.
repfact=1
source "$WORKLOADS_ROOT/tuolumne/raja-perf/problem_sizes/${kernel}.sh"

# -----------------------------------------------------------------------------
# Executable available through the Spack environment activated once in
# workload_submit_pyAPI.sh, before warm-up and measured job submissions.
RAJA_EXE="raja-perf.exe"

# -----------------------------------------------------------------------------
# Keep job 1's report files in the supplied output directory.
# Other jobs write to temporary directories.
# Cleanup is currently disabled, so those temporary directories are retained.
if [[ "$job_index" == "1" ]]; then
    raja_outdir="$outdir/raja-perf-output"
    mkdir -p "$raja_outdir"
else
    raja_outdir=$(mktemp -d /var/tmp/raja-perf.XXXXXX)
    # trap 'rm -rf "$raja_outdir"' EXIT
fi

# -----------------------------------------------------------------------------
# Run RAJA-Perf.
# The job launcher starts the MPI ranks; this script runs within each rank.
export OMP_NUM_THREADS="$cores_per_mpi_rank"

echo "----------------------------"
echo "Configuration: RAJA-Perf on Tuolumne"
conf_printer
echo "----------------------------"

echo "Running:"
echo "$RAJA_EXE --size $array_size --repfact $repfact --kernels $kernel --variants $variant --outdir $raja_outdir"

"$RAJA_EXE" \
    --size "$array_size" \
    --repfact "$repfact" \
    --kernels "$kernel" \
    --variants "$variant" \
    --outdir "$raja_outdir"

echo "----------------------------"
echo "Finished RAJA-Perf workload."
echo "----------------------------"