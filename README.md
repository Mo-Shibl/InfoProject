# RAID Performance and Disk I/O Analyzer

## Overview

This project is an Information Storage lab application built with Python and Gradio. It combines a theoretical RAID calculator, chunked CSV statistical analysis, multi-threaded virtual RAID simulation (including disk rebuild), and performance visualization charts.

## Key Modules

* **Calculator (`raid_calculations.py`):** Computes rotational latency, transfer time, service time, per-disk IOPS, write penalty, backend disk load, required disk count, and usable capacity for RAID 0, 1, 5, 6, and 10.
* **CSV Analyzer (`data_analysis.py`):** Streams large CSV files in chunks to count rows, measure reading time, report missing values, and compute numeric statistics using Welford-style online aggregation (ignoring `sim_batch` as a batch identifier).
* **Simulator (`raid_simulation.py`):** Validates disk counts, reads data blocks concurrently, stripes or mirrors data with XOR parity (`P` and simplified `Q`), runs per-disk write/read threads on virtual disk files, and rebuilds a failed disk.
* **Charts (`raid_charts.py`):** Generates PNG bar charts for effective IOPS, total time, throughput, usable capacity, and read vs. write time.
* **Web UI (`app.py` / `IS_project.ipynb`):** Provides three Gradio tabs (Calculator, CSV analysis, and Simulation) and exports reports under `reports/`.

## RAID Trade-offs (Discussion Cheat Sheet)

* **RAID 0:** Highest capacity and speed, no fault tolerance, write penalty 1.
* **RAID 1:** Full mirroring for simple redundancy, half capacity (for two disks in the calculator formula), write penalty 2.
* **RAID 5:** Single-disk fault tolerance with rotating parity, `(N - 1)` usable capacity, higher write penalty (4).
* **RAID 6:** Dual-disk fault tolerance, `(N - 2)` usable capacity, highest write penalty (6).
* **RAID 10:** Mirrored stripes for high IOPS and fault tolerance, requires an even number of disks (minimum 4), write penalty 2.

## Outputs

* **Reports:** `numeric_statistics.csv`, `missing_values.csv`, `RAID_Report.csv`, and `raid_performance.csv`.
* **Visuals:** Saved PNG charts under `charts/` and displayed in the Gradio interface.