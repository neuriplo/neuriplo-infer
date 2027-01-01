# Feature Plan — Backend performance matrix

Derived from `requirements.md`. Numbered groups, dependency order, each ending
in an observable result.

## Group 1 — Foundation

1. Add `scripts/backend_perf_matrix.py` with `measure` and `render`
   subcommands and stdlib-only JSON evidence output.
2. Add `scripts/test_backend_perf_matrix.py` covering benchmark parsing,
   missing-timing rendering, and Markdown rendering.
3. Validate the runtime path with an existing local backend binary before
   spending remote GPU time.

## Group 2 — GPU validation on Brev

4. Provision a single-GPU Brev instance and record its type, GPU, and driver.
5. Build and run a GPU-capable inference backend on a pinned model; write the
   evidence JSON under `docs/evidence/`.
6. Record compile and runtime values for any additional CPU backends on the
   same machine where feasible.
7. Clean up the Brev instance and keep only host-independent evidence in git.

## Group 3 — Documentation and links

8. Render `docs/BackendPerformance.md` from evidence JSON with
   `scripts/backend_perf_matrix.py render`.
9. Link the matrix from `docs/BackendCoverage.md` and the README documentation
   table.
10. Update `CHANGELOG.md` if the change ships as a user-visible docs addition.

## Group 4 — Verification

11. Run the unit tests and the checks declared in `validation.md`.
12. Confirm no coverage status changed solely because a timing run passed.
