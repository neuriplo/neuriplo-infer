# H2-DETR detection and instance segmentation

H2-DETR is a hierarchical hybrid vision transformer detector built on
EdgeCrafter. `neuriplo-tasks` routes H2-DETR detection and instance
segmentation through its existing `ObjectDetectionTask` /
`InstanceSegmentationTask` contracts, sharing the EdgeCrafter two-input
preprocessor and postprocessors.

## Model type strings

- **Detection:** any normalized string starting with `h2detr` that does not
  contain `seg`, e.g. `h2detr`, `h2detr_n`, `h2detr_s`, `h2detr_m`,
  `h2detr_l`, `h2detr_x`, `h2detr_visdrone_s`.
- **Instance segmentation:** any normalized string starting with `h2detr` and
  containing `seg`, e.g. `h2detrseg`, `h2detr_seg_s`, `h2detr_seg_m`,
  `h2detr_seg_l`, `h2detr_seg_x`.

Normalization lowercases and strips whitespace, `-`, and `_`, so
`H2-DETR-SEG-L` routes the same as `h2detr_seg_l`.

## ONNX contract

- Inputs: `images` float32 `[1, 3, H, W]` (default `640x640`) with direct
  resize, BGR→RGB, `[0,1]` scaling and ImageNet mean/std normalization; plus
  `orig_target_sizes` int64 `[1, 2]` carrying the original image
  `[width, height]`.
- Detection outputs: `labels` int64 `[1, 300]`, `boxes` float32
  `[1, 300, 4]` in original-image xyxy pixels, `scores` float32 `[1, 300]`.
- Segmentation outputs: the detection outputs plus `masks` float32
  `[1, 300, 160, 160]` mask logits for a 640 input.
- Pass `--input_sizes='3,640,640;2'` if your backend needs the two-input
  shapes. The upstream exporter declares a symbolic batch dimension but only
  runs at `N=1` (batch 2 fails in the graph's decoder `GatherElements`).

## Usage

Export an ONNX model with the
[neuriplo-tasks H2-DETR detection](https://github.com/neuriplo/neuriplo-tasks/blob/main/export/detection/h2detr/README.md)
or
[segmentation](https://github.com/neuriplo/neuriplo-tasks/blob/main/export/segmentation/h2detr/README.md)
guide, then run:

```bash
# Detection
build-h2detr-ort/app/neuriplo-infer \
  --type=h2detr \
  --weights=/path/to/h2detr_n.onnx \
  --source=data/dog.jpg --labels=labels/coco.names \
  --input_sizes='3,640,640;2' --min_confidence=0.4 \
  --batch=1 --use-gpu=false

# Instance segmentation
build-h2detr-ort/app/neuriplo-infer \
  --type=h2detrseg \
  --weights=/path/to/h2detr_seg_s.onnx \
  --source=data/dog.jpg --labels=labels/coco.names \
  --input_sizes='3,640,640;2' --min_confidence=0.4 --mask_threshold=0.0 \
  --batch=1 --use-gpu=false
```

The outputs are written to `data/output/processed_h2detr_local.png` and
`data/output/processed_h2detrseg_local.png`. H2-DETR masks are logits: the
upstream example thresholds resized logits at `0.0`, so pass
`--mask_threshold=0.0` for exact upstream behavior; the app default remains
`0.50`, applied to the logits by the shared EdgeCrafter postprocessor.

## Availability in this checkout

H2-DETR routing is included in `neuriplo-tasks` v0.11.0 and newer. This
release pins `neuriplo-tasks` v0.11.0, so H2-DETR is advertised and routed out
of the box. `neuriplo-infer` still feature-detects the routing at configure
time for older pins:

- Building against `neuriplo-tasks` v0.11.0 or newer enables `--capabilities`
  advertisement for the `h2detr` / `h2detrseg` families and routes these model
  types end to end.
- Building against older pins such as `v0.10.1` still compiles and passes
  tests, but `--capabilities` does not advertise H2-DETR and `TaskFactory`
  rejects the names with `Unrecognized model type`.
- `docs/generated/supported-model-types.md` is synced to the pinned tasks
  README.

To build against a local `neuriplo-tasks` checkout:

```bash
cmake -S . -B build-h2detr-ort -DDEFAULT_BACKEND=ONNX_RUNTIME \
  -DNEURIPLO_INFER_ENABLE_KSERVE=OFF \
  -DFETCHCONTENT_SOURCE_DIR_NEURIPLO-TASKS=/path/to/neuriplo-tasks
cmake --build build-h2detr-ort -j4
```

## License

H2-DETR source code and model weights are released under the
[H2-DETR Non-Commercial License](https://github.com/Intellindust-AI-Lab/H2-DETR/blob/main/LICENSE.md).
Commercial use requires a separate license from Intellindust. Weights and ONNX
files are not shipped with this repository.

## Verified gate

CPU ONNX Runtime on `h2detr_n` (detection) and `h2detr_seg_s` (segmentation)
exports produced valid rendered results on `data/dog.jpg` with status
`success`. See
[`docs/evidence/ort-h2detr-2026-12-27.json`](evidence/ort-h2detr-2026-12-27.json).
Only those models on CPU ONNX Runtime are gated; NERT, OpenCV DNN,
TensorRT, OpenVINO, and other backends remain unverified for H2-DETR.
