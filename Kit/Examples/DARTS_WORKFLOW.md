# General DARTS model workflow

Put each model in its own Python file or case folder. The runner handles output
folders, saved times, run checks, and figures. New cases do not need plotting
code and do not need to be added to a list of known examples.

## 1. Start a geothermal case

From the workspace root:

```bash
./run_darts.sh darts_case.py new my_geothermal
./run_darts.sh darts_case.py run cases/my_geothermal
```

This creates `cases/my_geothermal/model.py`, `case.json`, and a README. Edit
`case.json` for input values and report times and edit `model.py` for the physical
model. The template is the simplified liquid-water teaching model, with 100
cells and reports at days 100, 365, and 1,000. It is not a field-calibrated model.

## 2. Use a model you already have

For a Python file exposing a zero-argument `Model` constructor:

```bash
./run_darts.sh darts_case.py run new_geothermal.py --days 1000
```

To save intermediate profiles as well:

```bash
./run_darts.sh darts_case.py run new_geothermal.py --times 100 365 1000
```

Initial day-zero output is saved automatically. Times are absolute simulation
days, must be positive, and must increase. The runner passes the appropriate
time increment to DARTS for each report.

For constructor parameters, add `case.json` beside the model:

```json
{
  "name": "my_model",
  "model_file": "model.py",
  "factory": "Model",
  "model_kwargs": {},
  "init_kwargs": {},
  "report_times_days": [100, 365, 1000],
  "threads": 2,
  "csv": false
}
```

`model_kwargs` are passed as keyword arguments to the constructor. For example,
the geothermal template's `Model(parameters)` uses `{"parameters": {...}}`.
`init_kwargs` are optional keyword arguments for DARTS `init()`.

Run the configured folder:

```bash
./run_darts.sh darts_case.py run path/to/case_folder
```

If the model needs special construction, define a function such as
`build_model()` in the module and set `factory` to `build_model`. It must return
a constructed, uninitialized DARTS model. The runner calls `init()`,
`set_output()`, and `run()` itself. Model imports and relative data-file paths
resolve from the model's directory. Copy its input files and helper modules
along with the model.

An arbitrary executable `main.py` is not interchangeable with a model
definition. Scripts that already initialize/run models, restart from saved
states, or change operating controls between steps need an adapter that
preserves that behavior. Merely adding a file does not execute it: choose Run
when it is ready.

## 3. Open the figures

Open **[RUNS.md](RUNS.md)**, choose the model, then **Open figures**. In VS Code,
use **Markdown: Open Preview** (`⇧⌘V`) to show the gallery. PNGs open directly.

The folder structure is:

```text
cases/my_geothermal/
  model.py
  case.json
  README.md

runs/my_geothermal-<unique-id>/
  RESULTS.md                # link to the latest run
  latest.json
  <timestamp>-<run-id>/      # each execution gets a new folder
    inputs/                 # model-file copy and resolved settings
    run.json                # completion/failure and settings
    simulation.log
    native.log
    reservoir_solution.h5
    well_data.h5            # where applicable
    plot_geometry.json
    figures/
      FIGURES.md
      index.json
      *.png
      *.svg
```

Different source paths receive different model IDs even when their filenames
match. Earlier runs remain intact. The model-file snapshot records the main
source, not an archive of all imported modules or external datasets.

## What is plotted automatically?

- A time history for every saved state variable: cell minimum, arithmetic mean,
  and maximum.
- One-dimensional spatial profiles at up to four saved times.
- Final scatter projections for multidimensional grids.
- Separate plots for reservoir and well-state files.

Pressure uses bar. Native temperature in kelvin is displayed in °C. Native
enthalpy remains kJ/kmol. Other variables retain their saved names and have
unspecified units. Pressure/enthalpy models do not automatically provide a
temperature field: that needs an actual thermodynamic property export from
the model.

Spatial coordinates are checked against the structured model's active-cell
mapping. For unsupported mappings, plots use cell IDs. Well-state cell IDs
are not interpreted as named wells or measured depths. Three-dimensional
projections are labelled projections. they are not geological cross sections.

Plots demonstrate the saved results. Completion, finite-state checks, and
figures do not establish physical accuracy or geothermal field validation.

## VS Code shortcuts

With the new model open, use **Terminal → Run Task**:

- **DARTS: Run configured case in current folder** reads that folder's `case.json`.
- **DARTS: Run current model file and make figures** asks for the final day and
  runs the current Python model file with its default constructor.

## Regenerate plots or export tables

Without rerunning the simulation:

```bash
./run_darts.sh darts_case.py plot runs/MODEL_ID/RUN_ID
```

To also export native datasets as CSV when running:

```bash
./run_darts.sh darts_case.py run cases/my_geothermal --csv
```

CSV copies go into `readable_exports/`. HDF5 files are retained for full native
output. The original specialized examples and their validation reports remain
available through [FIGURES.md](FIGURES.md). the general runner creates separate
results rather than overwriting those benchmarks.
