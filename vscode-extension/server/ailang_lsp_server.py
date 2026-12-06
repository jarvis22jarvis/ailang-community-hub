#!/usr/bin/env python3
"""
Language Server Protocol (LSP v3.17) Diagnostic Server for .ailang (v0.4.0)
Provides real-time inline diagnostics (syntax + AST semantic analysis with codes E101/E201/E301/W401),
autocomplete, hover tooltips, document sync, and stdio JSON-RPC messaging.
"""

import sys
import os
import json
import re
from typing import Dict, Any, List, Optional
from importlib.machinery import SourceFileLoader

# Relative directory resolution — no hardcoded environment paths
SERVER_DIR = os.path.dirname(os.path.abspath(__file__))
if SERVER_DIR not in sys.path:
    sys.path.insert(0, SERVER_DIR)

compiler_mod = None
build_parser = None
parse_and_build_ast = None
AILangASTValidator = None

# Attempt to load ailang-compiler-v4.py relative to SERVER_DIR or from sys.path
compiler_filenames = ["ailang-compiler-v4.py", "ailang_compiler_v4.py"]
search_dirs = [
    SERVER_DIR,
    os.path.abspath(os.path.join(SERVER_DIR, "..")),
    os.path.abspath(os.path.join(SERVER_DIR, "compiler")),
    os.path.abspath(os.path.join(SERVER_DIR, "..", "compiler")),
    os.path.abspath(os.path.join(SERVER_DIR, "..", "artifacts")),
    os.path.abspath(os.path.join(SERVER_DIR, "..", "scratch")),
]

for d in search_dirs:
    for fname in compiler_filenames:
        target_path = os.path.join(d, fname)
        if os.path.exists(target_path):
            try:
                import importlib.util
                _spec = importlib.util.spec_from_file_location("ailang_compiler_v4", target_path)
                compiler_mod = importlib.util.module_from_spec(_spec)
                _spec.loader.exec_module(compiler_mod)
                build_parser = getattr(compiler_mod, "build_parser", None)
                parse_and_build_ast = getattr(compiler_mod, "parse_and_build_ast", None)
                AILangASTValidator = getattr(compiler_mod, "AILangASTValidator", None)
                if build_parser:
                    break
            except Exception:
                pass
    if compiler_mod and build_parser:
        break

if not compiler_mod or not build_parser:
    try:
        import ailang_compiler_v4 as compiler_mod
        build_parser = getattr(compiler_mod, "build_parser", None)
        parse_and_build_ast = getattr(compiler_mod, "parse_and_build_ast", None)
        AILangASTValidator = getattr(compiler_mod, "AILangASTValidator", None)
    except ImportError:
        pass


# Hover Documentation Registry
HOVER_DOCS = {
    "schema": "**`schema`**: Defines a strongly typed output structure for AI functions or native data models.\n\n*Example:*\n```ailang\n@description(\"User profile\")\nschema UserProfile {\n    username: string,\n    age: int?\n}\n```",
    "ai_func": "**`ai_func`**: Declares an AI-first prompt function with compiler-enforced input/output type contracts.\n\n*Example:*\n```ailang\nai_func Summarize(text: string) -> ArticleSummary {\n    using gpt4o { temperature: 0.2 }\n    prompt {# Analyze: {{ text }} #}\n}\n```",
    "using": "**`using`**: Configures the target LLM model provider and hyperparameters (`temperature`, `max_tokens`, `max_context`).",
    "prompt": "**`prompt`**: Delimits the prompt template block (`{# ... #}`) with mustache variable interpolation (`{{ var }}`).",
    "fn": "**`fn`**: Declares a standard native algorithm or execution block.",
    "@target": "**`@target(\"gpu\")`**: Hardware placement directive mapping function execution directly to GPU or cluster backends.",
    "@gpu_memory": "**`@gpu_memory(max=\"8GB\", strategy=\"paged\")`**: Sets maximum VRAM allocation ceilings and dynamic paged KV-cache policies.",
    "@description": "**`@description(\"...\")`**: Attaches documentation metadata to schemas or fields for LLM prompt context injection.",
    "@assert": "**`@assert(\"...\")`**: Compile-time or runtime validation assertion rule on field values (proposed syntax).",
    "channel": "**`channel<T>`**: Strongly typed inter-process message channel for parallel worker communication.",
    "start": "**`start`**: Non-blocking concurrency primitive that kicks off an asynchronous background task.",
    "join": "**`join`**: Synchronizes and waits for a background concurrency task worker to complete."
}

COMPLETIONS = [
    {"label": "schema", "kind": 14, "detail": "Schema declaration", "documentation": "Declare a structured data shape"},
    {"label": "schema_snippet", "kind": 15, "detail": "Schema Template Snippet", "documentation": "Snippet for defining a schema block", "insertText": "schema ${1:Name} {\n    ${2:field}: ${3:string}\n}"},
    {"label": "ai_func", "kind": 3, "detail": "AI Prompt Function", "documentation": "Declare a typed LLM prompt function"},
    {"label": "ai_func_snippet", "kind": 15, "detail": "AI Function Snippet", "documentation": "Snippet for defining an AI Prompt Function", "insertText": "ai_func ${1:ExtractDetails}(${2:text}: string) -> ${3:ReturnType} {\n    using ${4:gpt4o} {\n        temperature: 0.1\n    }\n    prompt {#\n        ${5:Prompt text here...}\n    #}\n}"},
    {"label": "using", "kind": 14, "detail": "Model Configuration", "documentation": "Specify model target and parameters"},
    {"label": "prompt", "kind": 14, "detail": "Prompt Block", "documentation": "Define prompt text template"},
    {"label": "fn", "kind": 3, "detail": "Native Function", "documentation": "Declare a standard algorithm function"},
    {"label": "@description", "kind": 15, "detail": "Metadata Attribute", "documentation": "Attach descriptive text for LLMs"},
    {"label": "@assert", "kind": 15, "detail": "Constraint Attribute", "documentation": "Attach field validation rule (proposed syntax)"},
    {"label": "@target", "kind": 15, "detail": "Hardware Directive", "documentation": "Target device placement (gpu/cpu)"},
    {"label": "@gpu_memory", "kind": 15, "detail": "VRAM Limit", "documentation": "8GB VRAM ceiling and paged memory"},
    {"label": "string", "kind": 7, "detail": "Primitive Type", "documentation": "UTF-8 text string"},
    {"label": "int", "kind": 7, "detail": "Primitive Type", "documentation": "Signed 64-bit integer"},
    {"label": "float", "kind": 7, "detail": "Primitive Type", "documentation": "64-bit floating point number"},
    {"label": "bool", "kind": 7, "detail": "Primitive Type", "documentation": "Boolean true/false"},
    {"label": "json", "kind": 7, "detail": "Primitive Type", "documentation": "Arbitrary structured JSON object"},
    {"label": "channel", "kind": 7, "detail": "Concurrency Type", "documentation": "Typed message passing channel"},
    {"label": "start", "kind": 14, "detail": "Concurrency Primitive", "documentation": "Non-blocking background thread start"},
    {"label": "join", "kind": 14, "detail": "Concurrency Primitive", "documentation": "Wait for thread synchronization"},
    {"label": "gpt4o", "kind": 12, "detail": "LLM Target Model", "documentation": "OpenAI GPT-4o multimodal model"},
    {"label": "claude35", "kind": 12, "detail": "LLM Target Model", "documentation": "Anthropic Claude 3.5 Sonnet"},
    {"label": "qwen2.5:7b", "kind": 12, "detail": "8GB GPU Model", "documentation": "Qwen 2.5 7B Model"},
    {"label": "deepseek_r1_distill_8b", "kind": 12, "detail": "8GB GPU Model", "documentation": "DeepSeek R1 Distill 8B Model"},
    {"label": "llama3_8b_instruct", "kind": 12, "detail": "8GB GPU Model", "documentation": "Meta Llama 3 8B Instruct Model"}
]


def locate_semantic_diagnostic_range(code: str, sem: Dict[str, Any]) -> Dict[str, Any]:
    """Finds exact line and column range in code for AST semantic diagnostic messages."""
    msg = sem.get("message", "")
    code_id = sem.get("code", "")
    lines = code.splitlines()

    target_word = ""
    target_line = 0
    target_col = 0

    if code_id in ("E101", "E001"):
        match = re.search(r"Duplicate identifier '(?:schema\s+|ai_func\s+|fn\s+)?(\w+)'", msg)
        if match:
            name = match.group(1)
            target_word = name
            found_count = 0
            for l_idx, line_str in enumerate(lines):
                if re.search(r"\b" + re.escape(name) + r"\b", line_str):
                    found_count += 1
                    col = line_str.find(name)
                    target_line = l_idx
                    target_col = max(0, col)
                    if found_count > 1:
                        break

    elif code_id in ("E201", "E002"):
        # Match any variation of "Undefined [return type / field type / type] 'TypeName'"
        match = re.search(r"Undefined\s+(?:[a-zA-Z\s]+\s+)?'(\w+)'", msg)
        if match:
            type_name = match.group(1)
            target_word = type_name
            for l_idx, line_str in enumerate(lines):
                if re.search(r"\b" + re.escape(type_name) + r"\b", line_str):
                    col = line_str.find(type_name)
                    target_line = l_idx
                    target_col = max(0, col)
                    break

    elif code_id in ("E301", "E003"):
        match = re.search(r"Prompt variable '\{\{\s*(\w+)\s*\}\}' is not defined", msg)
        if match:
            var_name = match.group(1)
            target_word = var_name
            for l_idx, line_str in enumerate(lines):
                if "{{" in line_str and var_name in line_str:
                    col = line_str.find(var_name)
                    target_line = l_idx
                    target_col = max(0, col)
                    break

    elif code_id in ("W401", "W001"):
        target_word = "@gpu_memory"
        for l_idx, line_str in enumerate(lines):
            if "@gpu_memory" in line_str:
                col = line_str.find("@gpu_memory")
                target_line = l_idx
                target_col = max(0, col)
                break

    end_col = target_col + len(target_word) if target_word else target_col + 10
    return {
        "start": {"line": target_line, "character": target_col},
        "end": {"line": target_line, "character": max(target_col + 1, end_col)}
    }


class AILangLSPServer:
    """LSP JSON-RPC Server Engine (v0.4.0) targeting Python Hub v4."""

    def __init__(self):
        self.documents: Dict[str, str] = {}
        self.parser = build_parser() if build_parser else None
        self.is_shutdown = False

    def handle_request(self, request: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        method = request.get("method")
        req_id = request.get("id")

        if method == "initialize":
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "capabilities": {
                        "textDocumentSync": 1,  # Full document sync
                        "hoverProvider": True,
                        "completionProvider": {
                            "triggerCharacters": ["@", ":", ">", "<", " ", "{"]
                        }
                    },
                    "serverInfo": {
                        "name": "ailang-language-server",
                        "version": "0.4.0"
                    }
                }
            }

        elif method == "shutdown":
            self.is_shutdown = True
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": None
            }

        elif method == "exit":
            sys.exit(0 if self.is_shutdown else 1)

        elif method == "textDocument/didOpen":
            params = request.get("params", {})
            doc = params.get("textDocument", {})
            uri = doc.get("uri")
            text = doc.get("text", "")
            self.documents[uri] = text
            return self._get_publish_diagnostics(uri, text)

        elif method == "textDocument/didChange":
            params = request.get("params", {})
            uri = params.get("textDocument", {}).get("uri")
            changes = params.get("contentChanges", [])
            if changes:
                text = changes[0].get("text", "")
                self.documents[uri] = text
                return self._get_publish_diagnostics(uri, text)

        elif method == "textDocument/didClose":
            params = request.get("params", {})
            uri = params.get("textDocument", {}).get("uri")
            if uri in self.documents:
                del self.documents[uri]
            return None

        elif method == "textDocument/hover":
            params = request.get("params", {})
            uri = params.get("textDocument", {}).get("uri")
            pos = params.get("position", {})
            text = self.documents.get(uri, "")
            hover_content = self._get_hover_info(text, pos.get("line", 0), pos.get("character", 0))
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "contents": {
                        "kind": "markdown",
                        "value": hover_content
                    }
                } if hover_content else None
            }

        elif method == "textDocument/completion":
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": COMPLETIONS
            }

        return None

    def _get_publish_diagnostics(self, uri: str, code: str) -> Dict[str, Any]:
        diagnostics = []
        parsed_ast = None

        if self.parser and code.strip():
            try:
                self.parser.parse_string(code, parse_all=True)
                if parse_and_build_ast:
                    parsed_ast = parse_and_build_ast(code)
            except Exception as e:
                line_no = getattr(e, "lineno", 1) - 1
                col_no = getattr(e, "col", 1) - 1
                msg = str(e)
                diagnostics.append({
                    "range": {
                        "start": {"line": max(0, line_no), "character": max(0, col_no)},
                        "end": {"line": max(0, line_no), "character": max(0, col_no + 10)}
                    },
                    "severity": 1,  # Error
                    "code": "E000",
                    "source": "AILang Compiler",
                    "message": f"Syntax Error: {msg}"
                })

        # Run AST Semantic Analysis if syntax parsing succeeded
        if parsed_ast and AILangASTValidator:
            semantic_diags = AILangASTValidator.validate_ast(parsed_ast)
            code_canonical_map = {
                "E001": "E101",
                "E002": "E201",
                "E003": "E301",
                "W001": "W401"
            }
            for sem in semantic_diags:
                raw_code = sem.get("code", "")
                norm_code = code_canonical_map.get(raw_code, raw_code)
                diag_range = locate_semantic_diagnostic_range(code, sem)
                diagnostics.append({
                    "range": diag_range,
                    "severity": sem["severity"],
                    "code": norm_code,
                    "source": "AILang AST Semantic Analyzer",
                    "message": sem["message"]
                })

        return {
            "jsonrpc": "2.0",
            "method": "textDocument/publishDiagnostics",
            "params": {
                "uri": uri,
                "diagnostics": diagnostics
            }
        }

    def _get_hover_info(self, text: str, line: int, col: int) -> Optional[str]:
        lines = text.splitlines()
        if line >= len(lines):
            return None
        line_str = lines[line]
        
        for key, doc in HOVER_DOCS.items():
            if key in line_str:
                return doc
        return "**`.ailang` Language Workspace**: Validated AI-first syntax buffer."


def main():
    server = AILangLSPServer()
    
    # Robust multi-line header reader for stdio JSON-RPC
    while True:
        content_length = None
        while True:
            line = sys.stdin.readline()
            if not line:
                return
            line_str = line.strip()
            if not line_str:  # Empty line signals end of headers
                break
            if line_str.lower().startswith("content-length:"):
                parts = line_str.split(":", 1)
                if len(parts) == 2:
                    try:
                        content_length = int(parts[1].strip())
                    except ValueError:
                        pass

        if content_length is None:
            continue

        body = sys.stdin.read(content_length)
        if not body:
            break

        try:
            req = json.loads(body)
            resp = server.handle_request(req)
            if resp:
                resp_json = json.dumps(resp)
                sys.stdout.write(f"Content-Length: {len(resp_json)}\r\n\r\n{resp_json}")
                sys.stdout.flush()
        except Exception:
            pass


if __name__ == "__main__":
    main()
