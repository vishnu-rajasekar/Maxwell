#!/bin/sh
# Builds the P5a drivers against the Directional clone in runs/_tools (git-ignored).
# It does not download anything: the clone must already exist at the pinned commit with no local
# changes. Needs Apple clang (C++20) and GMP (Homebrew, /usr/local). Without GMP, Directional's
# fallback BigInteger header has a syntax error. NDEBUG turns off all of Directional's assertions
# (the boundary-loop index assertion fails when the field is not aligned to the boundary); the
# checks P5a relies on are re-done explicitly by the drivers.
set -e
PIN=25738730958f0bfa68289ae628a5cd3c4b719d61
HERE=$(cd "$(dirname "$0")" && pwd)
TOOLS="$HERE/../../../runs/_tools"
DIR="$TOOLS/Directional"
[ -d "$DIR/.git" ] || { echo "no Directional clone at $DIR (P5a does not download it)"; exit 1; }
[ "$(git -C "$DIR" rev-parse HEAD)" = "$PIN" ] || { echo "Directional is not at the pinned commit $PIN"; exit 1; }
[ -z "$(git -C "$DIR" status --short)" ] || { echo "Directional clone has local changes"; exit 1; }
mkdir -p "$TOOLS/bin"
for d in field_to_mesh design_field; do
  clang++ -std=c++20 -O2 -DNDEBUG -DUSE_GMP_ENABLED -I "$DIR/include" -I "$DIR/external/eigen" -I /usr/local/include \
    "$HERE/$d.cpp" -L/usr/local/lib -lgmpxx -lgmp -o "$TOOLS/bin/$d"
done
{ echo "directional $PIN"; echo "flags -std=c++20 -O2 -DNDEBUG -DUSE_GMP_ENABLED -lgmpxx -lgmp"; clang++ --version | head -1
  echo "sources:"; (cd "$HERE" && shasum -a 256 field_to_mesh.cpp design_field.cpp integrate_weighted.h build.sh)
  echo "gmp: $(grep -m1 -E '^ *#define __GNU_MP_VERSION ' /usr/local/include/gmp.h | sed 's/^ *//') (offered under LGPL-3.0-or-later or GPL-2.0-or-later)"
  echo "programs:"; (cd "$TOOLS/bin" && shasum -a 256 field_to_mesh design_field); } > "$TOOLS/bin/build_record.txt"
cat "$TOOLS/bin/build_record.txt"
