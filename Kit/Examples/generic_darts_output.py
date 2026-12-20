"""Export geometry whose ordering is verified against native DARTS cell IDs."""

import json
from pathlib import Path

import h5py
import numpy as np


def _structured_geometry(model, path):
    """Map saved local reservoir IDs through the structured mesh's explicit map."""
    from darts.reservoirs.struct_reservoir import StructReservoir

    reservoir = model.reservoir
    if not isinstance(reservoir, StructReservoir):
        raise ValueError(
            "No verified cell-coordinate mapping for this reservoir type; "
            "matching array lengths alone do not establish cell ordering."
        )
    discretizer = reservoir.discretizer
    centers = np.asarray(discretizer.centroids_all_cells, dtype=float)
    local_to_global = np.asarray(discretizer.local_to_global)
    n_local = int(reservoir.mesh.n_res_blocks)
    if centers.ndim != 2 or centers.shape[1] != 3:
        raise ValueError("Structured global cell centers must have shape (n, 3).")
    if not np.isfinite(centers).all():
        raise ValueError("Structured global cell centers contain non-finite values.")
    if (
        local_to_global.ndim != 1
        or local_to_global.dtype.kind not in "iu"
        or len(local_to_global) != n_local
        or np.any(local_to_global < 0)
        or np.any(local_to_global >= len(centers))
        or len(np.unique(local_to_global)) != n_local
    ):
        raise ValueError("The explicit local-to-global reservoir cell map is invalid.")
    if hasattr(discretizer, "global_to_local"):
        inverse = np.asarray(discretizer.global_to_local)
        if (
            inverse.ndim != 1
            or inverse.dtype.kind not in "iu"
            or len(inverse) != len(centers)
            or not np.array_equal(inverse[local_to_global], np.arange(n_local))
        ):
            raise ValueError("The structured mesh's forward and inverse maps disagree.")

    with h5py.File(path, "r") as native:
        ids = native["dynamic/cell_id"][:]
        states = native["dynamic/X"]
        if (
            ids.ndim != 1
            or ids.dtype.kind not in "iu"
            or states.ndim != 3
            or states.shape[1] != len(ids)
            or np.any(ids < 0)
            or np.any(ids >= n_local)
            or len(np.unique(ids)) != len(ids)
        ):
            raise ValueError(
                "Saved reservoir cell IDs do not match the native state layout."
            )

    mapped = centers[local_to_global[ids]]
    return {
        "cell_ids": ids.tolist(),
        "cell_centers_m": mapped.tolist(),
        "source": (
            "StructReservoir.discretizer.centroids_all_cells[local_to_global] "
            "selected in native dynamic/cell_id order"
        ),
        "coordinate_labels": ["x", "y", "z"],
        "coordinate_units": "m",
        "note": (
            "Coordinates are the discretizer's geometric cell centers. "
            "The geometric z coordinate is not assumed to equal the model's "
            "separately configured pressure/gravity depth."
        ),
    }


def save_plot_geometry(model, output: Path) -> dict:
    """Write plotting metadata; unsupported/invalid mappings use cell IDs instead.

    The returned dictionary is also written to ``output/plot_geometry.json``.
    Keys are native reservoir HDF5 paths relative to ``output``. This helper
    deliberately does not use HDF5 ``static/cell_centers`` alone: those centers
    can be in global order while the saved solution uses active/local order.
    """
    output = Path(output).resolve()
    filename = Path(getattr(model, "sol_filename", "reservoir_solution.h5"))
    native = (output / filename).resolve()
    try:
        key = native.relative_to(output).as_posix()
    except ValueError as exc:
        raise ValueError(
            "The reservoir output file must be inside the run directory."
        ) from exc
    try:
        entry = _structured_geometry(model, native)
    except (
        AttributeError,
        ImportError,
        KeyError,
        OSError,
        TypeError,
        ValueError,
    ) as exc:
        entry = {"use_cell_ids": True, "reason": f"{type(exc).__name__}: {exc}"}
    metadata = {key: entry}
    output.mkdir(parents=True, exist_ok=True)
    (output / "plot_geometry.json").write_text(
        json.dumps(metadata, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    return metadata
