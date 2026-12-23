"""RAID calculator functions."""

def rotational_latency_ms(rpm):
    """Average rotational latency = half a revolution."""
    return 0.5 * (60000 / rpm)


def transfer_time_ms(io_size_bytes, transfer_rate_MBps):
    return (io_size_bytes / (transfer_rate_MBps * 1024 * 1024)) * 1000


def service_time_ms(seek_ms, rpm, io_size_bytes, transfer_rate_MBps):
    latency = rotational_latency_ms(rpm)
    transfer = transfer_time_ms(io_size_bytes, transfer_rate_MBps)
    return seek_ms + latency + transfer


def iops_from_service_time(service_time_ms_value):
    return 1000 / service_time_ms_value


def write_penalty(raid_level):
    penalties = {
        "RAID 0": 1,
        "RAID 1": 2,
        "RAID 5": 4,
        "RAID 6": 6,
        "RAID 10": 2
    }
    return penalties[raid_level]


def disk_load(total_iops, read_ratio, write_ratio, raid_level):
    penalty = write_penalty(raid_level)
    return (total_iops * read_ratio) + (total_iops * write_ratio * penalty)


def usable_capacity_gb(num_disks, disk_size_gb, raid_level):
    if raid_level == "RAID 0":
        return num_disks * disk_size_gb
    elif raid_level == "RAID 1":
        return disk_size_gb
    elif raid_level == "RAID 5":
        return (num_disks - 1) * disk_size_gb
    elif raid_level == "RAID 6":
        return (num_disks - 2) * disk_size_gb
    else:
        return (num_disks // 2) * disk_size_gb


def round_up(value):
    number = int(value)
    if number < value:
        number = number + 1
    return number


def disks_for_capacity(required_gb, disk_size_gb):
    return round_up(required_gb / disk_size_gb)


def disks_for_performance(required_iops, iops_per_disk, utilize=100):
    return round_up(required_iops / (iops_per_disk * utilize / 100))
