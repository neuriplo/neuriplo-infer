# Plan

1. Add a pybind11 module and Python `Runner` wrapper in this repository.
2. Build the module against the existing `neuriplo-infer` static library with
   CMake, while keeping Python support optional for ordinary C++ builds.
3. Load still images through neuriplo-tasks vision I/O, convert to the app's
   BGR image format, then call the same `inferFrame` function as the CLI.
4. Bind task results into Python dictionaries and expose a JSON-compatible
   serialization helper.
5. Add scikit-build-core package metadata, a Python CLI entry point, an
   auditwheel build script, API docs, and focused tests.
6. Build a Linux CPU wheel and exercise import and prediction in a clean
   virtual environment when a usable model artifact is available.
