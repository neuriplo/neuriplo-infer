# neuriplo-infer Python runner

The first Python wheel targets Linux CPU inference and provides the same
application pipeline as the C++ command line for image classification and
object detection.

```python
from neuriplo_infer import Runner

runner = Runner(
    model="model.onnx",
    model_type="yolov10",
    backend="NERT",
    labels="labels/coco.names",
)
results = runner.predict("data/dog.jpg")
```

`backend` may be omitted to use the wheel's configured default. Available
backend ids are returned by `neuriplo_infer.available_backends()`. The first
release accepts a still-image path and returns a list of JSON-compatible
dictionaries. Detection dictionaries use `class_id`, `class_confidence`, and a
`bbox` with `x`, `y`, `width`, and `height`. Classification dictionaries use
`class_id` and `class_confidence`.

Build and repair a Linux wheel with `auditwheel` so non-system shared libraries
are bundled:

```bash
python -m pip install auditwheel
./scripts/package_python_wheel.sh
python -m pip install dist/neuriplo_infer-*.whl
```

The unrepaired wheel from `python -m pip wheel . --no-deps` may depend on
libraries installed on the build host.
The CMake build needs CMake 3.24, a C++20 compiler, `libgoogle-glog-dev` 0.6 or
newer, `pkg-config`, and FFmpeg development packages for libavcodec,
libavformat, libavutil, and libswscale. Wheel repair needs `patchelf` 0.14.5 or
newer in addition to `auditwheel`. Runtime backend libraries must be included in
the wheel or available on the host. A wheel with backend extras such as
`[onnxruntime]` or `[all]` is not provided by this first slice.
The pinned neuriplo CPU build uses the x86-64-v3 instruction baseline on
x86-64, so that wheel requires a CPU with AVX2 and the other x86-64-v3 features.

The command line entry point accepts one image:

```bash
neuriplo-infer-python --weights model.onnx --type yolov10 --source data/dog.jpg
```

Video, specialized tasks, GPU support, and NumPy array inputs are not part of
the first Python API. It supports the app's single-image classification and
detection task routes.
