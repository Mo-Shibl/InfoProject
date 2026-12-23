import os
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

CHARTS_DIR = "reports"


def save(fig, filename):
    os.makedirs(CHARTS_DIR, exist_ok=True)
    path = os.path.join(CHARTS_DIR, filename)
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return path


def bar_chart(results, column, title, ylabel, filename):
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.bar(results["RAID"], results[column])
    ax.set_title(title)
    ax.set_xlabel("RAID Level")
    ax.set_ylabel(ylabel)
    ax.grid(axis="y", alpha=0.3)
    return save(fig, filename)


def performance_charts(results):
    paths = [
        bar_chart(results, "IOPS_effective", "Effective IOPS by RAID Level", "Effective IOPS", "raid_iops.png"),
        bar_chart(results, "TotalTime_s", "Total Simulation Time by RAID Level", "Time (seconds)", "raid_total_time.png"),
        bar_chart(results, "Throughput_MBps", "Throughput by RAID Level", "Throughput (MB/s)", "raid_throughput.png"),
        bar_chart(results, "UsableCapacity_GB", "Usable Capacity by RAID Level", "Usable Capacity (GB)", "raid_usable_capacity.png"),
    ]

    x = range(len(results))
    width = 0.38
    fig, ax = plt.subplots(figsize=(10, 5))
    ax.bar([v - width / 2 for v in x], results["ReadTime_s"], width=width, label="Read Time")
    ax.bar([v + width / 2 for v in x], results["WriteTime_s"], width=width, label="Write Time")
    ax.set_xticks(list(x))
    ax.set_xticklabels(results["RAID"])
    ax.set_title("Read vs Write Time by RAID Level")
    ax.set_xlabel("RAID Level")
    ax.set_ylabel("Time (seconds)")
    ax.legend()
    ax.grid(axis="y", alpha=0.3)
    paths.append(save(fig, "raid_read_write_time.png"))
    return paths
