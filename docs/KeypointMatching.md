# Keypoint matching (SuperPoint + LightGlue, MatchAnything)

Keypoint matching runs one still-image pair per invocation. The `--source` flag
takes exactly two still-image paths, separated by a comma. For Sacré-Cœur use
`data/keypoint-matching-lightglue-sacre-coeur1.jpg,data/keypoint-matching-lightglue-sacre-coeur2.jpg`.

The application preprocesses both images in one task call, runs the selected
backend, decodes the tensors, and writes a side-by-side PNG with the matches
drawn. Each image keeps its original coordinates and size; the shorter image
has black padding below it. Copy the output before running the next pair. Logs
report the match count at the strict `--min_confidence` threshold.

## SuperPoint + LightGlue

Build the application feature with a neuriplo-tasks checkout containing the
LightGlue pipeline decoder and empty-match fix (`main` after integration of
commit `f867d5a`). TRT also needs the neuriplo allocator correction in commit
`8c95d5a` (or its successor on `main`). The existing release pins are not yet an
application validation claim for this task.

```bash
cmake -S . -B build-lightglue-ort -DDEFAULT_BACKEND=ONNX_RUNTIME \
  -DNEURIPLO_INFER_ENABLE_KSERVE=OFF \
  -DFETCHCONTENT_SOURCE_DIR_NEURIPLO-TASKS=/path/to/neuriplo-tasks
cmake --build build-lightglue-ort -j4

build-lightglue-ort/app/neuriplo-infer \
  --type=lightglue --weights=/path/to/superpoint_lightglue_pipeline.onnx \
  --source=data/keypoint-matching-phototourism-capitol-98169888-3347710852.jpg,data/keypoint-matching-phototourism-capitol-26757027-6717084061.jpg \
  --batch=2 --input_sizes=1,512,512 --min_confidence=0.2 --use-gpu=false
```

The LightGlue output is written to `data/output/processed_lightglue_local.png`.

On Jetson, build with `-DDEFAULT_BACKEND=TENSORRT` and supply the engine built
for that device and installed TensorRT version via `--weights`, keeping the
same source, shape and threshold arguments. Use `--use-gpu=true`.
Both the packed input and variable-size output tensors are handled by the
shared task/backend libraries. Warmup and benchmark flags currently apply to
single-image workflows and are not supported for this pair workflow.

## MatchAnything (EfficientLoFTR)

MatchAnything requires a neuriplo-tasks checkout containing
`MatchAnythingPreprocessor` and `MatchAnythingPostprocessor` (see
`specs/2026-12-26-matchanything-decoder`; the current pinned v0.10.0 does not
include the decoder yet, so build from the new release or a local checkout). The verified export is the
`transformers` EfficientLoFTR model
[`zju-community/matchanything_eloftr`](https://huggingface.co/zju-community/matchanything_eloftr);
export and probe instructions live in the
[neuriplo-tasks keypoint matching guide](https://github.com/neuriplo/neuriplo-tasks/blob/main/export/keypoint_matching/README.md).
The graph takes one static `pixel_values [1, 2, 3, 832, 832]` pair input, so no
`--input_sizes` override is needed.

```bash
cmake -S . -B build-matchanything-ort -DDEFAULT_BACKEND=ONNX_RUNTIME \
  -DNEURIPLO_INFER_ENABLE_KSERVE=OFF \
  -DFETCHCONTENT_SOURCE_DIR_NEURIPLO-TASKS=/path/to/neuriplo-tasks
cmake --build build-matchanything-ort -j4

build-matchanything-ort/app/neuriplo-infer \
  --type=matchanything --weights=/path/to/matchanything_eloftr.onnx \
  --source=data/keypoint-matching-phototourism-capitol-98169888-3347710852.jpg,data/keypoint-matching-phototourism-capitol-26757027-6717084061.jpg \
  --batch=1 --min_confidence=0.25 --use-gpu=false
```

The output is written to `data/output/processed_matchanything_local.png`. The
`MatchAnything-EloFTR` spelling routes the same way and uses the supplied type
in the output filename. On the Capitol pair this produced 596 matches at
`--min_confidence=0.25` and 261 at `0.5` on CPU ONNX Runtime 1.28.0.

Only the EfficientLoFTR `transformers` export is decoded; other MatchAnything
backbones (for example RoMa) are routed by the task layer but remain unverified
until their ONNX contract is probed. GPU/TensorRT execution has not been gated
for MatchAnything.
