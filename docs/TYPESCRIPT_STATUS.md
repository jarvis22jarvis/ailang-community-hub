# TypeScript engine — parked

There is no TypeScript compiler repo. The TypeScript engine was audited
from zip bundles sent 2026-12-08 and parked three times (v1, v2, v3).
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

### v3 — 2026-12-09 (last audit)

Closer, still not mergeable.

- Still 0/6 byte-identical. Example 01 diff down to 17 lines, in one
  category: the entry-point demo section (TypeScript generates a
  "Synchronous Schema-Validated Execution" demo; Python generates a
  "Simulated Token-by-Token Stream Reconciliation" demo).
- Bundled Python compiler still the old base (hash `84313400…`),
  still crashing on import. Third version in a row untouched.
- Rust `Cargo.toml` said version `0.7.0` while `diagnostics.rs` matched
  v0.8.0; bundled Go failed to build.

Full audits: `ailang-v07-ts-audit.md`, `ailang-v07-ts-audit-v2.md`,
`ailang-v07-ts-audit-v3.md` in the project files.

## The bar to return

- All 6 hub examples byte-identical to Python output on the py target.
- The E201 bad file halts with exit 1 and no output written.
- The bundled Python compiler must be the current hub compiler, not the
  old base — the stale bundle was the single biggest blocker in all
  three audits.

Worker queue, execution, benchmark, and `--pre-fro` stay parked with it:
do not present the queue as execution, the benchmark number as
performance, or the `--pre-fro` line as a compliance audit.
