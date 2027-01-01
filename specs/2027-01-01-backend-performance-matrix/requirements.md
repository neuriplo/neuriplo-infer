# Feature Requirements — Backend performance matrix

Roadmap phase: [Phase 10 — Backend performance matrix](../roadmap.md#phase-10--backend-performance-matrix--in-progress)
Branch: `feat/backend-performance-matrix`

## Goal

Complement `docs/BackendCoverage.md`, which records whether a task/backend
cell works, with a per-backend and per-hardware/GPU performance record:
compilation time at build time and inference time at runtime.

## In Scope

- One evidence record per backend and hardware/GPU pair.
- Compile time is a fresh Release configure plus build of `neuriplo-infer`
  with `-DDEFAULT_BACKEND=<backend>` and ccache disabled; record configure,
  build, and total seconds separately.
- Inference time is the runtime `--benchmark --iterations=N` average over a
  still image, with the single-run `data/output/run_report.json` stage values
  recorded separately.
- Record hardware identity: CPU model and count, OS, GPU name, driver version,
  and GPU memory when a GPU is present.
- Record the exact model type, weights/image/labels paths and SHA-256 values,
  backend version, infer commit, and boolean `--use-gpu` setting.
- Measured numbers live in `docs/evidence/*.json`; the Markdown matrix is
  rendered from those records by a script and linked from
  `docs/BackendCoverage.md`. Do not hand-enter timing numbers.
- Validate at least one NVIDIA GPU backend on a Brev GPU instance in addition
  to the script's unit tests. Remote validation artifacts must record the
  instance hardware and must not include credentials or private paths.

## Out of Scope

- CI GPU performance gates. Timings are evidence, not a regression threshold.
- Measuring backends that require hardware absent from the validation machine
  (for example AMD MIGraphX on NVIDIA, or OpenVINO GPU on NVIDIA).
- Claiming a task/backend coverage PASS from a timing run; coverage status stays
  owned by `docs/BackendCoverage.md` and its gate rules.
- Changing the platform benchmarking contract's latency/throughput baseline
  shape or moving measurements into `neuriplo-platform`.

## Decisions

- Measurement and rendering live in `neuriplo-infer`, the owner of
  `docs/BackendCoverage.md` and `docs/evidence/`, per platform ADR 0003.
- The script is stdlib-only Python and emits JSON evidence; the Markdown matrix
  is rendered from JSON so prose does not drift from measured values.
- Binary build time and runtime inference time are separate clocks; model/engine
  compilation, when relevant, is recorded with the backend version and hardware
  rather than conflated with binary build time.

## Constraints and Context

- No new runtime dependency; the collector uses Python standard library only.
- `docs/BackendCoverage.md` status tokens and gate evidence rules are unchanged.
- Evidence must remain ASCII JSON and contain no credentials or private tokens.
- Cross-repo impact: no `neuriplo-tasks`, `neuriplo`, `videocapture`, or
  `neuriplo-kserve-client` change is required.
- Contract surfaces touched: `scripts/backend_perf_matrix.py`,
  `docs/BackendPerformance.md` (generated), `docs/evidence/*.json`,
  `docs/BackendCoverage.md`, and `README.md`.

## Open Questions

- None blocking. GPU validation on Brev was paused after instance cleanup; a
  fresh GPU run remains the closing manual evidence.
