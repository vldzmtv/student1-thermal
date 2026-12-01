#!/usr/bin/env python3
"""Assemble canonical OpenFOAM grid samples into the S1 grid_T.npz format."""

import argparse
from pathlib import Path
import sys
import numpy as np


def load_csv(path):
    if not path.is_file():
        raise FileNotFoundError(f"Required file not found: {path}")
    return np.loadtxt(path, delimiter=",", skiprows=1)


def find_sample(sample_root, target_time):
    matches = []

    for directory in sample_root.iterdir():
        if not directory.is_dir():
            continue
        try:
            value = float(directory.name)
        except ValueError:
            continue

        if np.isclose(value, target_time, rtol=0.0, atol=5e-8):
            candidate = directory / "canonical_T.xy"
            if candidate.is_file():
                matches.append(candidate)

    if len(matches) != 1:
        raise RuntimeError(
            f"Expected exactly one sample for t={target_time:g} s; "
            f"found {len(matches)}: {matches}"
        )

    return matches[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--case-dir",
        type=Path,
        default=Path(__file__).resolve().parents[1]
        / "cases/02_rosenthal_plate",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("results/grid_T.npz"),
        help="Output path, relative to case directory unless absolute",
    )
    args = parser.parse_args()

    case_dir = args.case_dir.resolve()
    system_dir = case_dir / "system"
    sample_root = case_dir / "postProcessing/gridSample"

    points = load_csv(system_dir / "grid_P01_points.csv")
    times = np.loadtxt(
        system_dir / "times_s1.csv", skiprows=1, dtype=np.float64
    )

    if points.ndim != 2 or points.shape[1] != 4:
        raise ValueError(f"Expected point_id,x,y,z; got {points.shape}")

    point_ids = points[:, 0]
    coords = points[:, 1:4]
    expected_ids = np.arange(len(coords), dtype=np.float64)

    if not np.array_equal(point_ids, expected_ids):
        raise ValueError("point_id sequence is not 0..N-1")

    if times.ndim != 1 or len(times) != 71:
        raise ValueError(f"Expected 71 canonical times, got {times.shape}")

    if len(coords) != 72900:
        raise ValueError(f"Expected 72900 points, got {len(coords)}")

    if not sample_root.is_dir():
        raise FileNotFoundError(f"Sample directory not found: {sample_root}")

    temperature = np.empty((len(times), len(coords)), dtype=np.float32)

    for i, t in enumerate(times):
        sample_path = find_sample(sample_root, float(t))
        sample = np.loadtxt(sample_path)

        if sample.shape != (len(coords), 4):
            raise ValueError(
                f"{sample_path}: expected {(len(coords), 4)}, "
                f"got {sample.shape}"
            )

        if not np.allclose(
            sample[:, :3], coords, rtol=0.0, atol=5e-8
        ):
            delta = np.max(np.abs(sample[:, :3] - coords))
            raise ValueError(
                f"Coordinate/order mismatch in {sample_path}; "
                f"max difference={delta:g} m"
            )

        values = sample[:, 3]
        if not np.all(np.isfinite(values)):
            raise ValueError(f"Non-finite temperatures in {sample_path}")

        temperature[i] = values.astype(np.float32)
        print(
            f"[{i + 1:02d}/{len(times)}] "
            f"t={t:7.4f} s  {sample_path.parent.name}"
        )

    output = args.output
    if not output.is_absolute():
        output = case_dir / output

    output.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        output,
        times_s=times.astype(np.float64),
        T_K=temperature,
    )

    with np.load(output) as archive:
        if archive["times_s"].shape != (71,):
            raise RuntimeError("Written times_s has an unexpected shape")
        if archive["T_K"].shape != (71, 72900):
            raise RuntimeError("Written T_K has an unexpected shape")
        if archive["T_K"].dtype != np.float32:
            raise RuntimeError("Written T_K is not float32")

    print("\nExport successful")
    print(f"Output: {output}")
    print(f"times_s: {len(times)}")
    print(f"T_K: {temperature.shape}, {temperature.dtype}")
    print(
        f"Temperature range: "
        f"{temperature.min():.6f} .. {temperature.max():.6f} K"
    )


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
