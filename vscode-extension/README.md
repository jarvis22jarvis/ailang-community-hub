# AILang VS Code Extension (v0.4.1)

Language support and IDE integration for **.ailang** — the AI-first domain-specific programming language for agentic workflows and structured outputs.

## Features in v0.4.1
* **Syntax Highlighting**: Complete `.tmLanguage.json` for `.ailang` constructs (`schema`, `ai_func`, `@assert`, `@description`, `prompt {# ... #}`).
* **Language Server Protocol (LSP)**: Integrated Python LSP server (`ailang_lsp_server.py`) delivering diagnostics, autocompletion, schema hovering, and dynamic error checking.
* **Ollama & GPU Inference Debugger**: Integration with local Ollama backends, in development (Qwen2.5 / Llama3.1 on RTX 3070 Ti) for real-time JSON token streaming.
* **PartialJSONParser Integration**: Real-time syntax reconciliation and microsecond token repair during streaming LLM inference.
* **VS Code Launch Profiles**: Debug launch configs for `.ailang` scripts, Ollama bridge benchmarks, and task generation.

## Installation
In VS Code:
1. Open Extensions view (`Ctrl+Shift+X`).
2. Click the `...` menu in the top right -> **Install from VSIX...**
3. Select `ailang-vscode-0.4.1.vsix`.
