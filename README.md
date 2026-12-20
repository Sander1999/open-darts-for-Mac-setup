# open-DARTS 2.1.0 for Apple silicon

[**Download open-DARTS Setup for Mac**](https://github.com/Sander1999/open-darts-for-Mac-setup/releases/download/v2.1.0/open-DARTS-2.1.0-Apple-Silicon.zip) · [Release notes and checksums](https://github.com/Sander1999/open-darts-for-Mac-setup/releases/tag/v2.1.0) · [Complete build sources](https://github.com/Sander1999/open-darts-for-Mac-setup/releases/download/v2.1.0/open-DARTS-2.1.0-Mac-Sources.zip)

An independent Mac installer for the [open-DARTS reservoir simulator](https://gitlab.com/open-darts/open-darts/-/tree/v2.1.0). Setup gives your user account a dedicated Python interpreter, runs a reservoir model and opens the results. Homebrew, a compiler, Conda, VS Code and Terminal are optional.

**Before you start** — Use an Apple silicon Mac. The build targets macOS 14 or later and was tested on macOS 27.3. Allow 3 GB of free space and about 243 MB of downloads on first use. The installer uses a local ad hoc signature and has no Apple notarisation. Gatekeeper may block the downloaded app. Check the release source and checksum. See [Apple’s guidance for downloaded apps](https://support.apple.com/en-us/102445). Leave Gatekeeper enabled.

## Start in three steps

1. Download the **Apple Silicon** ZIP above, extract it and open **open-DARTS Setup**.
2. Select **Install and test**. Setup verifies every download, installs Python 3.11.16 and runs the two-phase example for one day in 100 cells. If a download stops, select **Retry** to reuse verified files.
3. Choose **Show plot** to inspect the first result. Choose **Open examples** and open `START.md` for the editable two-phase model, the geothermal template and optional VS Code tasks.

![The installer shows the download size and first simulation before you choose Install and test.](docs/installer.png)

Use **Copy Python path** to select the interpreter in your editor. **Run checks again** tests the installed profile offline. The installer keeps the simulator separate from older installations and writes projects to a separate, user-owned folder. It only runs the bundled verification model during installation. Run other Python models only if you trust their authors.

<details>
<summary>Nederlands</summary>

Download de **Apple Silicon**-ZIP, pak het bestand uit en open **open-DARTS Setup**. Kies **Installeer en test**. De installatie haalt circa 243 MB op en controleert een tweefasenmodel met 100 cellen. Kies **Toon figuur** voor het eerste resultaat of **Open voorbeelden** voor je eigen projectmap. Met **Kopieer Python-pad** stel je een editor naar keuze in.

De installer is lokaal ondertekend en is niet door Apple genotariseerd. macOS kan de gedownloade app blokkeren. Controleer de herkomst en de SHA-256 op de releasepagina en volg zo nodig [de uitleg van Apple](https://support.apple.com/nl-nl/102445). Laat Gatekeeper ingeschakeld.

</details>

## Where your files go

| Item | Location |
| --- | --- |
| Python | `~/.local/share/python-envs/open-darts-2.1.0-arm64/current/python/bin/python3.11` |
| Setup log | `~/.local/share/python-envs/open-darts-2.1.0-arm64/setup.log` |
| Editable examples | `~/Open-DARTS/2.1.0` or a new, uniquely named folder if occupied |
| First simulation | `outputs/two_phase_example` in your example folder |

If you already use 2.0.0, your existing projects keep their interpreter. Select the new interpreter explicitly in a copy of your project and compare results before migrating. Setup does not edit your shell profile or other Python installations.

## Scope and reproducibility

This is a CPU/OpenMP distribution with open-DARTS 2.1.0, DARTS-flash 0.14.0 and OPM grids 1.0.0. CUDA and native PHREEQC and Reaktoro backends are outside this build. The installer checks native imports, grid volume and a numerical reference case. See the [build and test record](BUILD.md#tested-on-apple-silicon) for the comparison with a separate GCC build. They cannot establish accuracy for every model.

For the installer source, tests and build instructions see [BUILD.md](BUILD.md). Use the **Mac Sources** release asset for the complete native dependency sources. GitHub’s automatically generated archives contain the repository files only. The upload includes upstream licence notices. The source and packages retain their respective licences.
