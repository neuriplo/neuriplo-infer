#!/usr/bin/env bash
set -euo pipefail

if [[ "$(uname -s)" != "Linux" ]]; then
  echo "Python wheel builds are currently supported on Linux only" >&2
  exit 2
fi

command -v auditwheel >/dev/null || {
  echo "Install auditwheel before building a self-contained wheel" >&2
  exit 2
}

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
tmpdir="$(mktemp -d "${TMPDIR:-/tmp}/neuriplo-python-wheel.XXXXXX")"
trap 'rm -rf "$tmpdir"' EXIT
mkdir -p "$repo_root/dist"

python -m pip wheel --no-deps --wheel-dir "$tmpdir/raw" "$repo_root"
raw_wheels=("$tmpdir"/raw/*.whl)
if [[ ${#raw_wheels[@]} -ne 1 ]]; then
  echo "Expected one raw neuriplo-infer wheel, found ${#raw_wheels[@]}" >&2
  exit 1
fi
auditwheel repair "${raw_wheels[0]}" --wheel-dir "$repo_root/dist"
