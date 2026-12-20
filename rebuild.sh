#!/bin/bash
# Developer build. Start in a clean source release directory.
set -euo pipefail
umask 022
cd "$(cd -P "$(dirname "$0")" && pwd)"
export TOOLS="${TOOLS:?Set TOOLS to an existing CMake 3.31.10 and Ninja 1.13.2 bin directory}"
[[ "$(uname -s)" == Darwin && "$(uname -m)" == arm64 ]] || { echo "Use a native Apple silicon shell."; exit 1; }
[[ -x "$TOOLS/cmake" && -x "$TOOLS/ninja" && -x "$TOOLS/ctest" ]] || { echo "Check TOOLS"; exit 1; }
[[ -d sources/open-darts && -d sources/dependencies ]] || { echo "Use the full sources in the release assets."; exit 1; }
for entry in build pbs omp omp-tar Product AppIcon.iconset swiftcheck; do
    if [[ -e "$entry" || -L "$entry" ]]; then echo "Use a clean source copy. Found $entry"; exit 1; fi
done
export PYTHONDONTWRITEBYTECODE=1
export MACOSX_DEPLOYMENT_TARGET=14.0
export JOBS="${JOBS:-3}"
export TMPDIR="$PWD/build-temp"
mkdir -p "$TMPDIR" pbs omp omp-tar swiftcheck AppIcon.iconset
shasum -c Sources.sha256
curl -q -fsSL --proto '=https' --proto-redir '=https' --retry 2 -o py311.tgz 'https://github.com/astral-sh/python-build-standalone/releases/download/20260901/cpython-3.11.16%2B20260901-aarch64-apple-darwin-install_only_stripped.tar.gz'
echo '768f05cf200273bbdda9a5955a5a6892a4b22f2a0b1e4b0a9160f5c7fce86816  py311.tgz' | shasum -c -
curl -q -fsSL --proto '=https' --proto-redir '=https' --retry 2 -o omp.conda 'https://conda.anaconda.org/conda-forge/osx-arm64/llvm-openmp-20.1.8-h4a912ad_3.conda'
echo '09585f9d532eab024b0cb17b0797a6b4c381ee1f4e8643a2068b511caf843796  omp.conda' | shasum -c -
tar -xf omp.conda -C omp-tar
for f in omp-tar/*.tar.zst;do tar -xf "$f" -C omp;done
tar -xzf py311.tgz -C pbs
PY="$PWD/pbs/python/bin/python3.11"
"$PY" -IB prepare.py
/bin/bash make-core.sh
/bin/bash make-aux.sh
"$PY" -IB wheels.py
/usr/bin/xcrun swift -module-cache-path "$PWD/swiftcheck" icon.swift AppIcon.iconset
"$PY" -IB packicon.py
"$PY" -IB build_app.py Product
