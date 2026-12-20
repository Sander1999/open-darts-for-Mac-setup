#!/bin/bash
set -euo pipefail
export PATH="$TOOLS:/usr/bin:/bin:/usr/sbin:/sbin"
export MACOSX_DEPLOYMENT_TARGET=14.0
ROOT="$(/bin/pwd -P)"
ALIAS="${ROOT#/private}"
PY="$ROOT/pbs/python/bin/python3.11"
JOBS="${JOBS:-3}"
export USER=builder
export CFLAGS="-ffile-prefix-map=$ROOT=. -fdebug-prefix-map=$ROOT=. -ffile-prefix-map=$ALIAS=. -fdebug-prefix-map=$ALIAS=. -I$ROOT/omp/include"
export CXXFLAGS="$CFLAGS"
export LDFLAGS="-L$ROOT/omp/lib"
COMMON=(-G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_OSX_ARCHITECTURES=arm64 -DCMAKE_OSX_DEPLOYMENT_TARGET=14.0 -DCMAKE_C_COMPILER=/usr/bin/clang -DCMAKE_CXX_COMPILER=/usr/bin/clang++ -DCMAKE_POSITION_INDEPENDENT_CODE=ON)
OMP=("-DOpenMP_C_FLAGS=-Xpreprocessor -fopenmp" "-DOpenMP_CXX_FLAGS=-Xpreprocessor -fopenmp" -DOpenMP_C_LIB_NAMES=omp -DOpenMP_CXX_LIB_NAMES=omp "-DOpenMP_omp_LIBRARY=$ROOT/omp/lib/libomp.dylib")
build_install() { cmake --build "$1" --parallel "$JOBS"; cmake --install "$1"; }
DARTS="$ROOT/build/open-darts"
THIRD="$DARTS/thirdparty"
cmake -S "$THIRD/hypre/src" -B "$THIRD/build/hypre" "${COMMON[@]}" "${OMP[@]}" -DHYPRE_BUILD_TESTS=OFF -DHYPRE_BUILD_EXAMPLES=OFF -DHYPRE_ENABLE_MPI=OFF -DHYPRE_ENABLE_OPENMP=ON "-DCMAKE_INSTALL_PREFIX=$THIRD/install"
build_install "$THIRD/build/hypre"
cmake -S "$THIRD/superlu" -B "$THIRD/build/superlu" "${COMMON[@]}" -Denable_single=OFF -Denable_complex=OFF -Denable_complex16=OFF -Denable_double=ON -Denable_internal_blaslib=ON -Denable_blaslib=ON -Denable_fortran=OFF -Denable_tests=OFF -Denable_examples=OFF -DXSDK_INDEX_SIZE=32 -DBUILD_SHARED_LIBS=OFF "-DCMAKE_INSTALL_PREFIX=$THIRD/install"
build_install "$THIRD/build/superlu"
cmake -S "$DARTS" -B "$DARTS/build" "${COMMON[@]}" "${OMP[@]}" -DOPENDARTS_CONFIG=MT -DWITH_PHREEQC=OFF -DWITH_AMGX=OFF -DWITH_CUDSS=OFF "-DPython_EXECUTABLE=$PY"
build_install "$DARTS/build"
cp omp/lib/libomp.dylib "$DARTS/darts/"
printf '%s\n' '2026-12-20' 'Apple silicon CPU MT build' 'v2.1.0 a4689b725d1ffddb32973e0d6cdcb9b64fd5eac2 + Apple Clang packaging' > "$DARTS/darts/build_info.txt"
