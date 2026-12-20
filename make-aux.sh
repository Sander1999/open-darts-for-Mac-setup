#!/bin/bash
set -euo pipefail
export PATH="$TOOLS:/usr/bin:/bin:/usr/sbin:/sbin"
export MACOSX_DEPLOYMENT_TARGET=14.0
ROOT="$(/bin/pwd -P)"
ALIAS="${ROOT#/private}"
PY="$ROOT/pbs/python/bin/python3.11"
JOBS="${JOBS:-3}"
export USER=builder
export CFLAGS="-ffile-prefix-map=$ROOT=. -fdebug-prefix-map=$ROOT=. -ffile-prefix-map=$ALIAS=. -fdebug-prefix-map=$ALIAS=."
export CXXFLAGS="$CFLAGS"
COMMON=(-G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_OSX_ARCHITECTURES=arm64 -DCMAKE_OSX_DEPLOYMENT_TARGET=14.0 -DCMAKE_C_COMPILER=/usr/bin/clang -DCMAKE_CXX_COMPILER=/usr/bin/clang++)
build_install() { cmake --build "$1" --parallel "$JOBS"; cmake --install "$1"; }
OPM="$ROOT/build/dependencies/opm_cpg"
cmake -S "$OPM" -B "$OPM/build" "${COMMON[@]}" "-DCMAKE_INSTALL_PREFIX=$OPM/build" "-DPython_EXECUTABLE=$PY" -DPYBIND11_TEST=OFF
build_install "$OPM/build"
FLASH="$ROOT/build/dependencies/darts-flash"
cmake -S "$FLASH/thirdparty/eigen" -B "$FLASH/thirdparty/build/eigen" "${COMMON[@]}" "-DCMAKE_INSTALL_PREFIX=$FLASH/thirdparty/install" -DBUILD_TESTING=OFF -DEIGEN_BUILD_DOC=OFF
cmake --install "$FLASH/thirdparty/build/eigen"
cmake -S "$FLASH" -B "$FLASH/build" "${COMMON[@]}" "-DCMAKE_INSTALL_PREFIX=$FLASH/install" "-DPython_EXECUTABLE=$PY" "-DEigen3_DIR=$FLASH/thirdparty/install/share/eigen3/cmake" -DENABLE_TESTING=ON
build_install "$FLASH/build"
ctest --test-dir "$FLASH/build" --output-on-failure --parallel "$JOBS"
cp "$FLASH"/install/lib/libflash*.so "$FLASH/dartsflash/"
