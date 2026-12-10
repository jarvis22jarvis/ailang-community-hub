# TypeScript engine — parked

There is no TypeScript compiler repo. The TypeScript engine was audited
from zip bundles sent 2026-12-08 and parked five times (v1–v5).
Do not install it, do not merge it.

## What the audits found

### v1 — 2026-12-08

- py output 0/6 byte-identical to Python; schema stubs only, 2/6 outputs
  not valid Python.
- Bundled Python compiler was an old pre-attr_kv base (hash `84313400…`)
  that crashed on import with
  `AttributeError: module 'pyparsing' has no attribute 'PyparsingDeprecationWarning'`.
- `attr_kv` missing; model name truncated.
- The CLI printed E201, generated code anyway, and exited 0.
- Worker queue was simulated; the benchmark was a no-op.
- The "4-engine parity suite" executed nothing.

### v2 — 2026-12-08

Genuinely improved, still not mergeable.

- Codegen rewritten: 5/6 outputs valid Python; diffs down to 25 lines
  per example. Still 0/6 byte-identical.
- E201 fixed at library level; `attr_kv` and model names fixed.
- Bundled compiler unchanged — still the old base, still crashing.
- Regressions: no CLI, no `package.json`.

### v3 — 2026-12-09

Closer, still not mergeable.

- Still 0/6 byte-identical. Example 01 diff down to 17 lines, in one
  category: the entry-point demo section (TypeScript generates a
  "Synchronous Schema-Validated Execution" demo; Python generates a
  "Simulated Token-by-Token Stream Reconciliation" demo).
- Bundled Python compiler still the old base (hash `84313400…`),
  still crashing on import. Third version in a row untouched.
- Rust `Cargo.toml` said version `0.7.0` while `diagnostics.rs` matched
  v0.8.0; bundled Go failed to build.

### v4 — 2026-12-10

No new build. The three zips uploaded were byte-identical re-uploads
of the v1/v2/v3 engine zips. Re-run against the current baseline (hub
head `d0126e2`): still 0/6 byte-identical, same diff counts
(17/17/33/17/17/17), same E201 gaps, W401 still deleted, `debug=false`
still a string, E001 still used instead of E101. The Captain's "8/8
validator tests" claim matched nothing in the uploads — the only test
file has 6 tests total.

### v5 — 2026-12-10 (last audit)

First real new build since v3 (`ailang-ts-engine__3.zip`, 28 files).
Validator overhaul is real.

- E101 restored; E201 extended to schema field types, `fn`
  param/return types, and ai_func param types — all five probe cases
  halt with exit 1 and no output. W401 restored, reading
  `attr_kv["max"]`. `debug=false` is boolean again.
- Stale bundled Python compiler and pre-merge Go/Rust trees gone;
  the bundle is TS-only. No `__pycache__`, no hardcoded `/workspace`
  paths.
- Fake benchmark and `--pre-fro` flags removed; CI matches the real
  bundle layout.

Still not mergeable.

- py output still 0/6 byte-identical — byte-identical to v3's output.
  The claimed entry-point demo alignment and verbatim `fn` bodies
  never landed.
- The parity suite's 6/6 is circular: its stored expected outputs are
  the TS output itself, and it never runs the Python compiler.
- Bundle examples 02–05 are not the hub examples (only 01 and 06
  match), so the "6/6" was never measured against the bar.
- E201 message wording still differs from Python's.

Full audits: `ailang-v07-ts-audit.md`, `ailang-v07-ts-audit-v2.md`,
`ailang-v07-ts-audit-v3.md`, `ailang-v07-ts-audit-v4.md`,
`ailang-v07-ts-audit-v5.md` in the project files.

## The bar to return

- All 6 hub examples byte-identical to Python output on the py target.
- The E201 bad file halts with exit 1 and no output written.
- The bundled Python compiler must be the current hub compiler, not the
  old base — the stale bundle was the single biggest blocker in all
  three audits.

Worker queue, execution, benchmark, and `--pre-fro` stay parked with it:
do not present the queue as execution, the benchmark number as
performance, or the `--pre-fro` line as a compliance audit.
