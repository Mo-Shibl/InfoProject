import os
import tempfile

TEMP_DIR = os.path.join(os.getcwd(), "tmp")
os.makedirs(TEMP_DIR, exist_ok=True)
os.environ["GRADIO_TEMP_DIR"] = TEMP_DIR
tempfile.tempdir = TEMP_DIR

import gradio as gr
import matplotlib
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from modules import raid_calculations as calc
from modules import raid_simulation as sim
from modules import data_analysis as da
from modules import visualization as charts

ALL_LEVELS = ["RAID 0", "RAID 1", "RAID 5", "RAID 6", "RAID 10"]
REPORTS_DIR = "reports"


def calculator(level, n, disk_gb, rpm, seek, rate, io_kb, total_iops, read_pct):
    n = int(n)
    if not sim.check_disks(level, n):
        raise gr.Error(f"The number of disks ({n}) is not valid for {level}")

    st = calc.service_time_ms(seek, rpm, io_kb * 1024, rate)
    iops = calc.iops_from_service_time(st)
    r = read_pct / 100

    rows = []
    for lv in ALL_LEVELS:
        if sim.check_disks(lv, n):
            backend = calc.disk_load(total_iops, r, 1 - r, lv)
            rows.append([lv, round(backend, 1), round(backend / (n * iops) * 100, 1),
                         calc.usable_capacity_gb(n, disk_gb, lv)])
    table = pd.DataFrame(rows, columns=["RAID", "Backend IOPS", "Disk load (%)", "Usable (GB)"])

    mine = table[table["RAID"] == level].iloc[0]
    needed = calc.disks_for_performance(mine["Backend IOPS"], iops)

    load = mine["Disk load (%)"]
    color = "#22B07D" if load < 70 else ("#F5A524" if load < 100 else "#EF5B5B")
    fig, ax = plt.subplots()
    ax.bar([f"D{i + 1}" for i in range(n)], [load] * n, color=color)
    ax.axhline(100, color="gray", linestyle="--", linewidth=1)
    ax.set_title(f"Load per disk ({level}, {n} disks)")
    ax.set_ylabel("Disk load (%)")
    plt.tight_layout()

    return round(st, 2), round(iops, 1), mine["Backend IOPS"], load, mine["Usable (GB)"], needed, table, fig


def analyze(file, chunksize):
    if file is None:
        raise gr.Error("Upload a CSV file first.")
    stats_df, missing_df, info = da.analyze_csv(file, int(chunksize))

    os.makedirs(REPORTS_DIR, exist_ok=True)
    stats_df.to_csv(os.path.join(REPORTS_DIR, "numeric_statistics.csv"), index=False)
    missing_df.to_csv(os.path.join(REPORTS_DIR, "missing_values.csv"), index=False)

    summary = " | ".join(f"**{k}:** {v:,}" if isinstance(v, int) else f"**{k}:** {v}" for k, v in info.items())
    return summary, stats_df, missing_df


def run_simulation(file, levels, n, disk_gb, block_kb, max_blocks, rpm, seek, rate,
                   total_iops, read_pct):
    if file is None:
        raise gr.Error("Upload a CSV file first.")
    n = int(n)
    valid = [lv for lv in levels if sim.check_disks(lv, n)]
    for lv in levels:
        if lv not in valid:
            gr.Warning(f"{lv} is not valid for {n} disks; skipping it.")
    if not valid:
        raise gr.Error("No RAID level is valid for this number of disks.")

    blocks = sim.read_blocks(file, int(block_kb), int(max_blocks))
    if not blocks:
        raise gr.Error("The file is empty.")

    service = calc.service_time_ms(seek, rpm, block_kb * 1024, rate)
    r = read_pct / 100
    rows = []
    for run_id, level in enumerate(valid, start=1):
        path = os.path.join(TEMP_DIR, "virtual_disks", level.replace(" ", "_"))
        result, disks, logs = sim.run_simulation(level, blocks, n, service, path)
        row = {
            "RunID": run_id, "RAID": level, "NumDisks": n, "DiskSize_GB": disk_gb,
            "BlockSizeKB": block_kb, "TotalBlocks": len(blocks),
            "ReadTime_s": result["ReadTime_s"], "WriteTime_s": result["WriteTime_s"],
            "TotalTime_s": result["TotalTime_s"], "IOPS_effective": result["IOPS_effective"],
            "Throughput_MBps": result["Throughput_MBps"],
            "UsableCapacity_GB": calc.usable_capacity_gb(n, disk_gb, level),
            "DiskLoad_IOPS": calc.disk_load(total_iops, r, 1 - r, level),
        }
        rows.append(row)
    results = pd.DataFrame(rows)

    os.makedirs(REPORTS_DIR, exist_ok=True)
    results.to_csv(os.path.join(REPORTS_DIR, "RAID_Report.csv"), index=False)

    performance = pd.DataFrame({
        "RAID Type": results["RAID"],
        "Read Time": results["ReadTime_s"],
        "Write Time": results["WriteTime_s"],
        "Total IOPS": results["IOPS_effective"],
    })
    performance.to_csv(os.path.join(REPORTS_DIR, "raid_performance.csv"), index=False)

    images = charts.performance_charts(results)
    return results, images, os.path.join(REPORTS_DIR, "raid_performance.csv")


def read_log():
    path = os.path.join(REPORTS_DIR, "raid_performance.csv")
    if not os.path.exists(path):
        raise gr.Error("raid_performance.csv does not exist yet; run the simulation first.")
    return pd.read_csv(path)


with gr.Blocks() as demo:
    gr.Markdown("# RAID Project\nInformation Storage - RAID calculator, CSV analysis and simulation")

    with gr.Tab("Calculator"):
        with gr.Row():
            with gr.Column():
                level = gr.Radio(ALL_LEVELS, value="RAID 5", label="RAID level")
                n = gr.Number(4, label="Number of disks")
                disk_gb = gr.Number(1000, label="Disk capacity (GB)")
                rpm = gr.Number(7200, label="RPM")
                seek = gr.Number(9, label="Seek time (ms)")
                rate = gr.Number(150, label="Transfer rate (MB/s)")
                io_kb = gr.Number(4, label="I/O size (KB)")
                total_iops = gr.Slider(0, 1000, value=200, label="Total IOPS needed")
                read_pct = gr.Slider(0, 100, value=70, label="Read %")
                calc_btn = gr.Button("Calculate", variant="primary")
            with gr.Column():
                o_st = gr.Number(label="Service time (ms)")
                o_iops = gr.Number(label="IOPS per disk")
                o_backend = gr.Number(label="Backend IOPS (after write penalty)")
                o_load = gr.Number(label="Disk load (%)")
                o_usable = gr.Number(label="Usable capacity (GB)")
                o_need = gr.Number(label="Disks needed for this IOPS")
                o_plot = gr.Plot(label="Load per disk")
                o_table = gr.Dataframe(label="All RAID levels")

        calc_inputs = [level, n, disk_gb, rpm, seek, rate, io_kb, total_iops, read_pct]
        calc_outputs = [o_st, o_iops, o_backend, o_load, o_usable, o_need, o_table, o_plot]
        calc_btn.click(calculator, calc_inputs, calc_outputs)

        gr.Examples(
            examples=[
                ["RAID 0", 4, 1000, 7200, 9, 150, 4, 200, 70],
                ["RAID 1", 4, 1000, 7200, 9, 150, 4, 200, 70],
                ["RAID 5", 6, 1000, 7200, 9, 150, 4, 200, 70],
                ["RAID 5", 4, 1000, 15000, 4, 200, 8, 250, 30],
            ],
            inputs=calc_inputs, outputs=calc_outputs, fn=calculator,
            run_on_click=True, cache_examples=False,
        )

    with gr.Tab("CSV analysis"):
        a_file = gr.File(label="CSV file", type="filepath")
        a_chunk = gr.Number(1000, label="Chunk size (rows)")
        a_btn = gr.Button("Analyze", variant="primary")
        a_info = gr.Markdown()
        a_stats = gr.Dataframe(label="Numeric statistics")
        a_missing = gr.Dataframe(label="Missing values")
        a_btn.click(analyze, [a_file, a_chunk], [a_info, a_stats, a_missing])

    with gr.Tab("Simulation"):
        with gr.Row():
            with gr.Column():
                f_file = gr.File(label="CSV file", type="filepath")
                f_levels = gr.CheckboxGroup(ALL_LEVELS, value=["RAID 0", "RAID 1", "RAID 5"], label="RAID levels")
                f_n = gr.Number(4, label="Number of disks")
                f_gb = gr.Number(200, label="Disk size (GB)")
                f_block = gr.Number(64, label="Block size (KB)")
                f_max = gr.Number(24, label="Max blocks to read")
                with gr.Accordion("Disk specs and workload", open=False):
                    f_rpm = gr.Number(15000, label="RPM")
                    f_seek = gr.Number(5, label="Seek time (ms)")
                    f_rate = gr.Number(100, label="Transfer rate (MB/s)")
                    f_iops = gr.Number(1200, label="Total IOPS needed")
                    f_read = gr.Slider(0, 100, value=67, label="Read %")
                f_btn = gr.Button("Run simulation", variant="primary")
            with gr.Column():
                f_table = gr.Dataframe(label="RAID report")
                f_file_out = gr.File(label="raid_performance.csv")
                f_load_btn = gr.Button("Read raid_performance.csv")
        f_gallery = gr.Gallery(label="Charts (PNG)", columns=3)
        f_btn.click(run_simulation,
                    [f_file, f_levels, f_n, f_gb, f_block, f_max, f_rpm, f_seek, f_rate, f_iops, f_read],
                    [f_table, f_gallery, f_file_out])
        f_load_btn.click(read_log, outputs=f_table)

demo.launch(theme=gr.themes.Soft(primary_hue="indigo"))
