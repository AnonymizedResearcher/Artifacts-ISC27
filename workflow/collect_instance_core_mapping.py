
#!/usr/bin/env python3

import argparse
import json
import subprocess
from pathlib import Path


# Code to collect the core and GPU mapping for a Flux instance.
# This needs to be done in a running Flux instance (before destroying).
# Furthermore, it requires issuing a job to have the required XML files.


# -----------------------------------------------------------------------------
# Helpers
def run(cmd):
    """Run a command and return stdout."""
    return subprocess.check_output(cmd, text=True)


def expand_idset(value):
    """Expand a Flux idset into integer IDs."""
    result = set()

    for part in value.split(','):
        if not part:
            continue

        bounds = part.split('-')
        start = int(bounds[0])
        end = int(bounds[-1])

        result.update(range(start, end + 1))

    return result


def get_instance_core_mapping(instance_path):
    """Map instance-local Flux cores and GPUs to physical resources."""

    import shlex

    resource = json.loads(run([
        'flux', 'proxy', instance_path,
        'flux', 'resource', 'R',
    ]))

    execution = resource['execution']

    # Expand compressed Flux rank ranges.
    cores_by_rank = {}
    gpus_by_rank = {}

    for entry in execution['R_lite']:
        ranks = expand_idset(str(entry['rank']))
        children = entry['children']

        cores = sorted(expand_idset(children.get('core', '')))
        gpus = sorted(expand_idset(children.get('gpu', '')))

        for rank in ranks:
            cores_by_rank[str(rank)] = cores
            gpus_by_rank[str(rank)] = gpus

    nnodes = len(cores_by_rank)

    if nnodes == 0:
        raise RuntimeError('No Flux resources found')

    # Execute on each node using its actual broker rank.
    # Flux proxy passes the command through a shell, so the
    # embedded Python program must be shell-quoted.
    script = """
import os
import json
import socket
from pathlib import Path
from flux.sdexec.map import HwlocMapper


def map_gpu_pci_addresses(mapper, gpu):
    # Use the same underlying HWLOC mapping function as
    # HwlocMapper.map_gpus(), but retain the PCI addresses.

    ffi = mapper._ffi
    lib = mapper._lib
    error = ffi.new("flux_error_t[1]")

    addrs = lib.rhwloc_map_gpu_pci_addrs(
        mapper._map,
        str(gpu).encode(),
        error,
    )

    if addrs == ffi.NULL:
        errstr = ffi.string(error[0].text).decode("utf-8")
        raise RuntimeError(
            f"Failed to map GPU {gpu}: {errstr}"
        )

    try:
        pci_addrs = []
        i = 0

        while addrs[i] != ffi.NULL:
            pci_addrs.append(
                ffi.string(addrs[i]).decode()
            )
            i += 1

    finally:
        lib.rhwloc_map_strv_free(addrs)

    return pci_addrs


def get_gpu_numa_node(pci_address):
    # Read physical NUMA locality from Linux sysfs.
    path = Path(
        "/sys/bus/pci/devices"
    ) / pci_address / "numa_node"

    try:
        numa = int(path.read_text().strip())
    except (OSError, ValueError):
        return None

    return numa if numa >= 0 else None


with open(os.environ['HWLOC_XMLFILE']) as f:
    mapper = HwlocMapper(f.read())

rank = os.environ['FLUX_TASK_RANK']

cores = json.loads(
    os.environ['CORE_IDS_BY_RANK']
)[rank]

gpus = json.loads(
    os.environ['GPU_IDS_BY_RANK']
)[rank]

core_mapping = {}

for core in cores:
    physical = mapper.map_cores(str(core))

    core_mapping[str(core)] = {
        'cpus': physical['AllowedCPUs'],
        'numa_nodes': physical['AllowedMemoryNodes'],
    }


gpu_mapping = {}

for gpu in gpus:
    pci_addrs = map_gpu_pci_addresses(mapper, gpu)

    if len(pci_addrs) != 1:
        raise RuntimeError(
            f"GPU {gpu} mapped to {len(pci_addrs)} "
            f"PCI addresses: {pci_addrs}"
        )

    pci_address = pci_addrs[0]

    # In CPX mode, each MI300A has six GPU partitions.
    # The PCI function identifies the partition (0-5).
    pci_domain = pci_address.split(':')[0]
    pci_function = int(pci_address.rsplit('.', 1)[1])

    gpu_mapping[str(gpu)] = {
        'pci_address': pci_address,
        'partition_id': pci_function,
        'package': int(pci_domain, 16),
        'numa_nodes': get_gpu_numa_node(pci_address),
    }


print(json.dumps({
    'rank': rank,
    'node': socket.gethostname(),
    'cores': core_mapping,
    'gpus': gpu_mapping,
}))
"""

    inner_cmd = [
        'flux', 'run',
        '-N', str(nnodes),
        '-n', str(nnodes),
        '-x',
        '-o', 'hwloc.xmlfile',
        '-o', 'hwloc.restrict',
        '/usr/bin/env',
        'CORE_IDS_BY_RANK=' + json.dumps(cores_by_rank),
        'GPU_IDS_BY_RANK=' + json.dumps(gpus_by_rank),
        '/usr/bin/python3', '-c', script,
    ]

    cmd = [
        'flux', 'proxy', instance_path,
        shlex.join(inner_cmd),
    ]

    output = run(cmd)
    result = {}

    for line in output.splitlines():
        entry = json.loads(line)
        rank = str(entry['rank'])

        if rank in result:
            raise RuntimeError(
                f'Duplicate mapping for rank {rank}'
            )

        result[rank] = {
            'node': entry['node'],
            'cores': entry['cores'],
            'gpus': entry['gpus'],
        }

    if set(result) != set(cores_by_rank):
        raise RuntimeError(
            f'Node mapping mismatch: '
            f'expected {sorted(cores_by_rank)}, '
            f'got {sorted(result)}'
        )

    for rank, expected in cores_by_rank.items():
        actual = set(map(int, result[rank]['cores']))

        if actual != set(expected):
            raise RuntimeError(
                f'Core mapping mismatch on rank {rank}: '
                f'expected {expected}, got {sorted(actual)}'
            )

    for rank, expected in gpus_by_rank.items():
        actual = set(map(int, result[rank]['gpus']))

        if actual != set(expected):
            raise RuntimeError(
                f'GPU mapping mismatch on rank {rank}: '
                f'expected {expected}, got {sorted(actual)}'
            )

    return result


# -----------------------------------------------------------------------------
def main():

    parser = argparse.ArgumentParser()

    parser.add_argument('instance_path', type=str)
    parser.add_argument('output_json', type=Path)

    args = parser.parse_args()

    mapping = get_instance_core_mapping(args.instance_path)

    with open(args.output_json, 'w') as f:
        json.dump(mapping, f, indent=2)


# -----------------------------------------------------------------------------
if __name__ == '__main__':
    main()
