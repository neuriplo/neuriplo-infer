# Specs

Spec-driven development for this repository, following the workflow in
[AI Spec-Driven Development](https://olibartfast.ninja/blog/ai-spec-driven-development-workflow.html):
durable intent lives in version-controlled files, not in a prompt. These specs
describe *this repo's own construction*, so they are addressed to whoever — human
or agent — changes it.

```
specs/
├── mission.md                 why this app exists, for whom, what "good" means
├── tech-stack.md              technical boundaries and explicit non-choices
├── roadmap.md                 the remaining delivery order, with status
├── architecture.md            ownership boundaries and runtime flow
├── templates/                 copy these to start a feature packet
│   ├── requirements.md
│   ├── plan.md
│   └── validation.md
└── YYYY-MM-DD-<feature>/      one packet per roadmap phase, created when it starts
    ├── requirements.md        what
    ├── plan.md                how
    └── validation.md          proof
```

The constitution (`mission.md`, `tech-stack.md`, `roadmap.md`, `architecture.md`)
is deliberately short enough to read at the start of every planning task.

## The loop

1. **Pick a phase.** Take the next incomplete phase from
   [`roadmap.md`](roadmap.md); branch `feat/<name>` from `main`; create
   `specs/YYYY-MM-DD-<feature-name>/`.
2. **Interview.** Resolve scope, decisions, and context with the maintainer
   before writing. An unanswered question that could materially change the
   feature gets asked, not assumed.
3. **Write the packet, in order:** `requirements.md`, then `plan.md`, then
   `validation.md` — from [`templates/`](templates/). Validation is written
   *before* implementation.
4. **Implement one task group at a time,** running the closest checks and
   inspecting the diff before moving on.
5. **Validate from `validation.md`,** executing it rather than recalling it.
   Record deviations honestly.
6. **Integrate.** Update `roadmap.md` and `CHANGELOG.md`, propagate any durable
   discovery into `tech-stack.md` or `architecture.md`, then merge spec and code
   together; the mechanics are in [Merging a change branch](#merging-a-change-branch).
7. **Replan.** Delivered work changes what should come next.

## Merging a change branch

The mechanics of step 6 of [the loop](#the-loop): landing a short-lived
`feat/*`, `fix/*`, or `chore/*` branch on trunk `main` (platform ADR 0016).
The feature packet under `specs/YYYY-MM-DD-<feature-name>/` merges in the same
PR as the code.

### 0. Pre-flight

- [ ] Working tree clean (`git status` — no uncommitted changes).
- [ ] On the change branch (`git rev-parse --abbrev-ref HEAD`).
- [ ] All local commits pushed to `origin/feat/<name>`.
- [ ] CI green on the change branch PR/diff (if pushed).
- [ ] App contract checks pass (task routing, supported model types, etc. per `AGENTS.md`).

### 1. Sync the change branch with latest `main`

```bash
git fetch origin
git merge origin/main --no-edit
```

- [ ] Resolve conflicts (if any); commit the merge.
- [ ] **Re-run local checks** after the merge (build, tests, lint) — the merge commit can break things.

```bash
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build

cmake -S . -B build-test -DENABLE_APP_TESTS=ON -DCMAKE_BUILD_TYPE=Release
cmake --build build-test
ctest --test-dir build-test --output-on-failure
```

- [ ] Build + tests pass with zero failures.

### 2. Open / update PR: `feat/<name>` → `main`

- [ ] PR targets `main`.
- [ ] PR title and body match the repo's conventional commit / changelog style.
- [ ] If `AGENTS.md` checklists apply (new task type, model type, docs sync), all items are ticked.

### 3. Merge the PR

- [ ] Merge through the repo's required review/CI gate; keep `main` releasable.
- [ ] Confirm CI passes on the merge result.

### 4. Post-merge cleanup

```bash
git checkout main
git pull --ff-only origin main
```

- [ ] `main` now contains the change.
- [ ] Delete local change branch:

```bash
git branch -d feat/<name>
```

- [ ] Delete remote change branch:

```bash
git push origin --delete feat/<name>
```

- [ ] Confirm gone: `git branch -a | grep feat/<name>` returns nothing.

### Quick reference (change merge)

```bash
# 1. Sync (use feat/<name>, fix/<name>, or chore/<name>)
git checkout feat/<name> && git fetch origin && git merge origin/main

# 2. Verify
cmake --build build && ctest --test-dir build-test --output-on-failure

# 3. Push & PR
git push origin feat/<name>
# → open/merge PR feat/<name> → main via GitHub

# 4. Cleanup
git checkout main && git pull --ff-only
git branch -d feat/<name>
git push origin --delete feat/<name>
```

## Rules that keep this from becoming theater

- **When the requirement changes, update the spec in the same branch as the code.**
  Changing only the code makes the spec misleading; refusing the discovery makes
  it bureaucracy.
- **A discovery with project-wide reach updates the constitution,** not just the
  current packet — otherwise the newest feature follows one rule while older
  specs teach agents another.
- **Not every change needs a packet.** Use the full workflow when ambiguity, risk,
  handoff cost, or multi-step implementation justifies it. A typo fix, a link fix,
  or a one-line guard does not; a `CHANGELOG.md` entry is enough.
- **Specs are an interface, not a memory.** A different agent should be able to
  read this directory, run the checks, and continue the work.

## `specs/` versus `docs/`

`docs/` is for people using or building the project: runtime references,
compatibility matrices, export and dependency guides. Someone *running*
`neuriplo-infer` reads `docs/`. Someone *changing* it reads here.

Three things stay where they are, deliberately:

- **`AGENTS.md` and `CLAUDE.md` stay at the repository root.** Agents look for
  them there by convention; moving them would hide them. `AGENTS.md` remains the
  entry point, and points here.
- **Repository-wide agent rules live in `AGENTS.md`.** Trunk-based workflow, release cleanup,
  and task/model wiring instructions apply to every agent.
- **`docs/capabilities.schema.json` stays in `docs/`.** It is a published machine
  contract that `--capabilities` output is validated against by the
  `capabilities_schema_contract` test and that consumers such as
  [neuriplo-ui](https://github.com/olibartfast/neuriplo-ui) read directly — a
  shipped artifact, not a plan for one.
