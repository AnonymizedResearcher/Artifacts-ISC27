#!/bin/bash

# Script to create and configure the flux hierarchy:
#   Check files
#   Process every instance
#       Create if required
#       Configure every instance
#   Write hierarchy.json

set -euo pipefail

EXPERIMENT_DIR="$1"

# input files
CONFIG_FILE="$EXPERIMENT_DIR/_config.json"
RESOURCES_FILE="$EXPERIMENT_DIR/_agg_instance_resources.json"
SYSTEM_FILE="$EXPERIMENT_DIR/_system_resources.json"

# output files
HIERARCHY_FILE="$EXPERIMENT_DIR/_hierarchy.json"
AFFINITY_DIR="$EXPERIMENT_DIR/flux"
mkdir -p "$AFFINITY_DIR"

# -----------------------------------------------------------------------------
# Check config.json
if [[ ! -f "$CONFIG_FILE" ]]; then
    echo "Error: configuration file not found:"
    echo "  $CONFIG_FILE"
    exit 1
fi

# -----------------------------------------------------------------------------
# Check agg_resources.json
if [[ ! -f "$RESOURCES_FILE" ]]; then
    echo "Error: aggregated resources file not found:"
    echo "  $RESOURCES_FILE"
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
# Initialize hierarchy (in memory)
HIERARCHY_JSON='{"instance_level":{}}'

# -----------------------------------------------------------------------------
# Check the lowest level value in the configuration
LOWEST_LEVEL=$(jq -r \
    ".instance_level | keys | map(tonumber) | max" \
    "$CONFIG_FILE")

# -----------------------------------------------------------------------------
# Process every hierarchy level
for level in $(seq 0 ${LOWEST_LEVEL})
do
    echo "Processing level $level"

    # -------------------------------------------------------------------------
    # Read instance resources
    instance_nodes=$(jq -r \
        --arg level "$level" \
        '.instance_level[$level].instance_nodes // empty' \
        "$RESOURCES_FILE")

    instance_nslots=$(jq -r \
        --arg level "$level" \
        '.instance_level[$level].instance_slots // empty' \
        "$RESOURCES_FILE")

    instance_cores_per_slot=$(jq -r \
        --arg level "$level" \
        '.instance_level[$level].instance_cores_per_slot // empty' \
        "$RESOURCES_FILE")

    instance_gpus_per_slot=$(jq -r \
        --arg level "$level" \
        '.instance_level[$level].instance_gpus_per_slot // empty' \
        "$RESOURCES_FILE")

    # -------------------------------------------------------------------------
    # Read instance configuration
    instance=$(jq -r \
        --arg level "$level" \
        '.instance_level[$level]' \
        "$CONFIG_FILE")

    match_policy=$(jq -r '.match_policy' <<< "$instance")
    queue_policy=$(jq -r '.queue_policy' <<< "$instance")
    queue_depth=$(jq -r '.queue_depth' <<< "$instance")
    reservation_depth=$(jq -r '.reservation_depth' <<< "$instance")

    # Parent instance
    # Root instance has no parent.
    parent_instance=$(jq -r \
        '.parent_instance // empty' \
        <<< "$instance")

    # -------------------------------------------------------------------------
    # n_jobs, if not available no submission to that instance
    n_jobs=$(jq -r '.n_jobs // empty' <<< "$instance")

    if [[ -z "$n_jobs" ]]; then
        submission=false
    else
        submission=true
    fi

    # -------------------------------------------------------------------------
    # Job ID and path of the current Flux instance
    current_job_id=$(flux getattr jobid)
    current_job_path=""

    # -------------------------------------------------------------------------
    # Determine the parent Flux instance path
    #
    # The explicit parent_instance configuration is used instead of assuming
    # that the previous numeric level is always the parent.
    #
    # This supports:
    #
    # Vertical:
    #   0 -> 1 -> 2
    #
    # Horizontal:
    #   0 -> 1 -> 2
    #        |
    #        +--> 3
    #
    parent_job_path=""

    if [[ "$level" -gt 1 ]]; then

        if [[ -z "$parent_instance" ]]; then
            echo "Error: no parent_instance defined for instance $level"
            exit 1
        fi

        # Convert "instance_1" -> "1"
        parent_level="${parent_instance#instance_}"

        # The parent has already been created and therefore its path is
        # available in HIERARCHY_JSON.
        parent_job_path=$(
            jq -r \
                --arg level "$parent_level" \
                '.instance_level[$level].job_instance_path // empty' \
                <<< "$HIERARCHY_JSON"
        )

        if [[ -z "$parent_job_path" ]]; then
            echo "Error: parent instance path not found:"
            echo "  instance: $level"
            echo "  parent:   $parent_instance"
            exit 1
        fi
    fi

    # -------------------------------------------------------------------------
    # Create first child instance
    #
    # Instance 1 is always created directly from the system/root Flux instance.
    if [[ "$level" -eq 1 ]]; then

        echo "Creating parent instance..."

        # --bg keeps the allocation alive:
        #   flux alloc returns the job ID as soon as the subinstance is ready
        #   to accept jobs. The broker remains alive without an initial program
        #   until it reaches its time limit, is canceled, or is shut down with
        #   `flux shutdown`.

        if [[ "$cpu_affinity" == "true" ]]; then

            echo "Creating parent instance with cpu-affinity enabled..."

            alloc_job_id=$(flux alloc \
                --bg \
                --output="${AFFINITY_DIR}/affinity_${level}.out" \
                --error="${AFFINITY_DIR}/affinity_${level}.err" \
                -o cpu-affinity=verbose,on \
                --nodes="$instance_nodes" \
                --nslots="$instance_nslots" \
                --cores-per-slot="$instance_cores_per_slot" \
                --gpus-per-slot="$instance_gpus_per_slot")

        else

            alloc_job_id=$(flux alloc \
                --bg \
                --nodes="$instance_nodes" \
                --nslots="$instance_nslots" \
                --cores-per-slot="$instance_cores_per_slot" \
                --gpus-per-slot="$instance_gpus_per_slot")

        fi

        # Construct the job ID path needed for flux proxy:
        # https://flux-framework.readthedocs.io/projects/flux-core/en/latest/man1/flux-proxy.html
        current_job_path="jobid:$alloc_job_id"
        current_job_id="$alloc_job_id"

    # -------------------------------------------------------------------------
    # Create all remaining child instances
    #
    # These are created inside their explicitly configured parent instance.
    # Flux alloc distributes resource slot across N individual nodes.
    # https://flux-framework.readthedocs.io/projects/flux-core/en/latest/man1/flux-alloc.html
    elif [[ "$level" -gt 1 ]]; then

        echo "Creating child instance $level in $parent_instance..."

        if [[ "$cpu_affinity" == "true" ]]; then

            alloc_job_id=$(flux proxy "$parent_job_path" \
                flux alloc \
                    --bg \
                    --output="${AFFINITY_DIR}/affinity_${level}.out" \
                    --error="${AFFINITY_DIR}/affinity_${level}.err" \
                    -o cpu-affinity=verbose,on \
                    --nodes="$instance_nodes" \
                    --nslots="$instance_nslots" \
                    --cores-per-slot="$instance_cores_per_slot" \
                    --gpus-per-slot="$instance_gpus_per_slot")
                
                # debug: 
                echo "creted instance with affinity"

        else

            alloc_job_id=$(flux proxy "$parent_job_path" \
                flux alloc \
                    --bg \
                    --nodes="$instance_nodes" \
                    --nslots="$instance_nslots" \
                    --cores-per-slot="$instance_cores_per_slot" \
                    --gpus-per-slot="$instance_gpus_per_slot")

        fi

        # Construct the complete job ID path needed for flux proxy.
        current_job_path="$parent_job_path/$alloc_job_id"
        current_job_id="$alloc_job_id"

    fi

    # -------------------------------------------------------------------------
    # Configure Flux instance (ORDER MATTERS!!!)
    #
    # We cannot proxy into the current instance for the system/root instance.
    if [[ "$level" -eq 0 ]]; then

        # Configure root instance.
        flux module unload sched-fluxion-qmanager
        flux module unload sched-fluxion-resource

        flux module load sched-fluxion-resource \
            match-policy="$match_policy"

        flux module load sched-fluxion-qmanager \
            queue-policy="$queue_policy" \
            policy-params=reservation-depth="$reservation_depth",queue-depth="$queue_depth"

    else

        flux proxy "$current_job_path" \
            flux module unload sched-fluxion-qmanager

        flux proxy "$current_job_path" \
            flux module unload sched-fluxion-resource

        flux proxy "$current_job_path" \
            flux module load sched-fluxion-resource \
                match-policy="$match_policy"

        flux proxy "$current_job_path" \
            flux module load sched-fluxion-qmanager \
                queue-policy="$queue_policy" \
                policy-params=reservation-depth="$reservation_depth",queue-depth="$queue_depth"

    fi

    # -------------------------------------------------------------------------
    # Store hierarchy information (in memory)
    if [[ "$level" -eq 0 ]]; then

        HIERARCHY_JSON=$(
            jq \
                --arg level "$level" \
                --arg jobid "$current_job_id" \
                --arg jobid_path "$current_job_path" \
                --arg submission "$submission" \
                --arg instance_nodes "$instance_nodes" \
                --arg mp "$match_policy" \
                --arg qp "$queue_policy" \
                --arg qd "$queue_depth" \
                --arg rd "$reservation_depth" \
                '
                .instance_level[$level] = {
                    job_instance_id: $jobid,
                    job_instance_path: $jobid_path,
                    submission: $submission,
                    instance_nodes: $instance_nodes,
                    match_policy: $mp,
                    queue_policy: $qp,
                    queue_depth: $qd,
                    reservation_depth: $rd
                }
                ' <<< "$HIERARCHY_JSON"
        )

    else

        HIERARCHY_JSON=$(
            jq \
                --arg level "$level" \
                --arg parent_instance "$parent_instance" \
                --arg jobid "$current_job_id" \
                --arg jobid_path "$current_job_path" \
                --arg submission "$submission" \
                --arg instance_nodes "$instance_nodes" \
                --arg instance_nslots "$instance_nslots" \
                --arg instance_cores_per_slot "$instance_cores_per_slot" \
                --arg instance_gpus_per_slot "$instance_gpus_per_slot" \
                --arg mp "$match_policy" \
                --arg qp "$queue_policy" \
                --arg qd "$queue_depth" \
                --arg rd "$reservation_depth" \
                '
                .instance_level[$level] = {
                    parent_instance: $parent_instance,
                    job_instance_id: $jobid,
                    job_instance_path: $jobid_path,
                    submission: $submission,
                    instance_nodes: $instance_nodes,
                    instance_slots: $instance_nslots,
                    instance_cores_per_slot: $instance_cores_per_slot,
                    instance_gpus_per_slot: $instance_gpus_per_slot,
                    match_policy: $mp,
                    queue_policy: $qp,
                    queue_depth: $qd,
                    reservation_depth: $rd
                }
                ' <<< "$HIERARCHY_JSON"
        )

    fi

    echo "Level $level created and configured."

done

# -----------------------------------------------------------------------------
# Write hierarchy.json once
printf '%s\n' "$HIERARCHY_JSON" | jq . > "$HIERARCHY_FILE"

echo "Hierarchy written to: $HIERARCHY_FILE"