# Versioning and Changelog

## Overview

This project uses two files to track releases:

| File | Purpose |
|------|---------|
| `VERSION` | Single source of truth for the current version (read by CMake) |
| `CHANGELOG.md` | Human-readable history of notable changes per release |

## VERSION file

Contains a single line like `0.3.0` — a plain `MAJOR.MINOR.PATCH` semver, no suffix.

- CMake reads this file at configure time to set `project(neuriplo-infer VERSION X.Y.Z)`.
- `main` carries the current development version; release metadata lands through a short-lived PR and releases are tagged on verified `main` commits.
- Follows [Semantic Versioning](https://semver.org/).

## CHANGELOG.md

Follows the [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) format.

Sections per release:
- **Added** — new features
- **Changed** — changes to existing functionality
- **Fixed** — bug fixes
- **Removed** — removed features
- **Deprecated** — features marked for future removal

Unreleased work goes under the `[Unreleased]` heading at the top.

## Day-to-day workflow

When merging a PR into `main`, add a line under `[Unreleased]` in the appropriate section. Example:

```markdown
## [Unreleased]

### Added
- Support for new model type `yolo26seg`
```

## Release workflow

This project uses trunk-based development on `main` (platform ADR 0016).
Releases are cut by tagging a verified commit on `main`; no `develop`/`master`
dual-maintenance branch pair exists. The sibling repos (`neuriplo-tasks`,
`neuriplo`, `videocapture`, `neuriplo-kserve-client`) version independently and
must be released and tagged first when their pins move.

1. **Start from current `main`**:
   ```
   git checkout main
   git pull --ff-only origin main
   git checkout -b chore/release-0.3.0
   ```

2. **Pin sibling refs and set VERSION** — run the release helper:
   ```
   scripts/cut_release.sh 0.3.0
   ```
   This sets `VERSION` to `0.3.0` and rewrites `versions.env`, pinning `neuriplo`, `neuriplo-tasks`, `videocapture`, and `neuriplo-kserve-client` each to its **own current release tag**. Siblings version independently — videocapture may stay at an older tag while the others advance. Every pin must be a concrete `vX.Y.Z` tag, never a branch like `main`, `master`, or `develop`. `scripts/validate_release_pins.sh` enforces this, as do the `pre-push` hook and the `release-guard` workflow. Tag the sibling repos *before* cutting the neuriplo-infer release so their tags exist on the remote.

3. **Update CHANGELOG.md** — rename `[Unreleased]` to the new version with today's date, add a fresh empty `[Unreleased]`, and update the comparison links at the bottom.

4. **Open a PR into `main`; merge and tag the verified commit**:
   ```
   git commit -am "release: v0.3.0"
   git push -u origin chore/release-0.3.0
   # open PR -> main; merge after review/CI
   git checkout main
   git pull --ff-only origin main
   git tag -a v0.3.0 -m "Release v0.3.0"
   git push origin v0.3.0
   ```

5. **Verify and publish**: run `scripts/validate_release_pins.sh v0.3.0`
   before tagging. After Release Guard succeeds on the pushed tag, create the
   GitHub Release with that version's changelog section as notes:
   ```bash
   gh release create v0.3.0 --title v0.3.0 --notes-file /tmp/release-notes.md
   ```
   Write `/tmp/release-notes.md` from the release's `CHANGELOG.md` section
   first. A pushed tag alone does not create a GitHub Release. Agent commits
   must include the co-author trailer required by [`AGENTS.md`](../AGENTS.md).
   If a `release/vX.Y` branch is ever used for a targeted historical patch,
   delete it locally and remotely once its tag and GitHub Release exist.
