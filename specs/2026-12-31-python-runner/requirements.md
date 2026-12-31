# Python runner and Linux CPU wheel

## Goal

Add a Python distribution to the existing neuriplo-infer repository. A Python
user can install a Linux CPU wheel, construct a `Runner` around the same
inference pipeline used by the C++ CLI, and run one image through it.

## Requirements

- Provide a `neuriplo_infer.Runner` API that accepts a model path and model
  type, selects an available CPU backend, and predicts from an image path.
- Limit the first API slice to single-image classification and detection.
- Reuse the app's `InferencePipelineBuilder` and per-frame inference path so
  task preprocessing and postprocessing remain consistent with the C++ CLI.
- Return task results in a structured Python form with a JSON-compatible
  conversion.
- Build a Linux CPU wheel through `pyproject.toml` using scikit-build-core and
  pybind11. The package must be installable into a clean virtual environment.
- Accept a backend id and fail clearly when it is unavailable in the wheel.
  The initial wheel does not promise selectable backend extras.
- Keep existing C++ CLI behavior and output schema unchanged.

## Out of scope

- GPU backends, macOS or Windows wheels, PyPI publication, video input, and
  backend extras such as `[onnxruntime]` or `[all]`.
- Specialized task types, NumPy inputs, and full dense image-result exports.
- Defining a stable cross-project SDK or extracting bindings into another repo.
- Changing task semantics or result schemas.

## Acceptance

- A wheel can be built and installed in a clean Python environment on Linux.
- Python can import `neuriplo_infer`, construct a runner, and report its
  compiled backend.
- An image prediction uses the shared C++ pipeline and its results can be
  converted to JSON-compatible data.
- Invalid paths, unsupported backend requests, and model initialization errors
  produce Python exceptions with useful messages.
- C++ configuration/build and relevant existing tests remain valid.
