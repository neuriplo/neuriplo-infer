# GTR dense prediction

GTR (Gated Token Recurrence) is a softmax-free linear-attention dense-prediction
family from [Intellindust-AI-Lab/GTR](https://github.com/Intellindust-AI-Lab/GTR).
`neuriplo-tasks` integrates its detection, instance-segmentation, 2D human pose,
and monocular metric-depth exports through the existing task contracts.

## Model type strings

Normalization lowercases and strips whitespace, `-`, and `_`:

- **Object detection:** any string starting with `gtr` without the task markers
  `seg`/`pose`/`depth`/`obb`/`semseg`, e.g. `gtr`, `gtr_s`, `gtr_m`,
  `gtr_s_obj365`.
- **Instance segmentation:** any string starting with `gtr` containing `seg`
  (excluding `semseg`/`semantic`), e.g. `gtrseg`, `gtr_seg_s`,
  `gtrseg_s_coco`.
- **2D human pose:** any string starting with `gtr` containing `pose`, e.g.
  `gtrpose`, `gtr_pose_s`, `gtrpose_s_coco`.
- **Metric depth:** any string starting with `gtr` containing `depth`, e.g.
  `gtrdepth`, `gtr_depth_s`, `gtrdepth_m`.

GTR semantic segmentation (`gtr_semseg*`, `gtrsemseg*`) and oriented object
detection (`gtrobb*`, `gtr_obb*`) are rejected with a clear error: the library
has no semantic-segmentation or rotated-box task/result contract yet.

## ONNX contracts

Detection, instance segmentation, and pose exports use two inputs:

- `images`: float32 `[1, 3, 640, 640]` — direct resize, BGR→RGB, `[0,1]`, then
  ImageNet normalization (`mean=[0.485, 0.456, 0.406]`,
  `std=[0.229, 0.224, 0.225]`).
- `orig_target_sizes`: int64 `[1, 2]` — original `[width, height]`.

Outputs:

| Task | Outputs |
|------|---------|
| Detection | `labels` int64 `[1,300]`, `boxes` float `[1,300,4]` xyxy in original pixels, `scores` float `[1,300]` |
| Instance segmentation | detection outputs plus `masks` float `[1,300,160,160]` logits |
| 2D human pose | `scores` float `[1,60]`, `labels` int64 `[1,60]` (COCO person id 1), `keypoints` float `[1,60,17,2]` in original pixels |

For segmentation, GTR's reference renderer uses `sigmoid(logits) > 0.5`, which
is `logits > 0.0`. The shared C++ segmentation postprocessor applies
`TaskConfig::mask_threshold` to the logits; pass `--mask_threshold=0.0` for
exact upstream behavior (the app default is `0.50`). The C++ pose decoder maps
person label `1` to class `0`, assigns keypoint confidence `1.0` (the export has
no per-keypoint confidence), derives a bounding box from the keypoints, and
defaults to GTR's `scores`/`labels`/`keypoints` output order when metadata omits
output names.

GTR depth uses one input and no size input:

- `images` float32 `[1, 3, 640, 640]`, same ImageNet preprocessing.
- `pred_depth` float32 `[1, 640, 640]` — metric depth in meters directly (no
  focal-length scaling). The C++ task resizes it to the frame and returns
  meters in `depth`/`min_depth`/`max_depth` plus normalized visualization.

## Usage

Export models with the
[neuriplo-tasks GTR guides](https://github.com/neuriplo/neuriplo-tasks/blob/main/export/detection/gtr/README.md)
(also segmentation, pose, and depth guides in the tasks export index), then:

```bash
# Detection
build-gtr-ort/app/neuriplo-infer \
  --type=gtr --weights=/path/to/gtr_s.onnx \
  --source=data/dog.jpg --labels=labels/coco.names \
  --input_sizes='3,640,640;2' --min_confidence=0.4 \
  --batch=1 --use-gpu=false

# Instance segmentation
build-gtr-ort/app/neuriplo-infer \
  --type=gtrseg --weights=/path/to/gtrseg_s.onnx \
  --source=data/dog.jpg --labels=labels/coco.names \
  --input_sizes='3,640,640;2' --min_confidence=0.4 --mask_threshold=0.0 \
  --batch=1 --use-gpu=false

# 2D human pose
build-gtr-ort/app/neuriplo-infer \
  --type=gtrpose --weights=/path/to/gtrpose_s.onnx \
  --source=data/person.jpg --input_sizes='3,640,640;2' \
  --min_confidence=0.25 --batch=1 --use-gpu=false

# Metric depth
build-gtr-ort/app/neuriplo-infer \
  --type=gtrdepth --weights=/path/to/gtrdepth_s.onnx \
  --source=data/dog.jpg --batch=1 --use-gpu=false
```

Outputs are written to `data/output/processed_<type>_local.png`.

## Availability in this checkout

GTR routing is included in `neuriplo-tasks` v0.11.0 and newer. This release
pins `neuriplo-tasks` v0.11.0, so GTR is advertised and routed out of the box.
`neuriplo-infer` still feature-detects the routing at configure time for older
pins:

- Building against `neuriplo-tasks` v0.11.0 or newer enables `--capabilities`
  advertisement for `gtr`, `gtrseg`, `gtrpose`, and `gtrdepth` and routes these
  model types end to end.
- Building against older pins such as `v0.10.1` still compiles and passes
  tests, but `--capabilities` does not advertise GTR and `TaskFactory` rejects
  the names with `Unrecognized model type`.
- `docs/generated/supported-model-types.md` is synced to the pinned tasks
  README.

```bash
cmake -S . -B build-gtr-ort -DDEFAULT_BACKEND=ONNX_RUNTIME \
  -DNEURIPLO_INFER_ENABLE_KSERVE=OFF \
  -DFETCHCONTENT_SOURCE_DIR_NEURIPLO-TASKS=/path/to/neuriplo-tasks
cmake --build build-gtr-ort -j4
```

## License

GTR code and weights are released under the MIT license; weights live in the
[Phoenix8125/GTR](https://huggingface.co/Phoenix8125/GTR) Hugging Face
repository. Weights and ONNX files are not shipped with this repository.

## Verified gate

CPU ONNX Runtime 1.28.0 on `gtr_s` (detection), `gtrseg_s` (instance
segmentation), `gtrpose_s` (pose), and `gtrdepth_s` (metric depth) exports
produced valid rendered results with status `success` on `dog.jpg` / `person.jpg`.
See [`docs/evidence/ort-gtr-2026-12-27.json`](evidence/ort-gtr-2026-12-27.json).
Only these models on CPU ONNX Runtime are gated; NERT, OpenCV DNN, TensorRT,
OpenVINO, and other backends remain unverified for GTR.
