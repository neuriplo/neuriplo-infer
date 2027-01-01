# Feature Validation — Backend performance matrix

Written before implementation; execute from this file, do not summarize from
memory.

## Automated

- [x] Unit tests for the measurement script pass:
      `python3 -m unittest discover -s scripts -p 'test_backend_perf_matrix.py'`
- [ ] `python3 scripts/backend_perf_matrix.py render --evidence docs/evidence/*.json --output docs/BackendPerformance.md`
      produces one row per evidence record.
- [ ] Every evidence JSON has `schema_version`, `backend`, `hardware`,
      `compile`, `runtime`, `model`, and `status` fields.
- [ ] At least one evidence JSON records a GPU (`hardware.gpus` non-empty,
      `runtime.use_gpu` true) from a Brev instance.
- [ ] Evidence JSON is ASCII and contains no credentials or private tokens.
- [ ] `docs/BackendCoverage.md` and `README.md` links to the matrix resolve.
- [ ] Default build and test suite still pass:
      `cmake -S . -B build -DCMAKE_BUILD_TYPE=Release && cmake --build build`
      and `ctest --test-dir build-test --output-on-failure` when tests were
      previously built.
- [ ] Generated docs remain in sync:
      `python3 scripts/sync_supported_model_types.py --check`

## Manual

- [ ] Confirm the GPU evidence run used a fresh build directory with ccache
      disabled and `-DDEFAULT_BACKEND=<backend>`.
- [ ] Confirm the runtime command used `--no_display=true` and
      `--benchmark --iterations=N` and the single-run `run_report.json` is
      recorded separately.
- [ ] Confirm `docs/BackendCoverage.md` coverage statuses were not changed by a
      timing run alone.
- [ ] Confirm the Brev instance was cleaned up or its remaining state is
      reported.

## Current Status

- The script and unit tests exist; 6/6 unit tests pass.
- Runtime measurement was exercised locally against existing CPU binaries.
- Brev GPU validation was paused and both Brev instances were deleted before
  collecting GPU evidence; the GPU evidence JSON and rendered
  `docs/BackendPerformance.md` remain open.

## Definition of Done

- [ ] Every requirement in `requirements.md` is implemented or explicitly
      deferred.
- [ ] Nothing in *Out of Scope* was implemented.
- [ ] Deviations from this file are recorded honestly, with what ran instead.
- [ ] Spec, code, evidence, docs, and roadmap tell the same story in the same
      branch.
