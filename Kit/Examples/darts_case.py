"""Create and run independent DARTS cases with automatic figures."""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import os
import re
import shutil
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

PROJECT = Path(__file__).resolve().parent
CONFIG_KEYS = {
    "name",
    "description",
    "model_file",
    "factory",
    "model_kwargs",
    "init_kwargs",
    "report_times_days",
    "threads",
    "csv",
}


def write_json(path, value):
    temporary = path.with_name(path.name + f".{uuid.uuid4().hex}.tmp")
    temporary.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")
    temporary.replace(path)


def read_case(target, times=None, factory=None, threads=None, csv=None):
    target = Path(target).expanduser().resolve()
    if target.is_dir():
        target = target / (
            "case.json" if (target / "case.json").exists() else "model.py"
        )
    config = {}
    if target.suffix == ".json":
        config = json.loads(target.read_text())
        if not isinstance(config, dict) or set(config) - CONFIG_KEYS:
            raise ValueError(
                f"case.json must contain only these keys: {sorted(CONFIG_KEYS)}"
            )
        source = (target.parent / config.get("model_file", "model.py")).resolve()
        identity = target
    elif target.suffix == ".py":
        source, identity = target, target
    else:
        raise ValueError("Supply a Python model, case.json, or case folder")
    if not source.is_file():
        raise FileNotFoundError(f"Model file not found: {source}")
    report_times = times if times is not None else config.get("report_times_days")
    if not isinstance(report_times, list) or not report_times:
        raise ValueError("Specify --days/--times or report_times_days in case.json")
    if any(
        isinstance(t, bool)
        or not isinstance(t, (float, int))
        or not math.isfinite(t)
        or t <= 0
        for t in report_times
    ):
        raise ValueError(
            "Report times must be finite, positive days; day 0 is saved automatically"
        )
    if any(b <= a for a, b in zip(report_times, report_times[1:], strict=False)):
        raise ValueError("Report times must be strictly increasing")
    model_kwargs = config.get("model_kwargs", {})
    init_kwargs = config.get("init_kwargs", {})
    if not isinstance(model_kwargs, dict) or not isinstance(init_kwargs, dict):
        raise ValueError("model_kwargs and init_kwargs must be JSON objects")
    if init_kwargs.get("restart"):
        raise ValueError(
            "This runner creates new runs; restart workflows need a custom adapter"
        )
    entry = factory or config.get("factory", "Model")
    if not isinstance(entry, str) or not entry.isidentifier():
        raise ValueError("factory must name a callable in the model module")
    count = threads if threads is not None else config.get("threads", 2)
    if isinstance(count, bool) or not isinstance(count, int) or count < 1:
        raise ValueError("threads must be a positive integer")
    export_csv = csv if csv is not None else config.get("csv", False)
    if not isinstance(export_csv, bool):
        raise ValueError("csv must be true or false")
    name = config.get(
        "name", source.parent.name if source.stem == "model" else source.stem
    )
    if not isinstance(name, str) or not name.strip():
        raise ValueError("name must be a nonempty string")
    try:
        identity_text = identity.relative_to(PROJECT).as_posix()
    except ValueError:
        identity_text = str(identity)
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", name).strip("_")[:64] or "model"
    case_id = f"{slug}-{hashlib.sha256(identity_text.encode()).hexdigest()[:8]}"
    return {
        "case_id": case_id,
        "name": name,
        "source": str(source),
        "identity": str(identity),
        "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "factory": entry,
        "model_kwargs": model_kwargs,
        "init_kwargs": init_kwargs,
        "report_times_days": report_times,
        "threads": count,
        "csv": export_csv,
    }


def update_indexes(bucket, record):
    write_json(bucket / "latest.json", record)
    run_id = record["run_id"]
    lines = [
        f"# {record['name']} — latest run",
        "",
        f"Status: **{record['status']}**",
        "",
        f"[Run details]({run_id}/run.json) · [Simulation log]({run_id}/simulation.log)",
        "",
    ]
    if record.get("figures_status") == "completed":
        lines += [f"[Open figures]({run_id}/figures/FIGURES.md)", ""]
    if record.get("error"):
        lines += [record["error"], ""]
    (bucket / "RESULTS.md").write_text("\n".join(lines))
    lines = [
        "# DARTS model runs",
        "",
        "Each model has its own folder; each execution has its own timestamped run.",
        "",
        "Open a figure gallery in VS Code's Markdown preview (⇧⌘V), or open a PNG directly.",
        "",
        "| Model | Latest status | Results |",
        "| --- | --- | --- |",
    ]
    for latest in sorted((PROJECT / "runs").glob("*/latest.json")):
        item = json.loads(latest.read_text())
        name = item["name"].replace("|", "\\|").replace("\n", " ")
        location = latest.parent.relative_to(PROJECT).as_posix()
        links = f"[Run details](<{location}/RESULTS.md>)"
        if item.get("figures_status") == "completed":
            links += f" · [Figures](<{location}/{item['run_id']}/figures/FIGURES.md>)"
        lines.append(f"| {name} | {item['status']} | {links} |")
    (PROJECT / "RUNS.md").write_text("\n".join(lines) + "\n")


def run_case(spec):
    # Reject non-JSON/non-finite settings before creating any run artifacts.
    json.dumps(spec, allow_nan=False)
    bucket = PROJECT / "runs" / spec["case_id"]
    run_id = (
        datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        + "-"
        + uuid.uuid4().hex[:8]
    )
    output = bucket / run_id
    output.mkdir(parents=True, exist_ok=False)
    (output / "inputs").mkdir()
    shutil.copy2(spec["source"], output / "inputs" / Path(spec["source"]).name)
    write_json(output / "inputs/resolved_case.json", spec)
    request = {**spec, "output": str(output)}
    write_json(output / "request.json", request)
    record = {
        **spec,
        "run_id": run_id,
        "output": str(output),
        "status": "running",
        "simulation_status": "running",
        "figures_status": "pending",
        "started_utc": datetime.now(timezone.utc).isoformat(),
        "scope": "Execution and output checks only; these plots do not constitute physical validation.",
    }
    write_json(output / "run.json", record)
    update_indexes(bucket, record)
    print(f"Running {spec['name']}\nResults: {output}", flush=True)
    stage = "simulation"
    try:
        with (output / "simulation.log").open("w") as log:
            child = subprocess.run(
                [
                    sys.executable,
                    str(Path(__file__).resolve()),
                    "_worker",
                    str(output / "request.json"),
                ],
                cwd=Path(spec["source"]).parent,
                stdout=log,
                stderr=subprocess.STDOUT,
            )
        if child.returncode != 0:
            raise RuntimeError(
                f"Simulator exited with code {child.returncode}; see simulation.log"
            )
        simulation = json.loads((output / "simulation.json").read_text())
        if simulation.get("status") != "completed":
            raise RuntimeError("The worker did not report successful completion")
        record["simulation_status"] = "completed"
        record["simulation"] = simulation
        stage = "figures"
        record["figures_status"] = "running"
        write_json(output / "run.json", record)
        from generic_darts_plots import render_results

        figures = render_results(output)
        if figures.get("status") != "completed" or not figures.get("plots"):
            raise RuntimeError("No figures were produced")
        record["figures_status"] = "completed"
        record["figure_count"] = len(figures["plots"])
        if spec["csv"]:
            stage = "csv_export"
            from results_export import export_hdf5_folder

            export_hdf5_folder(output)
        record["status"] = "completed"
    except (Exception, KeyboardInterrupt) as exc:
        record.update(
            status="failed", failed_stage=stage, error=f"{type(exc).__name__}: {exc}"
        )
        if stage == "simulation":
            record["simulation_status"] = "failed"
        elif stage == "figures":
            record["figures_status"] = "failed"
        raise
    finally:
        record["finished_utc"] = datetime.now(timezone.utc).isoformat()
        write_json(output / "run.json", record)
        update_indexes(bucket, record)
    print(
        f"Created {record['figure_count']} figures. Open: {output / 'figures/FIGURES.md'}",
        flush=True,
    )
    return output


def verify_saved_times(path, requested_times):
    import h5py
    import numpy as np

    with h5py.File(path, "r") as native:
        saved = native["dynamic/time"][:]
    if saved.ndim != 1 or not saved.size or not np.isfinite(saved).all():
        raise RuntimeError("Saved reservoir output has invalid report times")
    for target in requested_times:
        tolerance = max(1e-10, abs(target) * 1e-12)
        if not np.isclose(saved, target, rtol=0, atol=tolerance).any():
            raise RuntimeError(
                f"Saved reservoir output is missing requested day {target}"
            )
    if not np.isclose(
        saved[-1],
        requested_times[-1],
        rtol=0,
        atol=max(1e-10, abs(requested_times[-1]) * 1e-12),
    ):
        raise RuntimeError(
            "The last saved reservoir state does not match the requested end day"
        )


def worker(request_path):
    """Run user models in a fresh process so imports/native failures stay isolated."""
    import numpy as np
    from darts.engines import redirect_darts_output, set_num_threads

    from generic_darts_output import save_plot_geometry

    request = json.loads(Path(request_path).read_text())
    output = Path(request["output"])
    source = Path(request["source"])
    if hashlib.sha256(source.read_bytes()).hexdigest() != request["source_sha256"]:
        raise RuntimeError(
            "Model source changed after this run was requested; start a new run"
        )
    os.chdir(source.parent)
    sys.path.insert(0, str(source.parent))
    redirect_darts_output(str(output / "native.log"))
    set_num_threads(request["threads"])
    module_name = "_user_darts_case"
    module_spec = importlib.util.spec_from_file_location(module_name, source)
    module = importlib.util.module_from_spec(module_spec)
    sys.modules[module_name] = module
    module_spec.loader.exec_module(module)
    factory = getattr(module, request["factory"], None)
    if not callable(factory):
        raise ValueError(
            f"{source.name} must expose callable {request['factory']}; use a model definition or configure a factory"
        )
    model = factory(**request["model_kwargs"])
    model.init(**request["init_kwargs"])
    model.ts_control.runtime = request["report_times_days"][-1]
    model.set_output(output_folder=str(output))
    has_wells = len(model.reservoir.wells) > 0
    for target in request["report_times_days"]:
        current = float(model.physics.engine.t)
        if current >= target:
            raise ValueError(
                f"Target day {target} must exceed current model time {current}"
            )
        code = model.run(
            target - current,
            verbose=0,
            save_well_data=has_wells,
            save_well_data_after_run=has_wells,
        )
        actual = float(model.physics.engine.t)
        if code != 0 or not np.isclose(
            actual, target, rtol=0, atol=max(1e-10, abs(target) * 1e-12)
        ):
            raise RuntimeError(
                f"Model did not reach day {target}; got {actual}, return {code}"
            )
        if not np.isfinite(np.asarray(model.physics.engine.X)).all():
            raise RuntimeError("Non-finite simulator state")
        print(f"Reached day {actual:g}", flush=True)
    verify_saved_times(output / "reservoir_solution.h5", request["report_times_days"])
    geometry = save_plot_geometry(model, output)
    stats = model.nonlinear_solver.stats
    write_json(
        output / "simulation.json",
        {
            "status": "completed",
            "simulated_days": float(model.physics.engine.t),
            "timesteps": int(stats.n_timesteps_total),
            "rejected_timesteps": int(stats.n_timesteps_wasted),
            "reservoir_cells": int(model.reservoir.mesh.n_res_blocks),
            "finite_final_state": True,
            "plot_geometry": geometry,
        },
    )


def new_case(name):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", name):
        raise ValueError(
            "Use a case name containing letters, numbers, underscores or hyphens"
        )
    destination = PROJECT / "cases" / name
    if destination.exists():
        raise FileExistsError(f"Case already exists: {destination}")
    shutil.copytree(PROJECT / "templates/geothermal", destination)
    config_path = destination / "case.json"
    config = json.loads(config_path.read_text())
    config["name"] = name
    write_json(config_path, config)
    readme = destination / "README.md"
    readme.write_text(readme.read_text().replace("YOUR_CASE_NAME", name))
    print(f"Created {destination}\nRun: ./run_darts.sh darts_case.py run cases/{name}")
    return destination


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    new = commands.add_parser("new", help="Create a standalone geothermal case")
    new.add_argument("name")
    run = commands.add_parser("run", help="Run a model file, case.json, or case folder")
    run.add_argument("target", type=Path)
    duration = run.add_mutually_exclusive_group()
    duration.add_argument(
        "--days", type=float, help="End day; save initial and final states"
    )
    duration.add_argument(
        "--times", type=float, nargs="+", help="Increasing report days"
    )
    run.add_argument(
        "--factory", help="Callable that constructs a DARTS model; default Model"
    )
    run.add_argument("--threads", type=int)
    run.add_argument(
        "--csv",
        action="store_true",
        default=None,
        help="Also make CSV copies of native datasets",
    )
    plot = commands.add_parser(
        "plot", help="Regenerate generic figures from saved HDF5"
    )
    plot.add_argument("output", type=Path)
    internal = commands.add_parser("_worker", help=argparse.SUPPRESS)
    internal.add_argument("request", type=Path)
    args = parser.parse_args()
    if args.command == "_worker":
        worker(args.request)
        return
    try:
        if args.command == "new":
            new_case(args.name)
        elif args.command == "run":
            times = [args.days] if args.days is not None else args.times
            run_case(
                read_case(args.target, times, args.factory, args.threads, args.csv)
            )
        elif args.command == "plot":
            from generic_darts_plots import render_results

            render_results(args.output.resolve())
            print(f"Open: {args.output.resolve() / 'figures/FIGURES.md'}")
    except Exception as exc:
        print(f"DARTS case failed: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
