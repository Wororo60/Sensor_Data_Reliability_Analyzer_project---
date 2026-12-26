"""Theoretical RAID and disk I/O calculations."""
import math

WRITE_PENALTIES = {"RAID 0": 1, "RAID 1": 2, "RAID 5": 4, "RAID 6": 6, "RAID 10": 2}

def rotational_latency_ms(rpm):
    if rpm <= 0: raise ValueError("RPM must be greater than zero.")
    return 30000.0 / float(rpm)

def transfer_time_ms(io_size_bytes, transfer_rate_MBps):
    if io_size_bytes < 0 or transfer_rate_MBps <= 0:
        raise ValueError("IO size must be non-negative and transfer rate positive.")
    return (float(io_size_bytes) / (float(transfer_rate_MBps) * 1024 * 1024)) * 1000.0

def service_time_ms(seek_ms, rpm, io_size_bytes, transfer_rate_MBps):
    if seek_ms < 0: raise ValueError("Seek time cannot be negative.")
    return float(seek_ms) + rotational_latency_ms(rpm) + transfer_time_ms(io_size_bytes, transfer_rate_MBps)

def iops_from_service_time(service_time_ms):
    if service_time_ms <= 0: raise ValueError("Service time must be positive.")
    return 1000.0 / float(service_time_ms)

def write_penalty(raid_level):
    try: return WRITE_PENALTIES[raid_level]
    except KeyError: raise ValueError(f"Unsupported RAID level: {raid_level}")

def disk_load(total_iops, read_ratio, write_ratio, raid_level, num_disks=1):
    if total_iops < 0 or num_disks < 1: raise ValueError("IOPS must be non-negative and disk count positive.")
    if not (0 <= read_ratio <= 1 and 0 <= write_ratio <= 1):
        raise ValueError("Read/write ratios must be between 0 and 1.")
    if abs(read_ratio + write_ratio - 1.0) > 1e-6:
        raise ValueError("Read ratio + write ratio must equal 1.")
    return float(total_iops) * (read_ratio + write_ratio * write_penalty(raid_level)) / int(num_disks)

def usable_capacity_gb(num_disks, disk_size_gb, raid_level):
    n, size = int(num_disks), float(disk_size_gb)
    if n < 2 or size <= 0: raise ValueError("At least 2 disks and positive disk size are required.")
    if raid_level == "RAID 0": return n * size
    if raid_level == "RAID 1": return size
    if raid_level == "RAID 5":
        if n < 3: raise ValueError("RAID 5 requires at least 3 disks.")
        return (n - 1) * size
    if raid_level == "RAID 6":
        if n < 4: raise ValueError("RAID 6 requires at least 4 disks.")
        return (n - 2) * size
    if raid_level == "RAID 10":
        if n < 4 or n % 2: raise ValueError("RAID 10 requires an even number of at least 4 disks.")
        return (n // 2) * size
    raise ValueError(f"Unsupported RAID level: {raid_level}")

def disks_for_capacity(required_gb, disk_size_gb):
    if required_gb <= 0 or disk_size_gb <= 0: raise ValueError("Capacities must be positive.")
    return int(math.ceil(required_gb / disk_size_gb))

def disks_for_performance(required_iops, iops_per_disk):
    if required_iops < 0 or iops_per_disk <= 0: raise ValueError("Required IOPS must be non-negative and per-disk IOPS positive.")
    return int(math.ceil(required_iops / iops_per_disk))
