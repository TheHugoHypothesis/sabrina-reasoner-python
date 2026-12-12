#!/usr/bin/env bash
# Build the wheels from the lock, reproducibly.
#   scripts/build_wheel.sh [out dir]
#
# - dist/sabrina_reasoner-<v>-py3-none-manylinux_2_17_x86_64.whl: bundles exactly the locked
#   SABRINA release binaries (verified by SHA-256; never re-stripped or rebuilt). They need only
#   glibc >= 2.17 (GMP, libuv and the C++ runtime are linked statically).
# - dist/sabrina_reasoner-<v>.tar.gz: source only; it uses a SABRINA found on PATH.
#
# SOURCE_DATE_EPOCH is the last commit's time, so the same commit gives the same archives.
set -euo pipefail
here="$(cd "$(dirname "$0")/.." && pwd)"
out="$(mkdir -p "${1:-$here/dist}" && cd "${1:-$here/dist}" && pwd)"
export SOURCE_DATE_EPOCH="${SOURCE_DATE_EPOCH:-$(git -C "$here" log -1 --format=%ct 2>/dev/null || echo 315532800)}"
pkgbin="$here/src/sabrina/bin"
work="$here/build"
trap 'rm -rf "$pkgbin" "$work/wheel"' EXIT

python3 "$here/scripts/sabrina_lock.py" fetch "$work/sabrina-bin"

# Source distribution, without binaries.
rm -rf "$pkgbin"
python3 -m build --sdist --outdir "$out" "$here"
python3 "$here/scripts/normalize_sdist.py" "$out"/sabrina_reasoner-*.tar.gz

# Platform wheel with the locked binaries.
rm -rf "$work/wheel"; mkdir -p "$pkgbin"
for b in sabrina-query sabrina-session; do
  install -m 755 "$work/sabrina-bin/$b" "$pkgbin/$b"
done
python3 -m build --wheel --outdir "$work/wheel" "$here"
python3 -m wheel tags --remove --python-tag py3 --abi-tag none --platform-tag manylinux_2_17_x86_64 \
  "$work"/wheel/sabrina_reasoner-*.whl
mv "$work"/wheel/sabrina_reasoner-*manylinux_2_17_x86_64.whl "$out/"
( cd "$out" && sha256sum sabrina_reasoner-* )
