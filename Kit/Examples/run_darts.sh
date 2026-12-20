#!/bin/bash
set -euo pipefail
umask 077
here="$(cd -P "$(dirname "$0")" && pwd)"
py="$HOME/.local/share/python-envs/open-darts-2.1.0-arm64/current/python/bin/python3.11"
if [[ ! -x "$py" ]]; then echo "Open open-DARTS Setup for Apple silicon first." >&2; exit 1; fi
if [[ "$#" -eq 0 ]]; then set -- "$here/run_example.py"; fi
unset PYTHONHOME PYTHONPATH
export PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS="${OMP_NUM_THREADS:-2}"
export OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
export MPLCONFIGDIR="$HOME/Library/Caches/open-darts-2.1.0/matplotlib"
mkdir -p "$MPLCONFIGDIR"
exec "$py" -B -E -s "$@"
