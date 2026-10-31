#!/bin/sh
# Builds P5c's driver against the promoted source in runs/_tools/libigl_eval (git-ignored). acquire.py must have run first.
# No network, no CMake: it compiles only the named files. The five CoMISo sources are the ones in CoMISo's own minimal
# CMakeLists.txt. No -DNDEBUG: an assertion in MIQ or its helpers should stop a case and be reported.
# CoMISo's ext/OpenBLAS-* folder holds prebuilt Windows files and is never on any path here.
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
T="$HERE/../../../runs/_tools/libigl_eval"
S="$T/src"
[ -f "$T/acquisition.json" ] || { echo "run acquire.py first"; exit 1; }
FLAGS="-std=c++14 -O2 -DINCLUDE_TEMPLATES -w"
INC="-I $S -I $S/eigen -I $S/libigl/include -I $S/CoMISo/ext/gmm-4.2/include"
mkdir -p "$T/bin" "$T/obj"
for f in EigenLDLTSolver MISolver ConstrainedSolver IterativeSolverT GMM_Tools; do
  clang++ $FLAGS $INC -c "$S/CoMISo/Solver/$f.cc" -o "$T/obj/$f.o"
done
clang++ $FLAGS $INC "$HERE/miq_driver.cpp" "$T"/obj/*.o -framework Accelerate -o "$T/bin/miq_driver"
{ echo "flags $FLAGS -framework Accelerate"; clang++ --version | head -1; echo "macOS $(sw_vers -productVersion)"
  echo "sources:"; (cd "$HERE" && shasum -a 256 miq_driver.cpp build.sh acquire.py)
  echo "acquisition: $(shasum -a 256 < "$T/acquisition.json" | cut -d' ' -f1)"
  echo "program:"; (cd "$T/bin" && shasum -a 256 miq_driver); } > "$T/bin/build_record.txt"
cat "$T/bin/build_record.txt"
