"""Generate a VS Code figure gallery from standard native DARTS output.

Usage: ./run_darts.sh generic_darts_plots.py path/to/output
Only saved primary variables are plotted. This module does not derive temperature
from enthalpy or infer well identities, connectivity, depths, or reservoir geometry.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import h5py
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

SOURCE_NAMES = ("reservoir_solution.h5", "well_data.h5")
NOTES = [
    "Figures show saved primary variables only; they do not establish physical or field validation.",
    "Native DARTS units are assumed: time in days, coordinates in metres, pressure in bar, "
    "temperature in kelvin, and molar enthalpy in kJ/kmol. Only temperature is converted to °C. "
    "Other variable units are unspecified.",
    "Time histories show the cell minimum, arithmetic mean, and maximum; the mean is not "
    "volume weighted. Lines connect saved times and do not represent extra simulation output.",
    "Well output may include connected reservoir cells. Cell IDs do not identify individual "
    "wells, and no well names or depth coordinates are inferred.",
    "Spatial plots use only saved cell centres. Map views are point projections, not "
    "interpolated fields or geological cross sections. Overlapping points can hide cells.",
]


def _write_json(path: Path, value: dict) -> None:
    temporary = path.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")
    os.replace(temporary, path)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _text(value) -> str:
    return value.decode("utf-8") if isinstance(value, bytes) else str(value)


def _label(name: str) -> tuple[str, float]:
    key = name.strip().lower()
    return {
        "pressure": ("Pressure (bar)", 0.0),
        "temperature": ("Temperature (°C)", -273.15),
        "enthalpy": ("Molar enthalpy (kJ/kmol)", 0.0),
    }.get(key, (f"{name} (units unspecified)", 0.0))


def _numeric(dataset, shape, name):
    if dataset.shape != shape or dataset.dtype.kind not in "iuf":
        raise ValueError(f"{name}: expected a numeric array with shape {shape}")
    values = dataset[:]
    if not np.isfinite(values).all():
        raise ValueError(f"{name}: non-finite values")
    return values


def _coordinates(h5, nc, ids, override):
    if override is not None:
        if not isinstance(override, dict):
            raise ValueError("plot_geometry.json: geometry entry must be an object")
        if override.get("use_cell_ids") is True:
            return (
                None,
                [],
                str(override.get("reason", "Spatial correspondence is unproven")),
            )
        if not np.array_equal(np.asarray(override.get("cell_ids")), ids):
            raise ValueError(
                "plot_geometry.json: cell IDs do not match the native state order"
            )
        centers = np.asarray(override.get("cell_centers_m"), dtype=float)
        if centers.shape != (nc, 3) or not np.isfinite(centers).all():
            raise ValueError(
                "plot_geometry.json: expected finite cell_centers_m of shape (cells, 3)"
            )
        note = (
            f"Verified geometry mapping: {override.get('source', 'plot_geometry.json')}"
        )
    else:
        dataset = h5.get("static/cell_centers")
        if dataset is None:
            return None, [], "No saved cell centres; plotting native cell IDs."
        if dataset.shape != (nc, 3):
            return (
                None,
                [],
                "Native cell-centre count differs from the state; plotting cell IDs.",
            )
        centers = _numeric(dataset, (nc, 3), "static/cell_centers")
        note = "Using native cell-centre order; correspondence was not independently checked."
    spans = np.ptp(centers, axis=0)
    # Ignore only coordinate round-off; small but real dimensions still count.
    scale = np.maximum(np.max(np.abs(centers), axis=0), 1.0)
    varying = np.flatnonzero(spans > 1e-10 * scale).tolist()
    return centers, varying, note


def _inspect(h5, geometry_override=None):
    for name in (
        "dynamic/X",
        "dynamic/time",
        "dynamic/cell_id",
        "dynamic/variable_names",
    ):
        if name not in h5 or not isinstance(h5[name], h5py.Dataset):
            raise ValueError(f"Missing native state dataset: {name}")
    state = h5["dynamic/X"]
    if state.ndim != 3 or min(state.shape) < 1 or state.dtype.kind not in "iuf":
        raise ValueError(
            "dynamic/X must be a nonempty numeric (time, cell, variable) array"
        )
    nt, nc, nv = state.shape
    times = _numeric(h5["dynamic/time"], (nt,), "dynamic/time")
    if np.any(np.diff(times) < 0):
        raise ValueError("dynamic/time must be nondecreasing")
    ids = _numeric(h5["dynamic/cell_id"], (nc,), "dynamic/cell_id")
    if len(np.unique(ids)) != nc:
        raise ValueError("dynamic/cell_id contains duplicate identifiers")
    names = h5["dynamic/variable_names"]
    if names.shape != (nv,) or h5py.check_string_dtype(names.dtype) is None:
        raise ValueError("dynamic/variable_names must contain one string per variable")
    names = [_text(value) for value in names[:]]
    if any(not name.strip() for name in names):
        raise ValueError("dynamic/variable_names contains an empty name")
    centers, varying, geometry_note = _coordinates(h5, nc, ids, geometry_override)
    return state, times, ids, names, centers, varying, geometry_note


def _save(figure, stage, basename):
    figure.savefig(stage / f"{basename}.png", dpi=160, bbox_inches="tight")
    figure.savefig(stage / f"{basename}.svg", bbox_inches="tight")
    plt.close(figure)


def _history(stage, basename, times, summary, ylabel, title):
    figure, axis = plt.subplots(figsize=(8.2, 4.6), layout="constrained")
    axis.fill_between(
        times, summary[:, 0], summary[:, 2], alpha=0.18, label="Cell min–max"
    )
    axis.plot(
        times, summary[:, 1], "o-", markersize=2.5, linewidth=1.6, label="Cell mean"
    )
    axis.plot(times, summary[:, 0], linewidth=0.8, alpha=0.65, label="Cell minimum")
    axis.plot(times, summary[:, 2], linewidth=0.8, alpha=0.65, label="Cell maximum")
    axis.set(xlabel="Saved time (days)", ylabel=ylabel, title=title)
    axis.legend(fontsize=8)
    axis.grid(alpha=0.2)
    _save(figure, stage, basename)


def _spatial(stage, basename, snapshots, times, ids, centers, varying, ylabel, title):
    if centers is not None and len(varying) >= 2:
        pairs = [(varying[0], varying[1])]
        if len(varying) == 3:
            pairs += [(0, 2), (1, 2)]
        figure, axes = plt.subplots(
            1,
            len(pairs),
            figsize=(7 * len(pairs), 5.1),
            squeeze=False,
            layout="constrained",
        )
        last_index = max(snapshots)
        values = snapshots[last_index]
        for axis, (a, b) in zip(axes[0], pairs, strict=True):
            scatter = axis.scatter(
                centers[:, a], centers[:, b], c=values, s=14, cmap="viridis"
            )
            axis.set(
                xlabel=f"{'xyz'[a]} (m)",
                ylabel=f"{'xyz'[b]} (m)",
                title=f"{'xyz'[a]}–{'xyz'[b]} point projection; t = {times[last_index]:.6g} days",
                aspect="equal",
            )
            figure.colorbar(scatter, ax=axis, label=ylabel)
            axis.grid(alpha=0.2)
        figure.suptitle(title)
        kind = "final_spatial_projection"
    else:
        figure, axis = plt.subplots(figsize=(8.2, 4.8), layout="constrained")
        if centers is not None and len(varying) == 1:
            dimension = varying[0]
            x = centers[:, dimension]
            order = np.argsort(x, kind="stable")
            xlabel = f"Saved cell-centre {'xyz'[dimension]} (m)"
            # Colocated cells have no inferable linear ordering.
            join = len(np.unique(x)) == len(x)
            kind = "spatial_profile" if join else "spatial_samples"
        else:
            x, order = ids, np.argsort(ids, kind="stable")
            xlabel = (
                "Native cell ID (no spatial coordinate available)"
                if centers is None
                else "Native cell ID (saved centres do not define a spatial axis)"
            )
            join = False
            kind = "cell_id_samples"
        for index, values in snapshots.items():
            axis.plot(
                x[order],
                values[order],
                marker="o",
                markersize=3.2,
                linewidth=1.1,
                linestyle="-" if join else "none",
                alpha=0.8,
                label=f"t = {times[index]:.6g} days",
            )
        axis.set(xlabel=xlabel, ylabel=ylabel, title=title)
        axis.legend(fontsize=8)
        axis.grid(alpha=0.2)
    _save(figure, stage, basename)
    return kind


def _render_file(source, stage, geometry_override=None):
    digest = _sha256(source)
    plots = []
    with h5py.File(source, "r") as h5:
        state, times, ids, names, centers, varying, geometry_note = _inspect(
            h5, geometry_override
        )
        nt, nc, nv = state.shape
        selected = np.unique(np.linspace(0, nt - 1, min(4, nt), dtype=int))
        summaries = np.empty((nt, nv, 3))
        snapshots = {}
        for ti in range(nt):
            values = state[ti]
            if not np.isfinite(values).all():
                raise ValueError(
                    f"{source.name}: dynamic/X contains non-finite values at time index {ti}"
                )
            summaries[ti, :, 0] = values.min(axis=0)
            summaries[ti, :, 1] = values.mean(axis=0)
            summaries[ti, :, 2] = values.max(axis=0)
            if not np.isfinite(summaries[ti]).all():
                raise ValueError(
                    f"{source.name}: cell statistics overflow at time index {ti}"
                )
            if ti in selected:
                snapshots[ti] = values
        origin = (
            "Reservoir"
            if source.name == "reservoir_solution.h5"
            else "Well-output cells"
        )
        for vi, name in enumerate(names):
            label, offset = _label(name)
            slug = (
                re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")[:60] or "variable"
            )
            basename = f"{source.stem}_v{vi:03d}_{slug}"
            title = f"{origin}: {label}"
            _history(
                stage,
                basename + "_history",
                times,
                summaries[:, vi, :] + offset,
                label,
                title,
            )
            kind = _spatial(
                stage,
                basename + "_spatial",
                {ti: values[:, vi] + offset for ti, values in snapshots.items()},
                times,
                ids,
                centers,
                varying,
                label,
                title,
            )
            for suffix, plot_kind in (("history", "time_history"), ("spatial", kind)):
                plots.append(
                    {
                        "title": f"{title} — {plot_kind.replace('_', ' ')}",
                        "png": f"{basename}_{suffix}.png",
                        "svg": f"{basename}_{suffix}.svg",
                        "source_file": source.name,
                        "variable_name": name,
                        "variable_index": vi,
                        "display_label": label,
                        "display_offset": offset,
                        "kind": plot_kind,
                    }
                )
        source_info = {
            "file": source.name,
            "sha256": digest,
            "state_shape": list(state.shape),
            "variable_names": names,
            "saved_times_days": times.tolist(),
            "spatial_snapshot_indices": selected.tolist(),
            "has_cell_centers": centers is not None,
            "varying_coordinate_axes": ["xyz"[axis] for axis in varying],
            "geometry_note": geometry_note,
        }
    if _sha256(source) != digest:
        raise RuntimeError(f"Source changed while figures were generated: {source}")
    return source_info, plots


def _gallery(manifest):
    lines = [
        "# DARTS figures",
        "",
        "Open this file in VS Code and use **Markdown: Open Preview** (⇧⌘V on macOS). "
        "PNG files also open directly; SVG files are available for scaling and export.",
        "",
        "These figures were generated from this run's native HDF5 output. "
        "Use this gallery only while `index.json` has status `completed`.",
        "",
    ]
    for plot in manifest["plots"]:
        # Native variable names are data, never Markdown or HTML instructions.
        title = (
            plot["title"].replace("<", "&lt;").replace(">", "&gt;").replace("\n", " ")
        )
        lines += [
            f"## {title}",
            "",
            f"![Simulation figure]({plot['png']})",
            "",
            f"[PNG]({plot['png']}) · [SVG]({plot['svg']})",
            "",
        ]
    lines += ["## Reading these figures", ""]
    lines += [f"- {note}" for note in manifest["notes"]]
    lines += [
        f"- `{source['file']}`: {source['geometry_note']}"
        for source in manifest["source_files"]
    ]
    return "\n".join(lines) + "\n"


def render_results(output: str | Path) -> dict:
    """Render standard direct-child DARTS state files; fail explicitly on bad data.

    No model code is imported and no physical quantities are reconstructed.
    Returned PNG/SVG paths are relative to ``output/figures``.
    """
    output = Path(output).resolve()
    if not output.is_dir():
        raise FileNotFoundError(f"Output directory does not exist: {output}")
    destination = output / "figures"
    destination.mkdir(exist_ok=True)
    manifest = {
        "status": "running",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "source_folder": str(output),
        "source_files": [],
        "plots": [],
        "notes": NOTES,
    }
    _write_json(destination / "index.json", manifest)
    (destination / "FIGURES.md").write_text(
        "# DARTS figures\n\nFigure generation is running.\n"
    )
    try:
        sources = [output / name for name in SOURCE_NAMES if (output / name).is_file()]
        if not sources:
            raise FileNotFoundError(f"No {' or '.join(SOURCE_NAMES)} in {output}")
        geometry_path = output / "plot_geometry.json"
        geometry = (
            json.loads(geometry_path.read_text()) if geometry_path.is_file() else {}
        )
        if not isinstance(geometry, dict):
            raise ValueError(
                "plot_geometry.json must contain an object keyed by source filename"
            )
        with tempfile.TemporaryDirectory(
            prefix=".darts-figures-", dir=output
        ) as temporary:
            stage = Path(temporary)
            for source in sources:
                source_info, plots = _render_file(
                    source, stage, geometry.get(source.name)
                )
                manifest["source_files"].append(source_info)
                manifest["plots"].extend(plots)
            for path in stage.iterdir():
                os.replace(path, destination / path.name)
            (destination / "FIGURES.md").write_text(
                _gallery(manifest), encoding="utf-8"
            )
        manifest["status"] = "completed"
        _write_json(destination / "index.json", manifest)
        return manifest
    except Exception as error:
        plt.close("all")
        manifest.update(status="failed", error=f"{type(error).__name__}: {error}")
        _write_json(destination / "index.json", manifest)
        (destination / "FIGURES.md").write_text(
            "# DARTS figures\n\nFigure generation failed. Previously generated images may be "
            "stale. See `index.json` for the error; repair the output and rerun plotting.\n"
        )
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = render_results(args.output)
    print(
        f"Generated {len(result['plots'])} plots: {args.output / 'figures/FIGURES.md'}"
    )
