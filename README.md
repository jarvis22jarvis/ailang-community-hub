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
- `docs/` — `Project_Blueprint_Specification.md` only
- `requirements.txt`, `setup.py`

There is no database, no authentication, and no hosted playground in this repo.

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

Expected output, verified 2026-12-01: 27 passed.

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
