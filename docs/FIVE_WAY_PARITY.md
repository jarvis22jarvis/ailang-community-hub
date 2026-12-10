# Five-way parity — .ailang in five languages

Python is the original. The other four are versions of the same language,
written in different languages. Status checked 2026-12-10.

| # | Language | Repo | Head | Status |
|---|----------|------|------|--------|
| 1 | Python (original) | [jarvis22jarvis/ailang-community-hub](https://github.com/jarvis22jarvis/ailang-community-hub) | `d0126e2` (2026-12-09) | Baseline. 34 tests passed, 14 subtests passed. |
| 2 | Go | [jarvis22jarvis/GO-Compiler-parity](https://github.com/jarvis22jarvis/GO-Compiler-parity) | `18b2b0d` (2026-12-10) | 18/18 byte-identical to Python across the py, ts, and go targets (6/6 each). Verified 2026-12-10 against `d0126e2`. |
| 3 | BrainFuck | [jarvis22jarvis/BrainFuck-parity](https://github.com/jarvis22jarvis/BrainFuck-parity) | `0fa31b4` (2026-12-10) | 18/18 tests pass. Hub examples 01, 02, 04, 05, 06 byte-identical; 03 correctly refused. Bundled compiler synced to the hub 2026-12-10. |
| 4 | Rust (.asra) | [jarvis22jarvis/asra-first](https://github.com/jarvis22jarvis/asra-first) | `5f66c8b` (2026-12-10) | v0.8.0. All four parity leftovers done, plus five post-v0.8.0 gaps closed. `cargo test` 9 passed, zero warnings. |
| 5 | TypeScript | — (no repo) | — | Parked. See [TYPESCRIPT_STATUS.md](TYPESCRIPT_STATUS.md). |

## 1. Python — the baseline

- Head `d0126e2` (2026-12-09): "Diagnostics batch 2: port v4 validator
  and halt-on-error into compiler/ailang_compiler.py".
- Test suite run 2026-12-10 in a venv (pydantic 2.14.4, pytest):
  34 passed, 14 subtests passed.
- Examples 01–06 all exit 0 for the py, ts, and go targets.
- Bad files: E201 exit 1, no output; E301 exit 1, no output.
  W401 warning only, exit 0, output written.

## 2. Go — passes against the new Python head

- py target, examples 01–06: byte-identical to Python output, all 6.
- ts target, examples 01–06: byte-identical to Python output, all 6
  (verified 2026-12-10, commit `18b2b0d`).
- go target, examples 01–06: byte-identical to Python output, all 6
  (verified 2026-12-10, commit `18b2b0d`).
- rust target: not verifiable — Python has no rust target, so Go's rust
  output (a schema-only stub) has nothing to compare against.
- Bad files: E201 exit 1, halted, no output; E301 exit 1, halted, no output.
- W401: exit 0, warning printed, output generated — matches Python.
- Shared limit: example 03's generated Python does not compile on either
  side (the `fn` body is emitted verbatim, and it is not valid Python).

Full results: [GO-Compiler-parity/docs/PARITY.md](https://github.com/jarvis22jarvis/GO-Compiler-parity/blob/main/docs/PARITY.md).

## 3. BrainFuck — passes, compiler synced

- `verify_pipeline.py`: all 18 tests passed (2026-12-10).
- Generator vs hub examples: 01, 02, 04, 05, 06 byte-identical to the
  repo's `hub-examples/*.bf`; 03 correctly refused (no `ai_func`).
- Synced 2026-12-10: the bundled `ailang_compiler_v4.py` now matches
  hub head `d0126e2` byte-for-byte, and `01_hello_prompt.bf` was
  regenerated with the fixed generator (commit `0fa31b4`).

## 4. Rust (.asra) — v0.8.0, leftovers and gaps done

All four parity-checklist items were finished and pushed 2026-12-10:

- Item 1, union variants: Go/Rust codegen emit all union variants
  (commit `04f2180`).
- Item 2, `channel<string>`: parses as a real Channel, not Custom
  (commit `a6944ad`).
- Item 3, docs: `docs/SYNTAX_SPEC.md` rewritten from v0.6-era text to
  v0.8.0 (commit `d834f72`).
- Item 4, warnings: `cargo build` and `cargo test` run with zero warnings
  (commit `d834f72`).
- `cargo test`: 9 passed, 0 failed.

Five post-v0.8.0 gaps closed 2026-12-10 (commit `5f66c8b`):

- W402 warns for native fns declared but not emitted — they were
  silently dropped before.
- Bridge offline fallback now labelled "MOCK FALLBACK" in code and
  output; a real offline fallback is still open.
- Batch-2 diagnostics now have test coverage.
- W401 format check extended to schema fields and native fns, not
  just ai_funcs.
- `bytes`/`void`/`any` no longer treated as built-in types.

## 5. TypeScript — parked

No separate TypeScript compiler repo exists. Audited from zip bundles;
last audits v4 and v5 on 2026-12-10, still 0/6 byte-identical to Python.
Validator fixed in v5, codegen unchanged.
Details and the bar to return: [TYPESCRIPT_STATUS.md](TYPESCRIPT_STATUS.md).
