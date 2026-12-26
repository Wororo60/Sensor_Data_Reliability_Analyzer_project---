# Sensor Data Reliability Analyzer

A Python/Tkinter educational simulator for sensor datasets and RAID storage performance.

## Features
- Load CSV/TXT files or a folder of files and inspect metadata.
- Clean missing numeric sensor values using column means.
- Calculate rotational latency, transfer time, service time, disk IOPS, RAID write penalty, disk load and usable capacity.
- Simulate threaded block-level read/write operations on virtual disks for RAID 0, 1, 5, 6 and 10.
- Run a simplified parity rebuild demonstration for RAID 5/6.
- Store runs in a Pandas DataFrame, display charts, and export CSV/TXT/JSON/PNG reports.

## Requirements
Python 3.8+ recommended. Tkinter is included with most Python installations.

Install dependencies:
```bash
python -m pip install -r requirements.txt
```

## Run
From this folder:
```bash
python run.py
```

The default dataset is `data/sample_dataset.csv`. Use **Load Dataset** to select another CSV/TXT file or a folder.

## Important simulation note
This is a teaching simulation. Virtual disk folders are created under this project in `reports/virtual_disks`; no physical disks or host partitions are modified. Timings are modeled and depend on your computer. RAID 5/6 parity is represented by a simplified XOR demonstration for small chunks, not a production RAID implementation.

## Suggested demo
1. Load `data/sample_dataset.csv`.
2. Select RAID 5, 4 disks, 100 GB per disk, 7200 RPM, 8 ms seek, 100 MB/s transfer.
3. Click **Run Calculation**.
4. Click **Run Simulation**.
5. Open Graph and Data tabs.
6. For RAID 5/6, click **Simulate Failure / Rebuild**.
7. Click **Export Report**.

## Project structure
- `run.py`: GUI entry point.
- `modules/raid_calculations.py`: theoretical calculations.
- `modules/raid_simulation.py`: virtual disk and threaded simulation.
- `modules/data_analysis.py`: CSV handling, cleaning and run history.
- `modules/visualization.py`: Matplotlib charts.
- `data/`: sample sensor dataset and log.
- `docs/`: project documentation.

## Educational assumptions
- Average rotational latency = half a rotation = `30000 / RPM` milliseconds.
- Transfer time = IO bytes / (transfer MB/s × 1024²) × 1000.
- Service time = seek + rotational latency + transfer time.
- RAID write penalties used: RAID 0=1, RAID 1=2, RAID 5=4, RAID 6=6, RAID 10=2.
- Simplified usable capacity: RAID 0=N×S, RAID 1=S, RAID 5=(N−1)×S, RAID 6=(N−2)×S, RAID 10=floor(N/2)×S.
- Disk load is estimated as `total_iops × (read_ratio + write_ratio × write_penalty) / num_disks`.
