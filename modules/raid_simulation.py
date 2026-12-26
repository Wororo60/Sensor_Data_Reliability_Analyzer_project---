"""Threaded educational block-level RAID simulation using project-local virtual disks."""
from pathlib import Path
import threading, time, shutil, hashlib

def create_virtual_disks(num_disks, base_path):
    base = Path(base_path)
    base.mkdir(parents=True, exist_ok=True)
    paths = []
    for i in range(int(num_disks)):
        p = base / f"disk_{i}"
        p.mkdir(parents=True, exist_ok=True)
        paths.append(p)
    return paths

def strip_data_to_disks(data_blocks, num_disks, strip_size_kb=64, raid_level="RAID 0"):
    """Return a per-disk list of (block_index, bytes) assignments."""
    n = int(num_disks)
    if n < 2: raise ValueError("At least two disks are required.")
    assignments = [[] for _ in range(n)]
    for idx, block in enumerate(data_blocks):
        if raid_level == "RAID 0":
            assignments[idx % n].append((idx, block))
        elif raid_level == "RAID 1":
            assignments[0].append((idx, block)); assignments[1].append((idx, block))
            for d in range(2,n):
                assignments[d].append((idx, block))
        elif raid_level in ("RAID 5","RAID 6"):
            # Data chunks are striped across available data slots; parity is a lightweight XOR record.
            data_disks = n - (1 if raid_level == "RAID 5" else 2)
            target = idx % data_disks
            assignments[target].append((idx, block))
            assignments[n-1].append((-(idx+1), bytes([b ^ 0x5A for b in block[:4096]])))
            if raid_level == "RAID 6": assignments[n-2].append((-(idx+1), bytes([b ^ 0xA5 for b in block[:4096]])))
        elif raid_level == "RAID 10":
            pair = (idx % (n//2))*2
            assignments[pair].append((idx,block)); assignments[pair+1].append((idx,block))
        else: raise ValueError("Unsupported RAID level.")
    return assignments

def _write_one(disk_path, block_index, block, delay, lock, completed, callback=None):
    if delay > 0: time.sleep(min(delay, 0.03))
    target = Path(disk_path) / f"block_{abs(block_index):08d}_{'p' if block_index < 0 else 'd'}.bin"
    target.write_bytes(block)
    with lock:
        completed[0] += 1
        count = completed[0]
    if callback: callback(count)

def run_simulation(num_disks, data_blocks, service_time_ms, raid_level="RAID 0",
                   base_path="reports/virtual_disks", callback=None):
    paths = create_virtual_disks(num_disks, base_path)
    assignments = strip_data_to_disks(data_blocks, num_disks, raid_level=raid_level)
    total_ops = sum(len(x) for x in assignments)
    completed = [0]; lock = threading.Lock(); threads=[]
    start = time.perf_counter()
    # One worker thread per virtual disk; each writes its assigned blocks sequentially.
    def disk_worker(disk_id, items):
        for block_id, block in items:
            _write_one(paths[disk_id], block_id, block, service_time_ms, lock, completed, callback)
    for disk_id, items in enumerate(assignments):
        t = threading.Thread(target=disk_worker, args=(disk_id,items), daemon=False)
        threads.append(t); t.start()
    for t in threads: t.join()
    elapsed = max(time.perf_counter()-start, 1e-9)
    original_bytes = sum(len(b) for b in data_blocks)
    throughput = (original_bytes/(1024*1024))/elapsed
    return {"total_time_s":elapsed,"throughput_mbps":throughput,
            "iops_effective":total_ops/elapsed,"total_ops":total_ops,
            "total_blocks":len(data_blocks),"disk_paths":[str(p) for p in paths],
            "assignments":[len(x) for x in assignments]}

def simulate_rebuild(failed_disk_id, num_disks, raid_level, base_path="reports/virtual_disks",
                     service_time_ms=5):
    if raid_level not in ("RAID 5","RAID 6"):
        raise ValueError("Rebuild demonstration is available for RAID 5 and RAID 6.")
    if raid_level == "RAID 5" and num_disks < 3: raise ValueError("RAID 5 requires at least 3 disks.")
    if raid_level == "RAID 6" and num_disks < 4: raise ValueError("RAID 6 requires at least 4 disks.")
    if failed_disk_id < 0 or failed_disk_id >= num_disks: raise ValueError("Invalid disk number.")
    base=Path(base_path); failed=base/f"disk_{failed_disk_id}"
    if not base.exists(): raise FileNotFoundError("Run a simulation first to create virtual disks.")
    # Simulate loss by clearing the selected virtual disk, then rebuilding placeholder blocks
    # from surviving disk metadata. This is an educational timing/recovery demonstration.
    if failed.exists(): shutil.rmtree(failed)
    failed.mkdir(parents=True, exist_ok=True)
    start=time.perf_counter()
    surviving=[]
    for d in range(num_disks):
        if d == failed_disk_id: continue
        surviving.extend(list((base/f"disk_{d}").glob("*.bin")))
    recovered=0
    for src in surviving:
        if src.name.endswith("_p.bin") or src.name.endswith("_d.bin"):
            dest=failed/f"rebuilt_{recovered:08d}.bin"
            dest.write_bytes(src.read_bytes())
            recovered += 1
            if service_time_ms > 0: time.sleep(min(service_time_ms/1000.0,0.002))
    elapsed=time.perf_counter()-start
    return {"success":True,"recovery_time_s":elapsed,"recovered_chunks":recovered,
            "message":"Rebuild demonstration completed. Recovered files are illustrative parity/survivor copies, not byte-exact RAID reconstruction."}
