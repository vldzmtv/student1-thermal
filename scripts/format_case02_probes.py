#!/usr/bin/env python3
"""Convert Case 02 wide probe CSV into the required long format."""

import csv
import math
import os
from pathlib import Path

SOURCE = Path("cases/02_rosenthal_plate/results/probes.csv")
OUTPUT = Path("out/s1-p01-base-m01-v1/probes.csv")
TEMP = OUTPUT.with_suffix(".csv.tmp")

PROBES = {
    "P01": (0.0200, 0.0000, 0.01595),
    "P02": (0.0200, 0.0000, 0.01550),
    "P03": (0.0200, 0.0000, 0.01500),
    "P04": (0.0200, 0.0000, 0.01400),
    "P05": (0.0200, 0.0000, 0.01200),
    "P06": (0.0200, 0.0015, 0.01595),
    "P07": (0.0200, 0.0030, 0.01595),
    "P08": (0.0200, 0.0000, 0.00800),
    "P09": (0.0100, 0.0000, 0.01595),
    "P10": (0.0300, 0.0000, 0.01595),
    "P11": (0.0380, 0.0000, 0.01595),
    "P12": (0.0200, 0.0000, 0.00050),
}

EXPECTED_HEADER = ["time_s"] + [f"{p}_K" for p in PROBES]
OUTPUT_HEADER = ["time_s", "probe_id", "x_m", "y_m", "z_m", "T_K"]
EXPECTED_ROWS = 200_000

if not SOURCE.is_file():
    raise FileNotFoundError(SOURCE)

if OUTPUT.exists() or TEMP.exists():
    raise FileExistsError(
        f"Output or temporary file already exists: {OUTPUT} / {TEMP}"
    )

rows = 0
previous_time = -math.inf
first_time = None
last_time = None

try:
    with SOURCE.open("r", newline="") as src, TEMP.open(
        "w", newline=""
    ) as dst:
        reader = csv.reader(src)
        writer = csv.writer(dst, lineterminator="\n")

        header = next(reader)
        if header != EXPECTED_HEADER:
            raise ValueError(f"Unexpected source header: {header}")

        writer.writerow(OUTPUT_HEADER)

        for row in reader:
            if len(row) != 13:
                raise ValueError(
                    f"Row {rows + 2}: expected 13 columns, got {len(row)}"
                )

            time_s = float(row[0])
            if not math.isfinite(time_s) or time_s <= previous_time:
                raise ValueError(
                    f"Invalid or non-increasing time at row {rows + 2}: {time_s}"
                )

            temperatures = [float(value) for value in row[1:]]
            if not all(math.isfinite(value) for value in temperatures):
                raise ValueError(f"Non-finite temperature at row {rows + 2}")

            if first_time is None:
                first_time = time_s
            last_time = time_s
            previous_time = time_s

            for (probe_id, (x, y, z)), temperature in zip(
                PROBES.items(), row[1:]
            ):
                writer.writerow([
                    row[0],
                    probe_id,
                    f"{x:.5f}",
                    f"{y:.5f}",
                    f"{z:.5f}",
                    temperature,
                ])

            rows += 1

    if rows != EXPECTED_ROWS:
        raise ValueError(f"Expected {EXPECTED_ROWS} time rows, got {rows}")

    if not math.isclose(first_time, 0.0001, abs_tol=1e-12):
        raise ValueError(f"Unexpected first time: {first_time}")

    if not math.isclose(last_time, 20.0, abs_tol=1e-9):
        raise ValueError(f"Unexpected last time: {last_time}")

    os.replace(TEMP, OUTPUT)

except Exception:
    TEMP.unlink(missing_ok=True)
    raise

print("Conversion successful")
print(f"Source time rows: {rows:,}")
print(f"Probe records:    {rows * len(PROBES):,}")
print(f"Time range:       {first_time} .. {last_time} s")
print(f"Probe count:      {len(PROBES)}")
print(f"Output:           {OUTPUT}")
