# Your geothermal model

This case has its own `model.py` and `case.json`. Edit the model physics in
`model.py`; change inputs and saved times in `case.json`.

From the workspace root, run:

```bash
./run_darts.sh darts_case.py run cases/YOUR_CASE_NAME
```

Or select **DARTS: Run configured case in current folder** from VS Code's
**Terminal → Run Task** while this case's `model.py` or `case.json` is open.

Every run goes into its own timestamped folder under `runs/`. The command prints
the exact location. Open the workspace's `RUNS.md`, follow this case's results
link, and open its figure gallery in Markdown preview (`⇧⌘V`). PNG files open
directly in VS Code. Earlier runs remain available.

## Example inputs

The supplied case has 100 cells, each 10 × 10 × 1 m: a 1 km reservoir with an
injector and a producer. It uses the existing simplified liquid-only geothermal
property model. Injection temperature and initial reservoir temperature are
specified in kelvin; plots convert temperature to °C.

The injection rate uses the model's normalized molar units. It is not a field
water rate in m³/day. This is an execution example, not a calibrated geothermal
prediction. Changing a model's inputs requires an appropriate physical review.

## Other DARTS models

Replace `model.py` with an importable DARTS model definition and update
`model_kwargs` to match its constructor. The default factory is `Model`.
Alternatively, define a function such as `build_model()` and set `factory` to
that name. It must return a constructed, uninitialized DARTS model.

The runner calls `init()`, sets the output folder, and runs to the requested
`report_times_days`. Model-local imports and relative input files resolve from
the model directory. Copy those dependencies alongside the model as needed.

Figures are generated for all saved state variables. A pressure/enthalpy model
will show enthalpy unless it also explicitly saves temperature; the plotter does
not infer temperature from enthalpy without the model's fluid properties.
