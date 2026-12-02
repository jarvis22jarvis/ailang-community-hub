#!/usr/bin/env python3
"""
Language Server Protocol (LSP v3.17) Diagnostic Server for .ailang
Provides real-time inline diagnostics, autocomplete, hover tooltips, and document sync over JSON-RPC stdio.
"""

import sys
import os
import json
import re
from typing import Dict, Any, List, Optional

# Add path to import compiler module

try:
    from importlib.machinery import SourceFileLoader
    compiler_mod = SourceFileLoader("ailang_compiler_v3", os.path.join(os.path.dirname(__file__), 'ailang-compiler-v3.py')).load_module()
    build_parser = compiler_mod.build_parser
    pp = compiler_mod.pp
except Exception as e:
    build_parser = None
    pp = None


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
    "@assert": "**`@assert(\"...\")`**: Compile-time or runtime validation assertion rule on field values.",
    "channel": "**`channel<T>`**: Strongly typed inter-process message channel for parallel worker communication.",
    "start": "**`start`**: Non-blocking concurrency primitive that kicks off an asynchronous background task.",
    "join": "**`join`**: Synchronizes and waits for a background concurrency task worker to complete."
}

COMPLETIONS = [
    {"label": "schema", "kind": 14, "detail": "Schema declaration", "documentation": "Declare a structured data shape"},
    {"label": "ai_func", "kind": 3, "detail": "AI Prompt Function", "documentation": "Declare a typed LLM prompt function"},
    {"label": "using", "kind": 14, "detail": "Model Configuration", "documentation": "Specify model target and parameters"},
    {"label": "prompt", "kind": 14, "detail": "Prompt Block", "documentation": "Define prompt text template"},
    {"label": "fn", "kind": 3, "detail": "Native Function", "documentation": "Declare a standard algorithm function"},
    {"label": "@description", "kind": 15, "detail": "Metadata Attribute", "documentation": "Attach descriptive text for LLMs"},
    {"label": "@assert", "kind": 15, "detail": "Constraint Attribute", "documentation": "Attach field validation rule"},
    {"label": "@target", "kind": 15, "detail": "Hardware Directive", "documentation": "Target device placement (gpu/cpu)"},
    {"label": "@gpu_memory", "kind": 15, "detail": "VRAM Limit", "documentation": "8GB VRAM ceiling and paged memory"},
    {"label": "string", "kind": 7, "detail": "Primitive Type", "documentation": "UTF-8 text string"},
    {"label": "int", "kind": 7, "detail": "Primitive Type", "documentation": "Signed 64-bit integer"},
    {"label": "float", "kind": 7, "detail": "Primitive Type", "documentation": "64-bit floating point number"},
    {"label": "bool", "kind": 7, "detail": "Primitive Type", "documentation": "Boolean true/false"},
    {"label": "json", "kind": 7, "detail": "Primitive Type", "documentation": "Arbitrary structured JSON object"},
    {"label": "channel", "kind": 7, "detail": "Concurrency Type", "documentation": "Typed message passing channel"},
    {"label": "gpt4o", "kind": 12, "detail": "LLM Target Model", "documentation": "OpenAI GPT-4o multimodal model"},
    {"label": "claude35", "kind": 12, "detail": "LLM Target Model", "documentation": "Anthropic Claude 3.5 Sonnet"},
    {"label": "qwen7b_int4", "kind": 12, "detail": "8GB GPU Model", "documentation": "Qwen-7B 4-bit Quantized Model (8GB VRAM)"}
]


class AILangLSPServer:
    """LSP JSON-RPC Server Engine."""

    def __init__(self):
        self.documents: Dict[str, str] = {}
        self.parser = build_parser() if build_parser else None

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
                            "triggerCharacters": ["@", ":", ">", "<", " "]
                        }
                    },
                    "serverInfo": {
                        "name": "ailang-language-server",
                        "version": "0.3.1"
                    }
                }
            }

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
        if code.strip():
            if self.parser:
                try:
                    self.parser.parse_string(code, parse_all=True)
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
                        "source": "AILang Compiler",
                        "message": f"Syntax Error: {msg}"
                    })
            else:
                # Fallback: simple regex-based validation
                lines = code.split('\n')
                for line_idx, line in enumerate(lines):
                    # Check for incomplete schema definitions
                    if 'schema' in line and '{' in code[:code.find(line) + len(line)]:
                        # Count braces up to this line to see if unclosed
                        prefix = code[:code.find(line) + len(line)]
                        if prefix.count('{') > prefix.count('}'):
                            # Could be unclosed, check rest of document
                            rest_braces = code[code.find(line):].count('{') - code[code.find(line):].count('}')
                            if rest_braces > 0:
                                # Keep checking, might close later
                                pass
                    
                    # Check for incomplete field type (colon followed by nothing or decorator)
                    if re.search(r':\s*(@|\s*$)', line):
                        diagnostics.append({
                            "range": {
                                "start": {"line": line_idx, "character": max(0, len(line.rstrip()) - 1)},
                                "end": {"line": line_idx, "character": max(0, len(line.rstrip()) + 1)}
                            },
                            "severity": 1,
                            "source": "AILang Compiler",
                            "message": "Syntax Error: Missing type specification after colon"
                        })
                    
                    # Check for decorator without type context
                    if re.match(r'\s*@\w+\s*$', line.strip()):
                        diagnostics.append({
                            "range": {
                                "start": {"line": line_idx, "character": 0},
                                "end": {"line": line_idx, "character": len(line.rstrip())}
                            },
                            "severity": 1,
                            "source": "AILang Compiler",
                            "message": "Syntax Error: Decorator in unexpected position"
                        })
                
                # Check for unclosed schema at end of file
                if code.strip().count('{') > code.strip().count('}'):
                    last_line_idx = len(lines) - 1
                    if diagnostics and diagnostics[-1]["range"]["start"]["line"] == last_line_idx:
                        # Already reported an error on last line
                        pass
                    else:
                        diagnostics.append({
                            "range": {
                                "start": {"line": last_line_idx, "character": 0},
                                "end": {"line": last_line_idx, "character": 10}
                            },
                            "severity": 1,
                            "source": "AILang Compiler",
                            "message": "Syntax Error: Unclosed block (missing '}')"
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
        
        # Word under cursor or token matching
        for key, doc in HOVER_DOCS.items():
            if key in line_str:
                return doc
        return "**`.ailang` Language Workspace**: Validated AI-first syntax buffer."


def main():
    server = AILangLSPServer()
    # Read LSP messages over stdio
    buffer = ""
    while True:
        line = sys.stdin.readline()
        if not line:
            break
        if line.startswith("Content-Length:"):
            length = int(line.split(":")[1].strip())
            sys.stdin.readline() # Read empty \r\n
            body = sys.stdin.read(length)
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
