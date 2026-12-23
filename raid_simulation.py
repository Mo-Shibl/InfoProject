"""Threaded RAID 0, 1, 5, 6, 10 simulation."""
from concurrent.futures import ThreadPoolExecutor
import os
import time
import threading


def check_disks(raid_level, num_disks):
    minimum = {"RAID 0": 2, "RAID 1": 2, "RAID 5": 3, "RAID 6": 4, "RAID 10": 4}
    if num_disks < minimum[raid_level]:
        return False
    if raid_level == "RAID 10" and num_disks % 2 != 0:
        return False
    return True


def read_blocks(filename, block_size_kb, max_blocks):
    """Read blocks concurrently, preserving order and padding the final block."""
    block_size = block_size_kb * 1024
    if block_size <= 0:
        raise ValueError("block_size_kb must be positive")

    file_size = os.path.getsize(filename)
    block_count = min((file_size + block_size - 1) // block_size, max_blocks)
    if block_count <= 0:
        return []

    worker_count = min(32, block_count)
    partition_size = (block_count + worker_count - 1) // worker_count
    partitions = [
        (start, min(start + partition_size, block_count))
        for start in range(0, block_count, partition_size)
    ]

    def read_partition(bounds):
        start, end = bounds
        blocks = []
        with open(filename, "rb") as f:
            f.seek(start * block_size)
            for _ in range(start, end):
                raw_block = f.read(block_size)
                if not raw_block:
                    break
                block = raw_block.decode("latin-1")
                blocks.append(block + "\0" * (block_size - len(block)))
        return blocks

    with ThreadPoolExecutor(max_workers=len(partitions)) as executor:
        return [
            block
            for partition in executor.map(read_partition, partitions)
            for block in partition
        ]


def to_bits(text):
    return "".join("{0:08b}".format(ord(c)) for c in text)


def to_text(bits):
    return "".join(chr(int(bits[i:i+8], 2)) for i in range(0, len(bits), 8))


def xor(a, b):
    return ''.join('1' if x != y else '0' for x, y in zip(a, b))


def xor_blocks(blocks):
    result = to_bits(blocks[0])
    for block in blocks[1:]:
        result = xor(result, to_bits(block))
    return to_text(result)


def strip_data_to_disks(data_blocks, num_disks, raid_level):
    """Each disk is a list of (kind, block). D = data, P and Q = parity."""
    disks = [[] for _ in range(num_disks)]

    if raid_level == "RAID 0":
        for i, block in enumerate(data_blocks):
            disks[i % num_disks].append(("D", block))

    elif raid_level == "RAID 1":
        for block in data_blocks:
            for disk in disks:
                disk.append(("D", block))

    elif raid_level == "RAID 10":
        pairs = num_disks // 2
        for i, block in enumerate(data_blocks):
            first = (i % pairs) * 2
            disks[first].append(("D", block))
            disks[first + 1].append(("D", block))

    else:
        parity_count = 1
        if raid_level == "RAID 6":
            parity_count = 2
        data_count = num_disks - parity_count
        stripe = 0
        for start in range(0, len(data_blocks), data_count):
            group = data_blocks[start:start+data_count]
            while len(group) < data_count:
                group.append("\0" * len(data_blocks[0]))
            parity = xor_blocks(group)
            # Q is a simplified copy of P (real RAID 6 uses Reed-Solomon)
            items = [("D", block) for block in group]
            items.append(("P", parity))
            if raid_level == "RAID 6":
                items.append(("Q", parity))
            # Rotate parity across the disks
            for i, item in enumerate(items):
                disks[(i + stripe) % num_disks].append(item)
            stripe = stripe + 1

    return disks


def create_virtual_disks(num_disks, base_path):
    for i in range(num_disks):
        os.makedirs(os.path.join(base_path, "disk" + str(i)), exist_ok=True)


def block_path(base_path, disk_id, index):
    return os.path.join(base_path, "disk" + str(disk_id), "block_" + str(index) + ".txt")


def save_block(path, block):
    with open(path, "w", encoding="latin-1", newline="") as f:
        f.write(block)


def load_block(path):
    with open(path, "r", encoding="latin-1", newline="") as f:
        return f.read()


def simulate_write(disk_id, disk, service_time_ms, base_path, logs):
    """Thread target: write all blocks of one disk."""
    for index, item in enumerate(disk):
        time.sleep(service_time_ms / 1000)
        save_block(block_path(base_path, disk_id, index), item[1])
    logs.append("Disk " + str(disk_id) + " wrote " + str(len(disk)) + " blocks")


def simulate_read(disk_id, indexes, service_time_ms, base_path, logs):
    """Thread target: read the requested blocks of one disk."""
    for index in indexes:
        time.sleep(service_time_ms / 1000)
        load_block(block_path(base_path, disk_id, index))
    logs.append("Disk " + str(disk_id) + " read " + str(len(indexes)) + " blocks")


def run_threads(threads):
    for t in threads:
        t.start()
    for t in threads:
        t.join()


def get_read_indexes(disks, disk_id, raid_level):
    indexes = []
    for index, item in enumerate(disks[disk_id]):
        if raid_level == "RAID 1":
            if index % len(disks) == disk_id:
                indexes.append(index)
        elif raid_level == "RAID 10":
            if index % 2 == disk_id % 2:
                indexes.append(index)
        elif item[0] == "D":
            indexes.append(index)
    return indexes


def run_simulation(raid_level, data_blocks, num_disks, service_time_ms, base_path):
    """Run write then read using one thread per disk."""
    create_virtual_disks(num_disks, base_path)
    logs = []

    start = time.time()
    disks = strip_data_to_disks(data_blocks, num_disks, raid_level)
    threads = []
    for i in range(num_disks):
        threads.append(threading.Thread(target=simulate_write,
                       args=(i, disks[i], service_time_ms, base_path, logs)))
    run_threads(threads)
    write_time = time.time() - start

    start = time.time()
    threads = []
    for i in range(num_disks):
        indexes = get_read_indexes(disks, i, raid_level)
        threads.append(threading.Thread(target=simulate_read,
                       args=(i, indexes, service_time_ms, base_path, logs)))
    run_threads(threads)
    read_time = time.time() - start

    total_time = write_time + read_time
    total_ios = len(data_blocks) * 2
    size_mb = total_ios * len(data_blocks[0]) / (1024 * 1024)

    result = {
        "RAID": raid_level,
        "ReadTime_s": read_time,
        "WriteTime_s": write_time,
        "TotalTime_s": total_time,
        "IOPS_effective": total_ios / total_time,
        "Throughput_MBps": size_mb / total_time
    }
    return result, disks, logs


def simulate_rebuild(failed_disk_id, disks, raid_level, service_time_ms, base_path):
    """Rebuild one failed disk. Returns (success, rebuild_time)."""
    if raid_level == "RAID 0":
        return False, 0

    create_virtual_disks(len(disks), base_path)
    success = True
    start = time.time()

    for index, item in enumerate(disks[failed_disk_id]):
        kind = item[0]
        if raid_level == "RAID 1":
            source = (failed_disk_id + 1) % len(disks)
            block = load_block(block_path(base_path, source, index))
        elif raid_level == "RAID 10":
            if failed_disk_id % 2 == 0:
                source = failed_disk_id + 1
            else:
                source = failed_disk_id - 1
            block = load_block(block_path(base_path, source, index))
        else:
            others = []
            for i in range(len(disks)):
                other_kind = disks[i][index][0]
                if i == failed_disk_id or other_kind == "Q":
                    continue
                if kind == "Q" and other_kind == "P":
                    continue
                others.append(load_block(block_path(base_path, i, index)))
            block = xor_blocks(others)

        time.sleep(service_time_ms / 1000)
        save_block(block_path(base_path, failed_disk_id, index), block)
        if block != item[1]:
            success = False

    return success, time.time() - start
