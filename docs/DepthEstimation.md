# Depth estimation

Depth estimation runs one still image (or video frame) per invocation through
`DepthEstimationTask` and writes a colored depth visualization to
`data/output/processed_<type>_local.png`. The supported families are listed in
the generated [model-type inventory](generated/supported-model-types.md):
Depth Anything V2, Depth Anything 3 relative and metric, and YOLO26 depth.

## Depth Anything 3 metric depth

Metric DA3 models (`da3metric-large`, `depth-anything-3-metric`) output a
canonical depth map `net_output`. The task converts it to meters with upstream's
formula:

```text
depth_m = focal_length_px * net_output / 300
```

`TaskConfig::focal_length_px` must be a positive finite focal length in pixels
at the **model input resolution** (the average of `fx` and `fy` after resizing
camera intrinsics to the model input). For original-frame intrinsics
`(fx, fy)`, model input `(input_w, input_h)`, and frame `(frame_w, frame_h)`:

```text
focal_length_px = 0.5 * (fx * input_w / frame_w + fy * input_h / frame_h)
```

`DepthEstimation` returns `depth`, `min_depth`, and `max_depth` in meters;
`normalized_depth` remains the min/max `[0,1]` map used for rendering. Metric
models reject a missing or non-positive focal length with
`std::invalid_argument`. Nested any-view DA3 variants remain unsupported.

### Availability in this checkout

`TaskConfig::focal_length_px` was merged to `neuriplo-tasks` `main` after
`v0.10.1`; the `v0.10.1` release pin does not contain it yet. `neuriplo-infer`
feature-detects the field at configure time:

- Building against a `neuriplo-tasks` checkout that has the field enables
  `--focal_length_px`, advertises the DA3 metric model capability, and maps the
  flag to `TaskConfig::focal_length_px`.
- Building against the pinned `v0.10.1` tag still compiles and passes tests,
  but rejects any positive `--focal_length_px` with a clear error until the pin
  is bumped after the next tasks release.

To use the feature now, build against a sibling checkout containing the field:

```bash
cmake -S . -B build-da3-ort -DDEFAULT_BACKEND=ONNX_RUNTIME \
  -DNEURIPLO_INFER_ENABLE_KSERVE=OFF \
  -DFETCHCONTENT_SOURCE_DIR_NEURIPLO-TASKS=/path/to/neuriplo-tasks
cmake --build build-da3-ort -j4

build-da3-ort/app/neuriplo-infer \
  --type=da3metric-large \
  --weights=/path/to/da3metric-large-504.onnx \
  --source=data/capitol.jpg \
  --focal_length_px=500 --batch=1 --use-gpu=false
```

The output is written to `data/output/processed_da3metric-large_local.png`.
The [neuriplo-tasks Depth Anything 3 guide](https://github.com/neuriplo/neuriplo-tasks/blob/main/export/depth_estimation/depth_anything_3/README.md)
has the export command and verified `DA3METRIC-LARGE` contract:
`depth-anything/DA3METRIC-LARGE` (Apache-2.0) exported at fixed 504x504 with
`export_onnx.py --model-name da3metric-large --process-res 504 --fixed-size
--opset 17`, input `image [1,3,504,504]` float32, output `depth [1,504,504]`
float32. The upstream legacy-tracer export traces with a zero dummy input,
which freezes the sky-clipping conditional; the ONNX output is the raw depth
head (including raw sky depth), and the metric formula is applied to it.

### Verified gate

CPU ONNX Runtime 1.28.0 on the Capitol image produced a valid depth render at
`--focal_length_px=500` (`8.4205..91.1072 m` metric range before frame resize,
`7.2283..91.1697 m` after resize to `1016x762`), with the run report status
`success`. See
[`docs/evidence/ort-da3-metric-2026-12-26.json`](evidence/ort-da3-metric-2026-12-26.json).
Only this CPU ORT model/environment is gated; NERT, OpenCV DNN, TensorRT, and
OpenVINO remain unverified for DA3 metric depth.
