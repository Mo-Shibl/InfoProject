import time

import numpy as np
import pandas as pd


def analyze_csv(file_path, chunksize=1000):
    data = pd.read_csv(file_path, nrows=5)

    total_chunks = 0
    total_rows = 0

    start_time = time.perf_counter()

    for chunk in pd.read_csv(file_path, chunksize=chunksize):

        total_chunks += 1
        total_rows += len(chunk)

    end_time = time.perf_counter()

    reading_time = end_time - start_time
    average_access_time = (
        round(reading_time / total_rows * 10_000, 4)
        if total_rows
        else "N/A (no data rows)"
    )

    missing_counts = {}

    for chunk in pd.read_csv(file_path, chunksize=chunksize):

        for col in chunk.columns:

            if col not in missing_counts:
                missing_counts[col] = 0

            missing_counts[col] += chunk[col].isnull().sum()


    missing_values_df = pd.DataFrame({
        "Column": list(missing_counts.keys()),
        "Missing Values": list(missing_counts.values())
    })

    missing_values_df["Missing Percentage"] = (
        missing_values_df["Missing Values"] / total_rows * 100
    ).round(2)

    numeric_stats = {}

    for chunk in pd.read_csv(file_path, chunksize=chunksize):

        numeric_data = chunk.select_dtypes(include=np.number)

        # Exclude sim_batch because it is a batch identifier
        numeric_data = numeric_data.drop(
            columns=["sim_batch"],
            errors="ignore"
        )

        for col in numeric_data.columns:

            # Convert values to float64 to avoid integer overflow
            values = numeric_data[col].dropna().astype(np.float64)

            if values.empty:
                continue

            count = len(values)
            mean = values.mean()
            variance = values.var(ddof=0)

            if col not in numeric_stats:

                numeric_stats[col] = {
                    "Count": count,
                    "Mean": mean,
                    "M2": variance * count,
                    "Min": values.min(),
                    "Max": values.max()
                }

            else:

                old = numeric_stats[col]

                old_count = old["Count"]
                old_mean = old["Mean"]

                new_count = old_count + count

                delta = mean - old_mean

                new_mean = (
                    old_mean + delta * count / new_count
                )

                new_m2 = (
                    old["M2"]
                    + variance * count
                    + delta**2 * old_count * count / new_count
                )

                numeric_stats[col] = {
                    "Count": new_count,
                    "Mean": new_mean,
                    "M2": new_m2,
                    "Min": min(old["Min"], values.min()),
                    "Max": max(old["Max"], values.max())
                }


    statistics = []

    for col, values in numeric_stats.items():

        count = values["Count"]

        variance = values["M2"] / count

        statistics.append({
            "Column": col,
            "Count": count,
            "Mean": values["Mean"],
            "Variance": variance,
            "Standard Deviation": np.sqrt(variance),
            "Minimum": values["Min"],
            "Maximum": values["Max"]
        })


    statistics_df = pd.DataFrame(statistics)

    info = {
        "Rows": total_rows,
        "Columns": len(data.columns),
        "Chunks": total_chunks,
        "Chunk size": chunksize,
        "Reading time (s)": round(reading_time, 2),
        "Average access time per 10,000 rows (s)": average_access_time
    }
    return statistics_df, missing_values_df, info
