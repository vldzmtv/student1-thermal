#!/usr/bin/env python3
import csv
import math
from pathlib import Path

import numpy as np

RUN_ID = "s1-p01-base-m01-v1"
INPUT = Path("out") / RUN_ID / "probes.csv"
OUTPUT = Path("out") / RUN_ID / "metrics.csv"

PROBE_IDS = [f"P{i:02d}" for i in range(1, 13)]
EXPECTED_TIME_ROWS = 200_000
MS_C = 321.9
KELVIN_OFFSET = 273.15


def t_at(t, temperature_c, level_c):
    """Find cooling-branch crossing of a temperature level."""
    i = int(np.argmax(temperature_c))

    # The temperature level was never reached.
    if temperature_c[i] <= level_c:
        return np.nan

    tt = t[i:]
    temp = temperature_c[i:]

    indices = np.where(temp <= level_c)[0]
    if indices.size == 0:
        return np.nan

    j = int(indices[0])
    if j == 0:
        return float(tt[0])

    Th, Tl = temp[j - 1], temp[j]
    th, tl = tt[j - 1], tt[j]

    return float(th + (Th - level_c) * (tl - th) / (Th - Tl))


def calculate_metrics(t, temperature_k):
    temperature_c = temperature_k - KELVIN_OFFSET

    peak_index = int(np.argmax(temperature_c))
    peak_c = float(temperature_c[peak_index])
    peak_time = float(t[peak_index])

    dTdt = np.gradient(temperature_c, t)

    t800 = t_at(t, temperature_c, 800.0)
    t500 = t_at(t, temperature_c, 500.0)
    t1150 = t_at(t, temperature_c, 1150.0)
    t1000 = t_at(t, temperature_c, 1000.0)
    t300 = t_at(t, temperature_c, 300.0)
    t_ms = t_at(t, temperature_c, MS_C)

    rate800 = (
        float(-np.interp(t800, t, dTdt))
        if math.isfinite(t800) else np.nan
    )
    rate300 = (
        float(-np.interp(t300, t, dTdt))
        if math.isfinite(t300) else np.nan
    )

    min_after_ms = (
        float(temperature_k[t >= t_ms].min())
        if math.isfinite(t_ms) else np.nan
    )

    return {
        "T_peak_K": peak_c + KELVIN_OFFSET,
        "t_peak_s": peak_time,
        "t85_s": t500 - t800,
        "t_1150_1000_s": t1000 - t1150,
        "coolrate_800_K_s": rate800,
        "coolrate_300_K_s": rate300,
        "T_min_after_Ms": min_after_ms,
    }


def main():
    if not INPUT.is_file():
        raise FileNotFoundError(INPUT)
    if OUTPUT.exists():
        raise FileExistsError(
            f"{OUTPUT} already exists; refusing to overwrite it"
        )

    times = np.empty(EXPECTED_TIME_ROWS, dtype=np.float64)
    temperatures = np.empty(
        (len(PROBE_IDS), EXPECTED_TIME_ROWS), dtype=np.float64
    )

    with INPUT.open(newline="") as f:
        reader = csv.DictReader(f)
        expected_header = [
            "time_s", "probe_id", "x_m", "y_m", "z_m", "T_K"
        ]
        if reader.fieldnames != expected_header:
            raise ValueError(f"Unexpected CSV header: {reader.fieldnames}")

        row_count = 0

        for time_index in range(EXPECTED_TIME_ROWS):
            for probe_index, expected_probe in enumerate(PROBE_IDS):
                row = next(reader, None)
                if row is None:
                    raise ValueError("Unexpected end of probes.csv")

                probe_id = row["probe_id"]
                if probe_id != expected_probe:
                    raise ValueError(
                        f"Unexpected probe order at time row {time_index}: "
                        f"{probe_id}, expected {expected_probe}"
                    )

                time_s = float(row["time_s"])
                temp_k = float(row["T_K"])

                if not math.isfinite(time_s) or not math.isfinite(temp_k):
                    raise ValueError(f"Non-finite value at record {row_count}")

                if probe_index == 0:
                    times[time_index] = time_s
                elif not math.isclose(
                    time_s, times[time_index], rel_tol=0.0, abs_tol=1e-12
                ):
                    raise ValueError(
                        f"Time mismatch at time row {time_index}"
                    )

                temperatures[probe_index, time_index] = temp_k
                row_count += 1

        if next(reader, None) is not None:
            raise ValueError("Unexpected extra records in probes.csv")

    if not np.all(np.diff(times) > 0):
        raise ValueError("Time values are not strictly increasing")

    if not np.all(np.isfinite(temperatures)):
        raise ValueError("Temperature array contains non-finite values")

    rows = []
    for probe_index, probe_id in enumerate(PROBE_IDS):
        metrics = calculate_metrics(times, temperatures[probe_index])
        rows.append({"run_id": RUN_ID, "probe_id": probe_id, **metrics})

    fields = [
        "run_id",
        "probe_id",
        "T_peak_K",
        "t_peak_s",
        "t85_s",
        "t_1150_1000_s",
        "coolrate_800_K_s",
        "coolrate_300_K_s",
        "T_min_after_Ms",
    ]

    with OUTPUT.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({
                key: (
                    value if isinstance(value, str)
                    else f"{value:.10g}" if math.isfinite(value)
                    else "nan"
                )
                for key, value in row.items()
            })

    print("Metrics calculation: PASS")
    print("Probe records read:", row_count)
    print("Time range:", times[0], "..", times[-1], "s")
    print("Probe count:", len(PROBE_IDS))
    print("Output:", OUTPUT)
    print()
    print("Probe metrics:")
    for row in rows:
        print(
            row["probe_id"],
            f"T_peak={row['T_peak_K']:.2f} K,",
            f"t_peak={row['t_peak_s']:.4f} s,",
            f"t8/5={row['t85_s']:.6g} s"
        )


if __name__ == "__main__":
    main()
