"""Create PNG/SVG figures and VS Code Markdown galleries from saved results."""

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import h5py
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

PROJECT = Path(__file__).resolve().parent
TEAL = "#087f8c"
ORANGE = "#b85c28"
COLORS = ["#82909e", "#d39a32", "#368bb4", "#087f8c"]


def save_figure(fig, output, stem, title, caption, sources):
    directory = output / "figures"
    directory.mkdir(exist_ok=True)
    fig.savefig(directory / f"{stem}.png", dpi=180, facecolor="white")
    fig.savefig(directory / f"{stem}.svg", facecolor="white")
    plt.close(fig)
    return {"stem": stem, "title": title, "caption": caption, "sources": sources}


def well_figures(output):
    data = pd.read_csv(output / "field_comparison.csv")
    fine = data[data.case == "calibrated_25m"]
    if fine.empty:
        raise ValueError("Missing calibrated 25 m comparison")
    fig, axes = plt.subplots(1, 2, figsize=(10, 7), sharey=True, layout="constrained")
    for label, color, name in [
        ("drift_flux_50m", "#929ba3", "Untuned model"),
        ("calibrated_25m", TEAL, "Calibrated model"),
    ]:
        profile = pd.read_csv(output / label / "profile_1200s.csv")
        for ax, column in zip(axes, ["pressure_bar", "temperature_C"], strict=True):
            ax.plot(profile[column], profile.depth_m, color=color, lw=2, label=name)
    for ax, column, xlabel in zip(
        axes,
        ["pressure_bar", "temperature_C"],
        ["Pressure (bar)", "Temperature (°C)"],
        strict=True,
    ):
        ax.scatter(
            fine[column],
            fine.depth_m,
            facecolors="white",
            edgecolors="#252d35",
            s=28,
            zorder=4,
            label="Published measurements",
        )
        ax.axhspan(1000, 1600, color="#dcece2", alpha=0.55, label="Held-out interval")
        ax.axhline(930, color="#7f8991", ls=":", lw=1)
        ax.set(xlabel=xlabel, ylim=(1700, -20))
        ax.grid(alpha=0.2)
    axes[0].set_ylabel("Depth below wellhead (m)")
    axes[0].legend(loc="lower left", fontsize=9)
    fig.suptitle("Az-19 geothermal well · pressure and temperature", fontsize=15)
    plots = [
        save_figure(
            fig,
            output,
            "well_profiles",
            "Full geothermal well",
            "Az-19, 1,663 m. Roughness was fitted to pressures at 200–800 m. "
            "The shaded 1,000–1,600 m interval was held out. Measurements end at 1,600 m.",
            ["field_comparison.csv", "calibrated_25m/profile_1200s.csv"],
        )
    ]
    config = json.loads((output.parent / "data/benchmark.json").read_text())
    limits = [
        100 * config["acceptance"]["profile_pressure_relative_error_max"],
        config["acceptance"]["profile_temperature_error_max_K"],
    ]
    fig, axes = plt.subplots(1, 2, figsize=(10, 6), sharey=True, layout="constrained")
    for ax, error, limit, xlabel in zip(
        axes,
        [fine.pressure_relative_error * 100, fine.temperature_error_K],
        limits,
        ["Pressure error (%)", "Temperature error (°C)"],
        strict=True,
    ):
        ax.axvspan(
            -limit, limit, color="#dcece2", alpha=0.7, label="Comparison tolerance"
        )
        ax.axvline(0, color="#59656f", lw=1)
        ax.plot(error, fine.depth_m, "o-", color=TEAL, ms=4, label="Model − measured")
        ax.set(xlabel=xlabel, ylim=(1700, -20))
        ax.grid(alpha=0.2)
    axes[0].set_ylabel("Depth below wellhead (m)")
    axes[0].legend(loc="lower left", fontsize=9)
    fig.suptitle("Az-19 · errors against every measured depth", fontsize=15)
    plots.append(
        save_figure(
            fig,
            output,
            "well_errors",
            "Where the model agrees and differs",
            "All measured depths are shown, including the shallow temperature discrepancy. "
            "The complete temperature log exceeds the 2 °C tolerance. A held-out pass is limited to one operating point.",
            ["field_comparison.csv", "validation.json"],
        )
    )
    return "Geothermal well validation", plots


def geothermal_figures(output):
    data = pd.read_csv(output / "reservoir_profiles.csv")
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.8), layout="constrained")
    for i, (day, rows) in enumerate(data.groupby("time_days", sort=True)):
        for ax in axes:
            ax.plot(
                rows.distance_m,
                rows.temperature_C,
                color=COLORS[i % len(COLORS)],
                lw=2,
                label=f"Day {day:g}",
            )
    axes[0].set(title="Whole reservoir", xlim=(0, data.distance_m.max()))
    axes[1].set(title="Near the injector", xlim=(0, min(250, data.distance_m.max())))
    for ax in axes:
        ax.set(xlabel="Distance from injection end (m)", ylabel="Temperature (°C)")
        ax.grid(alpha=0.2)
        ax.legend(fontsize=9)
    fig.suptitle("Geothermal teaching model · cooling through time", fontsize=15)
    plots = [
        save_figure(
            fig,
            output,
            "reservoir_cooling",
            "Cold-water injection",
            "Temperature at the saved simulation times. The second panel zooms into the first 250 m. "
            "This is the simplified liquid-water teaching example, not field validation.",
            ["reservoir_profiles.csv"],
        )
    ]
    fig, ax = plt.subplots(figsize=(9, 4.8), layout="constrained")
    for i, (day, rows) in enumerate(data.groupby("time_days", sort=True)):
        ax.plot(
            rows.distance_m,
            rows.pressure_bar,
            color=COLORS[i % len(COLORS)],
            lw=2,
            label=f"Day {day:g}",
        )
    ax.set(
        title="Reservoir pressure through time",
        xlabel="Distance from injection end (m)",
        ylabel="Pressure (bar)",
    )
    ax.grid(alpha=0.2)
    ax.legend()
    plots.append(
        save_figure(
            fig,
            output,
            "reservoir_pressure",
            "Reservoir pressure",
            "Later pressure curves almost overlap at this low injection rate.",
            ["reservoir_profiles.csv"],
        )
    )
    return "Geothermal reservoir example", plots


def thermal_figures(output):
    data = pd.read_csv(output / "comparison.csv")
    fine = data[data.case == "nx80_dt0.0625"]
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.8), layout="constrained")
    for i, (day, rows) in enumerate(fine.groupby("time_days", sort=True)):
        color = [TEAL, ORANGE][i % 2]
        axes[0].plot(
            rows.x_m,
            rows.exact_temperature_K - 273.15,
            color=color,
            label=f"Exact · day {day:g}",
        )
        sampled = rows.iloc[::4]
        axes[0].plot(
            sampled.x_m,
            sampled.darts_temperature_K - 273.15,
            "o",
            ms=4,
            mfc="white",
            color=color,
            label=f"DARTS · day {day:g}",
        )
        axes[1].plot(rows.x_m, rows.error_K, color=color, lw=2, label=f"Day {day:g}")
    axes[0].set(title="Temperature versus exact solution", ylabel="Temperature (°C)")
    axes[1].set(title="Numerical error · finest grid", ylabel="DARTS − exact (°C)")
    for ax in axes:
        ax.set_xlabel("Distance (m)")
        ax.grid(alpha=0.2)
        ax.legend(fontsize=9)
    fig.suptitle("Thermal conduction benchmark", fontsize=15)
    return "Thermal verification", [
        save_figure(
            fig,
            output,
            "thermal_comparison",
            "DARTS versus an exact answer",
            "The line is the analytical cell-average reference; circles are DARTS values. "
            "The error panel shows differences too small to see on the temperature plot.",
            ["comparison.csv", "error_metrics.csv", "validation.json"],
        )
    ]


def starter_figures(output):
    with h5py.File(output / "reservoir_solution.h5", "r") as native:
        times = native["dynamic/time"][:]
        cells = native["dynamic/cell_id"][:]
        state = native["dynamic/X"][:]
        names = native["dynamic/variable_names"].asstr()[:].tolist()
    fig, axes = plt.subplots(
        1, len(names), figsize=(10, 4.8), layout="constrained", squeeze=False
    )
    for ax, i, name in zip(axes[0], range(len(names)), names, strict=True):
        for t, color in [(0, "#929ba3"), (-1, TEAL)]:
            ax.plot(cells, state[t, :, i], color=color, lw=2, label=f"Day {times[t]:g}")
        ax.set(
            xlabel="Reservoir cell ID",
            ylabel="Pressure (bar)"
            if name == "pressure"
            else f"{name} (native state variable)",
        )
        ax.grid(alpha=0.2)
        ax.legend()
    fig.suptitle("Two-phase installation example · saved reservoir states", fontsize=15)
    return "Two-phase starter example", [
        save_figure(
            fig,
            output,
            "two_phase_profiles",
            "Two-phase reservoir profiles",
            "Initial and final saved states. The native composition variable w is shown without relabelling it as saturation.",
            ["verification.json"],
        )
    ]


def generate(output):
    output = Path(output).resolve()
    if (output / "field_comparison.csv").exists():
        title, plots = well_figures(output)
    elif (output / "reservoir_profiles.csv").exists():
        title, plots = geothermal_figures(output)
    elif (output / "comparison.csv").exists():
        title, plots = thermal_figures(output)
    elif (output / "reservoir_solution.h5").exists():
        title, plots = starter_figures(output)
    else:
        raise ValueError(f"No supported saved results in {output}")
    index = {
        "title": title,
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "plots": plots,
    }
    (output / "figures/index.json").write_text(json.dumps(index, indent=2) + "\n")
    text = [
        f"# {title}",
        "",
        "Open this file with **Markdown: Open Preview** in VS Code (⇧⌘V). "
        "PNG files also open directly; SVG files are available for scaling/export.",
        "",
    ]
    for plot in plots:
        stem = plot["stem"]
        text += [
            f"## {plot['title']}",
            "",
            f"![{plot['title']}]({stem}.png)",
            "",
            plot["caption"],
            "",
            f"[PNG]({stem}.png) · [SVG]({stem}.svg)",
            "",
            "Data: "
            + ", ".join(f"[{source}](../{source})" for source in plot["sources"]),
            "",
        ]
    (output / "figures/FIGURES.md").write_text("\n".join(text))
    return index


def write_gallery(project=PROJECT):
    paths = [
        project / "geothermal_well_validation/output/figures/index.json",
        project / "geothermal_example/output/figures/index.json",
        project / "thermal_benchmark/output/figures/index.json",
        project / "outputs/two_phase_example/figures/index.json",
    ]
    text = [
        "# Simulation figures",
        "",
        "**New model figures:** [Open the general DARTS run galleries](RUNS.md).",
        "",
        "In VS Code, open this file and use **Markdown: Open Preview** (⇧⌘V). "
        "You can also click any PNG file to view it directly.",
        "",
        "These figures use the saved simulation results. Refresh them without rerunning DARTS:",
        "",
        "```bash",
        "./run_darts.sh plot_results.py",
        "```",
        "",
    ]
    for path in paths:
        if not path.exists():
            continue
        index = json.loads(path.read_text())
        directory = path.parent.relative_to(project).as_posix()
        first = index["plots"][0]
        text += [
            f"## {index['title']}",
            "",
            f"![{first['title']}](<{directory}/{first['stem']}.png>)",
            "",
            first["caption"],
            "",
            f"[All figures and source data](<{directory}/FIGURES.md>) · "
            f"[PNG](<{directory}/{first['stem']}.png>) · [SVG](<{directory}/{first['stem']}.svg>)",
            "",
        ]
    (project / "FIGURES.md").write_text("\n".join(text))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "outputs",
        type=Path,
        nargs="*",
        help="Output directories; default: the four supplied examples",
    )
    args = parser.parse_args()
    outputs = args.outputs or [
        PROJECT / name
        for name in [
            "geothermal_well_validation/output",
            "geothermal_example/output",
            "thermal_benchmark/output",
            "outputs/two_phase_example",
        ]
    ]
    if not args.outputs:
        outputs = [p for p in outputs if p.is_dir()]
    with plt.rc_context(
        {
            "font.size": 10,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "svg.fonttype": "none",
        }
    ):
        for output in outputs:
            index = generate(output)
            print(
                f"{index['title']}: {len(index['plots'])} PNG/SVG figures in {output / 'figures'}"
            )
    if not args.outputs:
        write_gallery()


if __name__ == "__main__":
    main()
