#!/usr/bin/env python3

import argparse
import csv
import re
from pathlib import Path

import matplotlib.pyplot as plt


T0 = 423.15
ALPHA = 1.301e-5
LAMBDA = 48.000395
Q0 = 1.0e7

DEFAULT_DEPTH = 0.008
DEFAULT_THRESHOLD = 0.01
DEFAULT_TOLERANCE = 3.0


def read_vector_field(path):
    content = path.read_text()
    content = re.sub(r"/\*.*?\*/", "", content, flags=re.DOTALL)
    content = re.sub(r"//.*?$", "", content, flags=re.MULTILINE)

    match = re.search(
        r"internalField\s+nonuniform\s+List<vector>\s+"
        r"(\d+)\s*\((.*?)\)\s*;",
        content,
        flags=re.DOTALL
    )

    if not match:
        raise ValueError(f"Unsupported vector field format: {path}")

    expected = int(match.group(1))

    values = re.findall(
        r"\(\s*([-+0-9.eE]+)\s+"
        r"([-+0-9.eE]+)\s+"
        r"([-+0-9.eE]+)\s*\)",
        match.group(2)
    )

    if len(values) != expected:
        raise ValueError(
            f"{path}: expected {expected} vectors, got {len(values)}"
        )

    return [tuple(map(float, value)) for value in values]


def read_scalar_field(path):
    content = path.read_text()
    content = re.sub(r"/\*.*?\*/", "", content, flags=re.DOTALL)
    content = re.sub(r"//.*?$", "", content, flags=re.MULTILINE)

    match = re.search(
        r"internalField\s+nonuniform\s+List<scalar>\s+"
        r"(\d+)\s*\((.*?)\)\s*;",
        content,
        flags=re.DOTALL
    )

    if not match:
        raise ValueError(f"Unsupported scalar field format: {path}")

    expected = int(match.group(1))

    values = [
        float(value)
        for value in re.findall(
            r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?",
            match.group(2)
        )
    ]

    if len(values) != expected:
        raise ValueError(
            f"{path}: expected {expected} values, got {len(values)}"
        )

    return values


def analytical_temperature(z, time):
    return T0 + (
        2 * Q0 / LAMBDA
        * (ALPHA * time / 3.141592653589793) ** 0.5
        * __import__("math").exp(-z**2 / (4 * ALPHA * time))
        - Q0 * z / LAMBDA
        * __import__("math").erfc(
            z / (2 * (ALPHA * time) ** 0.5)
        )
    )


def main():
    parser = argparse.ArgumentParser(
        description=(
            "Compare Case 01 OpenFOAM temperatures "
            "with the analytical 1D heat-flux solution."
        )
    )

    parser.add_argument(
        "--case",
        type=Path,
        default=Path("cases/01_flux_1d")
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("results")
    )
    parser.add_argument(
        "--depth",
        type=float,
        default=DEFAULT_DEPTH,
        help="Comparison depth in metres (default: 0.008)"
    )
    parser.add_argument(
        "--threshold",
        type=float,
        default=DEFAULT_THRESHOLD,
        help="Minimum analytical temperature rise fraction for local error"
    )
    parser.add_argument(
        "--tolerance",
        type=float,
        default=DEFAULT_TOLERANCE,
        help="Diagnostic local relative error tolerance in percent"
    )

    args = parser.parse_args()

    case = args.case.resolve()
    output_dir = args.output_dir.resolve()

    if not case.is_dir():
        parser.error(f"Case directory not found: {case}")

    if args.depth <= 0:
        parser.error("--depth must be positive")

    if not 0 <= args.threshold < 1:
        parser.error("--threshold must be between 0 and 1")

    time_dirs = sorted(
        (
            path for path in case.iterdir()
            if path.is_dir()
            and re.fullmatch(r"\d+(?:\.\d*)?(?:[eE][-+]?\d+)?", path.name)
            and (path / "C").is_file()
            and (path / "T").is_file()
        ),
        key=lambda path: float(path.name)
    )

    if not time_dirs:
        parser.error(
            f"No time directories containing both C and T found in {case}"
        )

    summary_rows = []
    comparison_rows = []
    profiles = []

    for time_dir in time_dirs:
        time = float(time_dir.name)

        centres = read_vector_field(time_dir / "C")
        temperatures = read_scalar_field(time_dir / "T")

        if len(centres) != len(temperatures):
            raise ValueError(
                f"Different C and T sizes at time {time}: "
                f"{len(centres)} and {len(temperatures)}"
            )

        data = []

        for centre, numerical in zip(centres, temperatures):
            z = centre[2]

            if 0 <= z <= args.depth:
                analytical = analytical_temperature(z, time)
                absolute_error = abs(numerical - analytical)
                rise = analytical - T0

                data.append({
                    "time_s": time,
                    "z_m": z,
                    "z_mm": z * 1000,
                    "T_openfoam_K": numerical,
                    "T_analytical_K": analytical,
                    "absolute_error_K": absolute_error,
                    "relative_error_percent": (
                        absolute_error / rise * 100 if rise > 0 else 0
                    )
                })

        if not data:
            raise ValueError(
                f"No cell centres inside comparison depth at t={time}"
            )

        max_rise = max(row["T_analytical_K"] - T0 for row in data)

        max_absolute = max(
            row["absolute_error_K"] for row in data
        )

        normalized_error = max_absolute / max_rise * 100

        eligible = [
            row for row in data
            if row["T_analytical_K"] - T0 >= args.threshold * max_rise
        ]

        max_local = max(
            row["relative_error_percent"] for row in eligible
        )

        max_error_row = max(
            data, key=lambda row: row["absolute_error_K"]
        )

        max_local_row = max(
            eligible, key=lambda row: row["relative_error_percent"]
        )

        summary_rows.append({
            "time_s": time,
            "cells_compared": len(data),
            "max_absolute_error_K": max_absolute,
            "normalized_error_percent": normalized_error,
            "max_local_error_percent": max_local,
            "z_max_absolute_error_mm": max_error_row["z_mm"],
            "z_max_local_error_mm": max_local_row["z_mm"]
        })

        comparison_rows.extend(data)
        profiles.append((time, data))

    output_dir.mkdir(parents=True, exist_ok=True)

    comparison_path = output_dir / "case01_comparison.csv"
    summary_path = output_dir / "case01_summary.csv"
    plot_path = output_dir / "case01_comparison.png"

    comparison_fields = [
        "time_s",
        "z_m",
        "z_mm",
        "T_openfoam_K",
        "T_analytical_K",
        "absolute_error_K",
        "relative_error_percent"
    ]

    summary_fields = [
        "time_s",
        "cells_compared",
        "max_absolute_error_K",
        "normalized_error_percent",
        "max_local_error_percent",
        "z_max_absolute_error_mm",
        "z_max_local_error_mm"
    ]

    with comparison_path.open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=comparison_fields)
        writer.writeheader()
        writer.writerows(comparison_rows)

    with summary_path.open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=summary_fields)
        writer.writeheader()
        writer.writerows(summary_rows)

    fig, (ax_profile, ax_error) = plt.subplots(
        2,
        1,
        figsize=(11, 9),
        gridspec_kw={"height_ratios": [2, 1]}
    )

    selected_times = (0.05, 0.1, 0.2, 0.5)

    for target in selected_times:
        time, data = min(
            profiles,
            key=lambda item: abs(item[0] - target)
        )

        z = [row["z_mm"] for row in data]
        numerical = [row["T_openfoam_K"] for row in data]
        analytical = [row["T_analytical_K"] for row in data]

        ax_profile.plot(
            z, numerical, "o",
            markersize=3,
            label=f"OpenFOAM, t={time:g} s"
        )
        ax_profile.plot(
            z, analytical, "--",
            label=f"Аналитика, t={time:g} s"
        )

    ax_profile.set_title("Case 01: температурные профили")
    ax_profile.set_xlabel("Глубина z, мм")
    ax_profile.set_ylabel("Температура, K")
    ax_profile.grid(True)
    ax_profile.legend(fontsize=8, ncol=2)

    times = [row["time_s"] for row in summary_rows]
    local_errors = [
        row["max_local_error_percent"] for row in summary_rows
    ]

    ax_error.plot(times, local_errors, "o-")
    ax_error.axhline(
        args.tolerance,
        linestyle="--",
        label=f"Порог {args.tolerance:g}%"
    )
    ax_error.set_title("Максимальная локальная относительная ошибка")
    ax_error.set_xlabel("Время, с")
    ax_error.set_ylabel("Ошибка, %")
    ax_error.grid(True)
    ax_error.legend()

    fig.tight_layout()
    fig.savefig(plot_path, dpi=300, bbox_inches="tight")
    plt.close(fig)

    # Dedicated three-time profile plot required by section 10.5.
    three_times = (0.1, 0.3, 0.5)
    selected_profiles = []

    for target in three_times:
        time, data = min(
            profiles,
            key=lambda item: abs(item[0] - target)
        )

        if abs(time - target) > 1e-9:
            raise ValueError(
                f"Required profile time {target:g} s is unavailable"
            )

        selected_profiles.append((time, data))

    fig_three, ax_three = plt.subplots(figsize=(11, 7))

    for time, data in selected_profiles:
        z = [row["z_mm"] for row in data]
        numerical = [row["T_openfoam_K"] for row in data]
        analytical = [row["T_analytical_K"] for row in data]

        numerical_line, = ax_three.plot(
            z,
            numerical,
            "o-",
            markersize=4,
            linewidth=1.5,
            label=f"OpenFOAM, t={time:g} s"
        )

        ax_three.plot(
            z,
            analytical,
            "--",
            linewidth=2,
            color=numerical_line.get_color(),
            label=f"Аналитика, t={time:g} s"
        )

    ax_three.set_title(
        "Case 01: температурные профили в три момента времени",
        fontsize=12
    )
    ax_three.set_xlabel("Глубина z, мм", fontsize=11)
    ax_three.set_ylabel("Температура, K", fontsize=11)
    ax_three.tick_params(axis="both", labelsize=10)
    ax_three.grid(True, linestyle="--", alpha=0.6)
    ax_three.legend(fontsize=10, ncol=2)
    fig_three.tight_layout()

    three_profiles_path = output_dir / "case01_three_profiles.png"
    fig_three.savefig(
        three_profiles_path,
        dpi=300,
        bbox_inches="tight"
    )
    plt.close(fig_three)

    maximum_local = max(local_errors)
    maximum_absolute = max(
        row["max_absolute_error_K"] for row in summary_rows
    )

    print("=== CASE 01 ANALYTICAL COMPARISON ===")
    print(f"Case: {case}")
    print(f"Time profiles: {len(summary_rows)}")
    print(f"Comparison depth: {args.depth * 1000:.3f} mm")
    print(f"Cells compared per profile: {summary_rows[0]['cells_compared']}")
    print(f"Maximum absolute error: {maximum_absolute:.8f} K")
    print(f"Maximum local relative error: {maximum_local:.6f}%")
    print(f"Diagnostic tolerance: {args.tolerance:.3f}%")
    print(
        "Diagnostic result: "
        + ("PASS" if maximum_local < args.tolerance else "FAIL")
    )
    print()
    print(f"Comparison CSV: {comparison_path}")
    print(f"Summary CSV: {summary_path}")
    print(f"Plot: {plot_path}")
    print()
    print(
        "Note: PASS refers to the configured local relative error metric. "
        "Confirm the exact A4 formula in the project specification."
    )


if __name__ == "__main__":
    main()
