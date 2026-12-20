# Build and verification

The installer targets Apple silicon on macOS 14 and later. The reference build used Apple Clang 21.0.0, the macOS 27.3 SDK, CMake 3.31.10, Ninja 1.13.2, CPython 3.11.16, setuptools 84.0.0, ARM64 and the upstream MT CPU configuration. The application uses Swift 5 language mode and AppKit. Compilation is a developer task.

## Build from the complete source release

1. Download and verify **open-DARTS-2.1.0-Mac-Sources.zip** from [the release page](https://github.com/Sander1999/open-darts-for-Mac-setup/releases/tag/v2.1.0). Extract it into a fresh local path without spaces. The installed app works in user paths with spaces. Build tools can impose tighter restrictions.
2. Install Apple command line developer tools and use a directory containing existing CMake 3.31.10, CTest and Ninja 1.13.2 executables. Set `TOOLS` to that directory. Use a developer-tools environment outside the source tree. No change to a default Python installation is required.
3. In the top-level source folder run the following command. Two workers reduce peak memory use. Compilation of the full interpolation profile can take several minutes.

```bash
TOOLS="/absolute/path/to/build-tools/bin" JOBS=2 /bin/bash rebuild.sh
```

The build verifies its vendored sources and retrieves the two hash-pinned developer archives in `rebuild.sh`. It compiles the three native wheels, runs the DARTS-flash checks and packages an ad hoc signed app in `Product`. File dates, linker output and signatures can change archive hashes across builds. Compare numerical results as well as binary dependencies.

## What changes on Mac

- `prepare.py` applies the compatibility changes to a separate working tree. Original sources remain available under `sources`. It qualifies C++ names, evaluates a slice into a temporary array before subtraction and checks for an identical existing interpolator binding before registration. The two mechanical block sizes are constant-initialised from the same ND + 1 and ND + 2 definitions to avoid reading the mode table before it is initialised. Standard ARM64 exception unwinding is retained. A conflicting type raises an error. The full interpolation profile is retained.
- Relative library paths locate the bundled LLVM runtime and linear solver. Apple Clang uses the OpenMP preprocessor flag. Interpolator objects are compiled without link-time optimisation. Solver tolerances, time steps, phase equations and reference model parameters remain unchanged.
- `make-core.sh` builds HYPRE, SuperLU and the MT CPU engine. `make-aux.sh` builds the grid library and DARTS-flash. `wheels.py` checks ARM64 and library paths and preserves the exact upstream OpenMP runtime. Only the OPM package and its metadata are staged for wheel discovery.
- `build_app.py` generates a content manifest whose digest is compiled into the app. `Install.swift` controls interpreter setup and profile activation. `Kit/install.py` verifies each downloaded and bundled wheel, installs offline from the verified files and runs tests. `Window.swift` provides the Dutch and English controls.
- `Kit/one-day.json` contains 208 final state values from the same upstream 2.1.0 model in a separately compiled native Apple silicon GCC build. The example uses two threads. The installation checks relative tolerance 1e-7 and absolute tolerance 1e-9 to allow floating-point differences between toolchains. It also checks the HDF5 output against the computed reservoir state.

## Check the build

Use a disposable home for the first check. The installer downloads its verified dependencies during this test.

```bash
export HOME="$(mktemp -d)"
EXE="$PWD/Product/open-DARTS Setup.app/Contents/MacOS/DartsSetup"
"$EXE" --install
"$EXE" --check
"$HOME/Open-DARTS/2.1.0/run_darts.sh" -c 'import importlib.metadata as m, platform; print(platform.machine(), m.version("open-darts"))'
```

Use a dedicated shell for that example. Run `"$HOME/.local/share/python-envs/open-darts-2.1.0-arm64/current/python/bin/python3.11" -IB checks.py "$EXE"` for the offline negative checks in a disposable home. The GUI and command-line modes share the same installer. An interrupted install leaves the active profile in place. A repair creates a new generation and preserves the prior profile. It also preserves earlier project folders.

The complete release sources include all files used to build the simulator libraries, dependencies and examples. The repository holds the application code and build helpers. For exact source references see [upstream.json](upstream.json). The open-DARTS binary and OPM library carry GPLv3 terms. The upstream open-DARTS source is Apache-2.0 with separately licensed third-party components. Read the notices in `Kit/Licences` and the licence files in the vendored directories.

## Tested on Apple silicon

The native installer was exercised with isolated homes on one Apple silicon Mac running macOS 27.3. A clean GUI test used the public dependency downloads and the same resource digest as the release application. A second check reused the installed environment. A separate CLI test used pre-verified downloads. Tests of a modified resource and an occupied destination stopped before activation.

| Check | Result |
| --- | --- |
| Native modules and corner point grid | Seven modules, one unit cube, six faces and eight nodes |
| Two-phase model | 100 cells, one day, seven accepted steps |
| Liquid-water geothermal example | 100 cells, 1,000 days, 215 accepted steps and no rejected steps |
| Interpolator bindings | 342 matching exported names containing `interpolator_` |
| Selected upstream CPU tests | 83 passed on each build |
| Project runner, plotting and export tests | 23 passed |
| DARTS-flash CTest | 8 passed |

A separate GCC build of the same upstream revision provided comparison states. The maximum absolute difference over 208 state entries was 4.89 × 10⁻¹² after one simulated day in the two-phase example. At geothermal days 100, 365 and 1,000 the largest absolute difference across the three profiles was 6.51 × 10⁻¹¹. These are entry-wise checks of solver state vectors with mixed units. The geothermal launcher produced eight PNG and eight SVG figures and ten CSV files. The reservoir and well HDF5 datasets were checked against the direct run.

The regression subset covered mechanical discretisation, interpolation convergence and linearity, batch and thread consistency, nonlinear solvers and time-step regrowth. The setup was not tested on a separate physical Mac or all supported OS versions. A successful local install cannot confirm Gatekeeper acceptance of a browser download on another device.
