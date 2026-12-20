"""Optional, lossless CSV views of native DARTS HDF5 output.

Run with the project environment: ./run_darts.sh results_export.py OUTPUT_DIR [...]
Native HDF5 files remain the authoritative simulation output.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

import h5py
import numpy as np

VARIABLE_UNITS = {"pressure": "bar", "temperature": "K", "enthalpy": "kJ_per_kmol"}


def _text(value):
    if isinstance(value, bytes):
        return value.decode("utf-8")
    return str(value)


def _metadata(value):
    if isinstance(value, np.ndarray):
        return _metadata(value.tolist())
    if isinstance(value, np.generic):
        return _metadata(value.item())
    if isinstance(value, bytes):
        return value.decode("utf-8")
    if isinstance(value, (list, tuple)):
        return [_metadata(item) for item in value]
    if isinstance(value, complex):
        return {"real": value.real, "imaginary": value.imag}
    return value


def _atomic_json(path, data):
    temporary = path.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def _sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _layout(h5, name, dataset):
    """Return human-readable columns and a streaming iterator factory."""
    if dataset.shape is None or dataset.dtype.kind not in "biufcSUO":
        raise TypeError(f"Unsupported dataset {name}: {dataset.dtype}, {dataset.shape}")
    if dataset.dtype.kind == "O" and h5py.check_string_dtype(dataset.dtype) is None:
        raise TypeError(f"Unsupported non-string variable-length dataset: {name}")
    if name == "dynamic/X" and dataset.ndim == 3:
        variables = [_text(v) for v in h5["dynamic/variable_names"][:]]
        times, cell_ids = h5["dynamic/time"][:], h5["dynamic/cell_id"][:]
        nt, nc, nv = dataset.shape
        if (len(times), len(cell_ids), len(variables)) != (nt, nc, nv):
            raise ValueError("Native state coordinates disagree with the state shape")
        names = [
            f"{v}_{VARIABLE_UNITS[v]}" if v in VARIABLE_UNITS else v for v in variables
        ]
        columns = ["time_index", "time_days", "cell_index", "cell_id"]
        centers = h5.get("static/cell_centers")
        if centers is not None and centers.shape == (nc, 3):
            centers = centers[:]
            columns += ["x_m", "y_m", "z_m"]
        else:
            centers = None
        if len(set(columns + names)) != len(columns + names):
            names = [f"variable_{i}_{name}" for i, name in enumerate(names)]
        start = len(columns)

        def rows():
            for ti in range(nt):
                values = dataset[ti]
                for ci in range(nc):
                    coordinates = [ti, times[ti], ci, cell_ids[ci]]
                    if centers is not None:
                        coordinates.extend(centers[ci])
                    yield coordinates + list(values[ci])

        return columns + names, rows, nt * nc, list(range(start, start + nv)), variables

    columns = [f"index_{i}" for i in range(dataset.ndim)] + ["value"]

    def rows():
        if dataset.ndim == 0:
            yield [dataset[()]]
        else:
            for first in range(dataset.shape[0]):
                slab = np.asarray(dataset[first])
                for rest in np.ndindex(slab.shape):
                    yield [first, *rest, slab[rest]]

    return columns, rows, math.prod(dataset.shape), [dataset.ndim], None


def _same_value(original, parsed):
    if isinstance(original, (str, bytes)):
        return _text(original) == parsed
    typed = np.asarray(parsed, dtype=np.asarray(original).dtype).item()
    if isinstance(original, (bool, np.bool_)):
        return parsed == str(original)
    return bool(original == typed or (np.isnan(original) and np.isnan(typed)))


def _export_file(source, target):
    result = {
        "file": source.name,
        "sha256": _sha256(source),
        "datasets": [],
        "attributes": {},
    }
    with h5py.File(source, "r") as h5:
        result["attributes"]["/"] = {key: _metadata(v) for key, v in h5.attrs.items()}

        def export(name, obj):
            result["attributes"]["/" + name] = {
                key: _metadata(v) for key, v in obj.attrs.items()
            }
            if not isinstance(obj, h5py.Dataset):
                return
            parts = [
                quote(part, safe="")
                if part not in (".", "..")
                else part.replace(".", "%2E")
                for part in name.split("/")
            ]
            relative = Path(source.stem, *parts).with_name(parts[-1] + ".csv")
            csv_path = target / relative
            csv_path.parent.mkdir(parents=True, exist_ok=True)
            columns, rows, expected_count, value_columns, variables = _layout(
                h5, name, obj
            )
            with csv_path.open("w", newline="", encoding="utf-8") as stream:
                writer = csv.writer(stream)
                writer.writerow(columns)
                writer.writerows([_text(value) for value in row] for row in rows())
            count = 0
            with csv_path.open(newline="", encoding="utf-8") as stream:
                reader = csv.reader(stream)
                if next(reader) != columns:
                    raise ValueError(f"CSV header mismatch: {relative}")
                for expected in rows():
                    actual = next(reader, None)
                    if actual is None or len(actual) != len(expected):
                        raise ValueError(f"CSV row mismatch: {relative}, row {count}")
                    if not all(
                        _same_value(a, b) for a, b in zip(expected, actual, strict=True)
                    ):
                        raise ValueError(
                            f"CSV value roundtrip failed: {relative}, row {count}"
                        )
                    count += 1
                if next(reader, None) is not None or count != expected_count:
                    raise ValueError(f"CSV row count mismatch: {relative}")
            result["datasets"].append(
                {
                    "hdf5_path": "/" + name,
                    "shape": list(obj.shape),
                    "dtype": str(obj.dtype),
                    "csv": relative.as_posix(),
                    "columns": columns,
                    "value_columns": value_columns,
                    "variable_names": variables,
                    "row_count": count,
                    "element_count": int(obj.size),
                    "roundtrip_verified": True,
                }
            )

        h5.visititems(export)
    if _sha256(source) != result["sha256"]:
        raise RuntimeError(f"Source changed during export: {source}")
    return result


def export_hdf5_folder(folder: str | Path) -> dict:
    """Export direct-child *.h5 files; raise and mark the manifest failed on errors."""
    folder = Path(folder).resolve()
    sources = sorted(folder.glob("*.h5"))
    if not sources:
        raise FileNotFoundError(f"No HDF5 files in {folder}")
    destination = folder / "readable_exports"
    destination.mkdir(exist_ok=True)
    manifest = {
        "status": "running",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "source_folder": str(folder),
        "files": [],
        "units": {"time": "days", "cell_centers": "m", **VARIABLE_UNITS},
        "units_origin": "DARTS conventions used by these local examples; not native HDF5 attributes",
        "note": "Raw values preserved without conversion. Unknown variables retain native names and unspecified units.",
    }
    _atomic_json(destination / "manifest.json", manifest)
    try:
        with tempfile.TemporaryDirectory(
            prefix=".readable_exports-", dir=folder
        ) as temporary:
            stage = Path(temporary)
            manifest["files"] = [_export_file(source, stage) for source in sources]
            lines = [
                "# Readable native simulation output",
                "",
                "Open CSV files directly in VS Code. Native `.h5` files remain alongside this folder.",
                "Each native dataset is exported, preserving all values and array indices. "
                "The manifest records source hashes, original shapes, types, attributes and CSV mappings.",
                "",
                "`dynamic/X.csv` contains one row per saved time and cell. Its columns use the native "
                "variable names with documented DARTS units: days, bar, kelvin, and kJ/kmol. "
                "Stored cell-center coordinates are included when available. Other datasets use "
                "`index_0`, `index_1`, ... and `value`. Indices are zero-based.",
                "",
                "Units come from the local DARTS examples; the HDF5 files do not contain unit attributes. "
                "Values are not converted. Unknown variable units are left unspecified. "
                "Native diagnostic values (including initial CFL entries) are preserved and are not "
                "independently validated physical results. Geothermal report plots and profile CSVs "
                "provide temperatures in Celsius and specific enthalpy in kJ/kg.",
                "",
                "Every CSV was read back and checked against the native values and expected row count. "
                "Use these files only when `manifest.json` has status `completed`.",
                "",
            ]
            for source in manifest["files"]:
                lines += [f"## {source['file']}", ""]
                lines += [
                    f"- [{d['hdf5_path']}]({d['csv']}) — {d['row_count']} rows; "
                    f"native shape {d['shape']}"
                    for d in source["datasets"]
                ]
                lines += [""]
            (stage / "README.md").write_text("\n".join(lines), encoding="utf-8")
            for path in sorted(stage.rglob("*")):
                if path.is_file():
                    output = destination / path.relative_to(stage)
                    output.parent.mkdir(parents=True, exist_ok=True)
                    os.replace(path, output)
            # Remove only old generated CSVs absent from the new manifest.
            current = {d["csv"] for s in manifest["files"] for d in s["datasets"]}
            for old in destination.rglob("*.csv"):
                if old.relative_to(destination).as_posix() not in current:
                    old.unlink()
        manifest["status"] = "completed"
        _atomic_json(destination / "manifest.json", manifest)
        return manifest
    except Exception as error:
        manifest["status"] = "failed"
        manifest["error"] = f"{type(error).__name__}: {error}"
        _atomic_json(destination / "manifest.json", manifest)
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folders", nargs="+", type=Path)
    for output_folder in parser.parse_args().folders:
        exported = export_hdf5_folder(output_folder)
        print(
            f"Exported and verified {len(exported['files'])} HDF5 files: {output_folder / 'readable_exports'}"
        )
