#!/usr/bin/env bash
# Build the sdist and one platform wheel per locked platform, reproducibly.
#   scripts/build_wheel.sh [out dir]
#
# For each platform in the lock a wheel is built that bundles exactly that platform's SABRINA
# binaries (verified by SHA-256; never re-stripped or rebuilt):
#   dist/sabrina_reasoner-<v>-py3-none-manylinux_2_17_x86_64.whl   (glibc >= 2.17, GMP, libuv
#     and the C++ runtime are linked statically)
#   dist/sabrina_reasoner-<v>-py3-none-macosx_11_0_arm64.whl
#   dist/sabrina_reasoner-<v>-py3-none-macosx_10_13_x86_64.whl
#   dist/sabrina_reasoner-<v>-py3-none-win_amd64.whl
# The sdist dist/sabrina_reasoner-<v>.tar.gz carries no binaries: it uses a SABRINA found on PATH.
#
# SOURCE_DATE_EPOCH is the last commit's time, so the same commit gives the same archives.
set -euo pipefail
here="$(cd "$(dirname "$0")/.." && pwd)"
out="$(mkdir -p "${1:-$here/dist}" && cd "${1:-$here/dist}" && pwd)"
export SOURCE_DATE_EPOCH="${SOURCE_DATE_EPOCH:-$(git -C "$here" log -1 --format=%ct 2>/dev/null || echo 315532800)}"
pkgbin="$here/src/sabrina/bin"
work="$here/build"
trap 'rm -rf "$pkgbin" "$work/wheel"' EXIT

# Source distribution, without binaries.
rm -rf "$pkgbin"
python3 -m build --sdist --outdir "$out" "$here"
python3 "$here/scripts/normalize_sdist.py" "$out"/sabrina_reasoner-*.tar.gz

# One wheel per locked platform.
for plat in $(python3 "$here/scripts/sabrina_lock.py" platforms); do
  echo "=== building wheel for $plat"
  wheel_tag=$(python3 -c "import sys; sys.path.insert(0, '$here/scripts'); from sabrina_lock import PLATFORMS; print(PLATFORMS['$plat']['wheel_tag'])")
  # Remove every intermediate between iterations: setuptools's `build/lib/sabrina/bin/` is
  # additive, so leftover binaries from one platform would leak into the next wheel.
  rm -rf "$pkgbin" "$work/wheel" "$work/lib" "$work"/bdist.* "$here"/*.egg-info
  mkdir -p "$pkgbin"
  python3 "$here/scripts/sabrina_lock.py" fetch "$work/sabrina-bin-$plat" "$plat"
  cp -a "$work/sabrina-bin-$plat"/. "$pkgbin/"
  # The fetched binaries' mtimes depend on when they were downloaded, so the wheel's zip entries
  # would differ between builds; pin them to SOURCE_DATE_EPOCH for reproducibility.
  find "$pkgbin" -type f -exec touch -d "@$SOURCE_DATE_EPOCH" {} +
  python3 -m build --wheel --outdir "$work/wheel" "$here"
  python3 -m wheel tags --remove --python-tag py3 --abi-tag none --platform-tag "$wheel_tag" \
    "$work"/wheel/sabrina_reasoner-*.whl
  mv "$work"/wheel/sabrina_reasoner-*"$wheel_tag".whl "$out/"
done

( cd "$out" && sha256sum sabrina_reasoner-* )
