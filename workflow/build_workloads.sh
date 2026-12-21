
#!/bin/bash
# Script to build workloads from Benchpark.

set -eo pipefail

TARGET_DIR=<path_to_build>

# Host system: dane or tuolumne.
SYSTEM=$(hostname -s | sed 's/[0-9]*$//')

# ---------------------------------------------------------------------------
# Clean inherited Spack environment state.
#
# A previous Spack environment may refer to a deleted installation.
# Do not call "spack env deactivate" because the old Spack executable
# may no longer exist.
#
# This cleanup runs in the build process, not the calling shell.
# ---------------------------------------------------------------------------

if [[ -n "${SPACK_ENV:-}" ]]; then
    echo "Clearing inherited Spack environment: $SPACK_ENV"

    unset SPACK_ENV
    unset SPACK_ENV_VIEW
    unset SPACK_ROOT

    # Remove paths belonging to the previously activated environment
    # and its Spack installation, while preserving unrelated paths.
    clean_path() {
        local variable="$1"
        local value="${!variable:-}"
        local entry
        local result=""

        [[ -n "$value" ]] || return 0

        local -a entries
        IFS=':' read -r -a entries <<< "$value"

        for entry in "${entries[@]}"; do
            case "$entry" in
                "$TARGET_DIR"/workloads/dane/*/spack/*|\
                "$TARGET_DIR"/workloads/tuolumne/*/spack/*|\
                "$TARGET_DIR"/workloads/dane/*/*/*/workspace/software/spack/*|\
                "$TARGET_DIR"/workloads/tuolumne/*/*/*/workspace/software/spack/*)
                    ;;
                *)
                    if [[ -z "$result" ]]; then
                        result="$entry"
                    else
                        result="$result:$entry"
                    fi
                    ;;
            esac
        done

        export "$variable=$result"
    }

    clean_path PATH
    clean_path LD_LIBRARY_PATH
    clean_path LIBRARY_PATH
    clean_path CPATH
    clean_path CMAKE_PREFIX_PATH
    clean_path PKG_CONFIG_PATH

    unset -f clean_path
fi

# ---------------------------------------------------------------------------
# Clone Benchpark if it does not exist.
# ---------------------------------------------------------------------------

if [[ ! -d "$TARGET_DIR/benchpark" ]]; then
    git clone git@github.com:llnl/benchpark.git "$TARGET_DIR/benchpark"
fi

mkdir -p "$TARGET_DIR/workloads"

# ---------------------------------------------------------------------------
# Build RAJA-Perf on Dane.
# ---------------------------------------------------------------------------

if [[ "$SYSTEM" = "dane" && ! -d "$TARGET_DIR/workloads/dane/raja-perf" ]]; then
    (
        cd "$TARGET_DIR/benchpark"
        . setup-env.sh

        if [[ ! -d "$TARGET_DIR/benchpark/dane" ]]; then
            benchpark system init --dest=dane llnl-cluster cluster=dane
        fi

        if [[ ! -d "$TARGET_DIR/benchpark/dane/raja-perf" ]]; then
            benchpark experiment init --dest=raja-perf dane raja-perf+openmp+mpi
        fi

        benchpark setup dane/raja-perf \
            "$TARGET_DIR/workloads/dane/raja-perf"

        . "$TARGET_DIR/workloads/dane/raja-perf/setup.sh"

        ramble --workspace-dir \
            "$TARGET_DIR/workloads/dane/raja-perf/dane/raja-perf/workspace" \
            workspace setup
    )
fi

# ---------------------------------------------------------------------------
# Build Kripke on Dane.
# ---------------------------------------------------------------------------

if [[ "$SYSTEM" = "dane" && ! -d "$TARGET_DIR/workloads/dane/kripke" ]]; then
    (
        cd "$TARGET_DIR/benchpark"
        . setup-env.sh

        if [[ ! -d "$TARGET_DIR/benchpark/dane" ]]; then
            benchpark system init --dest=dane llnl-cluster cluster=dane
        fi

        if [[ ! -d "$TARGET_DIR/benchpark/dane/kripke" ]]; then
            benchpark experiment init --dest=kripke dane kripke+openmp+mpi
        fi

        benchpark setup dane/kripke \
            "$TARGET_DIR/workloads/dane/kripke"

        . "$TARGET_DIR/workloads/dane/kripke/setup.sh"

        ramble --workspace-dir \
            "$TARGET_DIR/workloads/dane/kripke/dane/kripke/workspace" \
            workspace setup
    )
fi

# ---------------------------------------------------------------------------
# Build AMG2023 on Dane.
# ---------------------------------------------------------------------------

if [[ "$SYSTEM" = "dane" && ! -d "$TARGET_DIR/workloads/dane/amg" ]]; then
    (
        cd "$TARGET_DIR/benchpark"
        . setup-env.sh

        if [[ ! -d "$TARGET_DIR/benchpark/dane" ]]; then
            benchpark system init --dest=dane llnl-cluster cluster=dane
        fi

        if [[ ! -d "$TARGET_DIR/benchpark/dane/amg" ]]; then
            benchpark experiment init --dest=amg dane amg2023+openmp+mpi
        fi

        benchpark setup dane/amg \
            "$TARGET_DIR/workloads/dane/amg"

        . "$TARGET_DIR/workloads/dane/amg/setup.sh"

        ramble --workspace-dir \
            "$TARGET_DIR/workloads/dane/amg/dane/amg/workspace" \
            workspace setup
    )
fi

# ---------------------------------------------------------------------------
# Build RAJA-Perf on Tuolumne.
# ---------------------------------------------------------------------------

if [[ "$SYSTEM" = "tuolumne" && ! -d "$TARGET_DIR/workloads/tuolumne/raja-perf" ]]; then
    (
        cd "$TARGET_DIR/benchpark"
        . setup-env.sh

        if [[ ! -d "$TARGET_DIR/benchpark/tuolumne" ]]; then
            benchpark system init --dest=tuolumne llnl-elcapitan cluster=tuolumne
        fi

        if [[ ! -d "$TARGET_DIR/benchpark/tuolumne/raja-perf" ]]; then
            benchpark experiment init --dest=raja-perf tuolumne raja-perf+rocm+mpi
        fi

        benchpark setup tuolumne/raja-perf \
            "$TARGET_DIR/workloads/tuolumne/raja-perf"

        . "$TARGET_DIR/workloads/tuolumne/raja-perf/setup.sh"

        ramble --workspace-dir \
            "$TARGET_DIR/workloads/tuolumne/raja-perf/tuolumne/raja-perf/workspace" \
            workspace setup
    )
fi

# ---------------------------------------------------------------------------
# Build AMG2023 on Tuolumne.
# ---------------------------------------------------------------------------

if [[ "$SYSTEM" = "tuolumne" && ! -d "$TARGET_DIR/workloads/tuolumne/amg" ]]; then
    (
        cd "$TARGET_DIR/benchpark"
        . setup-env.sh

        if [[ ! -d "$TARGET_DIR/benchpark/tuolumne" ]]; then
            benchpark system init --dest=tuolumne llnl-elcapitan cluster=tuolumne
        fi

        if [[ ! -d "$TARGET_DIR/benchpark/tuolumne/amg" ]]; then
            benchpark experiment init --dest=amg tuolumne amg2023+rocm+mpi
        fi

        benchpark setup tuolumne/amg \
            "$TARGET_DIR/workloads/tuolumne/amg"

        . "$TARGET_DIR/workloads/tuolumne/amg/setup.sh"

        ramble --workspace-dir \
            "$TARGET_DIR/workloads/tuolumne/amg/tuolumne/amg/workspace" \
            workspace setup
    )
fi

# ---------------------------------------------------------------------------
# Build Kripke on Tuolumne.
# ---------------------------------------------------------------------------

if [[ "$SYSTEM" = "tuolumne" && ! -d "$TARGET_DIR/workloads/tuolumne/kripke" ]]; then
    (
        cd "$TARGET_DIR/benchpark"
        . setup-env.sh

        if [[ ! -d "$TARGET_DIR/benchpark/tuolumne" ]]; then
            benchpark system init --dest=tuolumne llnl-elcapitan cluster=tuolumne
        fi

        if [[ ! -d "$TARGET_DIR/benchpark/tuolumne/kripke" ]]; then
            benchpark experiment init --dest=kripke tuolumne kripke+rocm+mpi
        fi

        benchpark setup tuolumne/kripke \
            "$TARGET_DIR/workloads/tuolumne/kripke"

        . "$TARGET_DIR/workloads/tuolumne/kripke/setup.sh"

        ramble --workspace-dir \
            "$TARGET_DIR/workloads/tuolumne/kripke/tuolumne/kripke/workspace" \
            workspace setup
    )
fi
