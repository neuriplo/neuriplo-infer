# Validation

## Completed lightweight checks

- `clang-format` on touched C++ files.
- TOML parsed with Python's `tomllib`.
- Python sources parsed with `ast.parse`.
- `bash -n scripts/package_python_wheel.sh`
- `git diff --check`
- Documentation links added in this branch resolve.

## Remote evidence

Ran on Brev GCP `n2d-standard-8` (8 vCPU, 32 GiB RAM), Ubuntu 22.04. The host's
distribution glog is 0.5.0 and its g++ 11/12 libstdc++ does not expose `size_t`
through the pinned NERT v0.2.0 header, so the builder used gcc-12, glog 0.6.0
installed under `/usr/local`, `CXXFLAGS=-include cstddef`, and patchelf 0.19.3
from pip. The repository CI toolchain (Ubuntu 24.04) already has glog 0.6.0 and
does not need those workarounds.

- Built the sdist and repaired wheel with `./scripts/package_python_wheel.sh`.
  Result: `neuriplo_infer-0.14.0-cp310-cp310-manylinux_2_35_x86_64.whl`.
- Sdist manifest contains no `.env`, `build*/`, or `models/` entries, and a
  wheel built from the extracted sdist succeeded.
- `auditwheel show` reports the wheel is consistent with
  `manylinux_2_35_x86_64`; `ldd` across the extension, `.libs/`, and
  `neuriplo_infer.libs/` reports no missing shared libraries. Non-system
  dependencies (glog, VideoCapture/FFmpeg, and the rest of the audited
  closure) are bundled.
- Installed the wheel in a clean `python3 -m venv` with `pip install --no-index`,
  imported `neuriplo_infer`, observed `available_backends() == ['NERT']`, and
  verified prediction still works after moving the venv directory.
- `python -m unittest discover -s python/tests -v` passed 7/7 tests against the
  classification fixture and the detection fixture (repeated YOLOv10n CPU
  prediction took about 35 s).
- CLI entry points (`neuriplo-infer-python` and `python -m neuriplo_infer`)
  produced the expected JSON.
- Parity against the C++ CLI oracle built from `HEAD` on the same image and
  models: `torchvisionclassifier` matched all five class ids and confidences;
  `yolov10` on YOLOv10n matched all four detections (class ids,
  confidences within 1e-4 relative / 1e-6 absolute, and exact bounding boxes).
- Default C++ test build with `ENABLE_APP_TESTS=ON` built and `ctest` passed
  (155/155).
