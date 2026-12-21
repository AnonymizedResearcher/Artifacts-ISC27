# -----------------------------------------------------------------------------
# Argparsing function
parse_args() {

    problem_class=""
    nodes=""
    mpi_ranks_per_node=""
    cores_per_mpi_rank=""
    gpus_per_mpi_rank=""
    kernel=""
    variant=""

    # Parser loop
    while [[ $# -gt 0 ]]; do
        case "$1" in
            --job-index)
                job_index="$2"
                shift 2
                ;;
            --outdir)
                outdir="$2"
                shift 2
                ;;
            --problem-class)
                problem_class="$2"
                shift 2
                ;;
            --nodes)
                nodes="$2"
                shift 2
                ;;
            --mpi-ranks-per-node)
                mpi_ranks_per_node="$2"
                shift 2
                ;;
            --cores-per-mpi-rank)
                cores_per_mpi_rank="$2"
                shift 2
                ;;
            --gpus-per-mpi-rank)
                gpus_per_mpi_rank="$2"
                shift 2
                ;;
            --kernel)
                kernel="$2"
                shift 2
                ;;
            --variant)
                variant="$2"
                shift 2
                ;;
            *)
                echo "Unknown argument: $1"
                exit 1
                ;;
        esac
    done
}

# -----------------------------------------------------------------------------
# Configuration printer function
conf_printer() {
    if [ -n "${kernel:-}" ]; then
        echo "  Kernel          = ${kernel}"
    fi
    if [ -n "${variant:-}" ]; then
        echo "  Variant         = ${variant}"
    fi
    echo "  Nodes           = ${nodes}"
    echo "  MPI ranks/node  = ${mpi_ranks_per_node}"
    echo "  Cores/MPI rank  = ${cores_per_mpi_rank}"
    echo "  OMP_NUM_THREADS = ${OMP_NUM_THREADS:-unset}"
    echo "  GPUs/MPI rank   = ${gpus_per_mpi_rank}"
    echo "  Problem class   = ${problem_class}"
    # if [ -n "${outdir:-}" ]; then
    #     echo "  Output directory = ${outdir}"
    # fi
}

# -----------------------------------------------------------------------------
# Grid computation
# function to compute the mpi_grid dimension depending on the resources:
compute_mpi_grid() {
    local total_ranks=$1

    local best_x=$total_ranks
    local best_y=1
    local best_z=1
    local best_diff=$total_ranks

    local x y z xy diff

    for ((x=1; x<=total_ranks; x++)); do
        for ((y=x; y<=total_ranks; y++)); do
            xy=$((x * y))

            if (( total_ranks % xy != 0 )); then
                continue
            fi

            z=$((total_ranks / xy))

            if (( z < y )); then
                continue
            fi

            diff=$((z - x))

            if (( diff < best_diff )); then
                best_diff=$diff
                best_x=$x
                best_y=$y
                best_z=$z
            fi
        done
    done

    mpi_grid=("$best_z" "$best_y" "$best_x")
}