# open-DARTS 2.1.0 · Apple silicon

## Your first run

Open [the pressure and composition profiles](outputs/two_phase_example/figures/two_phase_profiles.png). The installer ran the upstream water–oil example for one day in 100 cells. The first graph shows pressure along the reservoir. The second shows the composition variable w. Treat this as a check of the installation. It is not a forecast of field behaviour.

[Verification values](outputs/two_phase_example/verification.json) · [Figure notes](outputs/two_phase_example/figures/FIGURES.md) · [Model](open-darts/models/2ph_do/model.py)

## Run another case

Open this folder in VS Code, choose **Terminal → Run Task** and select **open-DARTS 2.1.0 • Run two-phase example**. A new run uses a separate output directory. You can also use any editor with the interpreter shown under **Copy Python path** in Setup.

For a geothermal case, open [the template settings](templates/geothermal/case.json), select **Terminal → Run Task → DARTS: Run configured case in current folder** and inspect the new run under **runs**. The report times are 100, 365 and 1,000 days. See [the workflow](DARTS_WORKFLOW.md) to create a separate editable copy. Only run trusted models. Case files can reference Python code that runs with your permissions.

Optional terminal commands from this folder

```bash
./run_darts.sh
./run_darts.sh darts_case.py new my_geothermal
./run_darts.sh darts_case.py run cases/my_geothermal
```

## Nederlands

Bekijk [de eerste figuur](outputs/two_phase_example/figures/two_phase_profiles.png). De installatie heeft het water-oliemodel van open-DARTS één dag doorgerekend in 100 cellen. Links zie je de druk langs het reservoir, rechts de samenstellingsvariabele w. In [het controlebestand](outputs/two_phase_example/verification.json) staan de bereikte tijd en het aantal stappen.

Open deze map desgewenst in VS Code. Kies **Terminal → Run Task** en selecteer de tweefasenproef. Voor het geothermische voorbeeld open je eerst [case.json](templates/geothermal/case.json) en kies je de taak **DARTS: Run configured case in current folder**. Gebruik alleen modellen die je vertrouwt. De modelcode wordt lokaal uitgevoerd met de rechten van je account.
