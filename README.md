# ailang Community Hub

A community repository for `.ailang`, an AI-first programming language prototype.

**Status: prototype, in development.** This is not a stable release.
There is no roadmap, no release date, and no hosted service in this repo.

## What is `.ailang`?

`.ailang` is a prototype domain-specific language and compiler toolchain.
A builder writes a schema and prompt functions in `.ailang`, and the
compiler in this repo can transpile them to Python, TypeScript, or Go
client code, with a streaming parser for partial JSON.

It is a work in progress, built by one developer, with help from
community contributions.

## What is in this repo?

- `compiler/` — the Python compiler, LSP server, and Ollama bridge code
- `ailang-compiler-v4.py` — the latest compiler prototype at the repo root
- `client_bindings.py` — generated example output from `examples/01_basic_schema.ailang`
- `examples/` — example `.ailang` programs, including a voice-command example
- `tests/` — the test suite
- `vscode-extension/` — VS Code extension, in development
- `docs/` — `Project_Blueprint_Specification.md`, `FIVE_WAY_PARITY.md`
  (the five .ailang versions side by side), `TYPESCRIPT_STATUS.md` (parked)
- `requirements.txt`, `setup.py`

There is no database, no authentication, and no hosted playground in this repo.

## Diagnostics

Head `d0126e2` (2026-12-09) added diagnostics batch 2: the v4 validator
was ported in and errors halt compilation.

- E201 (undefined type) and E301 (undefined prompt variable): exit 1,
  no output written.
- W401 (suspicious attribute value): warning only, exit 0, output written.
- Examples 01–06 all exit 0 for the py, ts, and go targets.

## Five versions of .ailang

Python is the original. There are four more versions of the same language
in other languages — Go, BrainFuck, Rust (.asra), and TypeScript (parked).
Status, repo links, and what is still open:
[docs/FIVE_WAY_PARITY.md](docs/FIVE_WAY_PARITY.md).

## Quick start

```bash
git clone https://github.com/jarvis22jarvis/ailang-community-hub.git
cd ailang-community-hub
pip install -r requirements.txt
```

Run the tests:

```bash
pytest tests/ -v
```

Expected output, verified 2026-12-10 against head `d0126e2`:
34 passed, 14 subtests passed.

Try your first `.ailang` program:

```bash
cat > hello.ailang << 'EOF'
schema Greeting {
    message: string,
    recipient: string
}
EOF

python compiler/ailang_compiler.py examples/01_basic_schema.ailang -o client_bindings.py -r
```

The generated demo uses simulated JSON tokens. It does not call an
AI model or execute the input program's AI functions.

## Examples

```bash
ls examples/
pytest tests/test_expanded_suite.py -v
```

## VS Code extension (optional, in development)

```bash
cd vscode-extension
npm install
vsce package
code --install-extension ailang-*.vsix
```

## How to contribute

Read [CONTRIBUTING.md](./CONTRIBUTING.md).

Report bugs and ask questions in
[GitHub Issues](https://github.com/jarvis22jarvis/ailang-community-hub/issues)
or
[GitHub Discussions](https://github.com/jarvis22jarvis/ailang-community-hub/discussions).

## License

Apache License 2.0 — see [LICENSE](./LICENSE).
