#!/usr/bin/env python3
"""
Unit Test & Diagnostic Verification Suite for AILang LSP Server Wrapper
Tests JSON-RPC protocol handling, real-time diagnostic reporting, hover tooltips, and completion suggestions.
"""

import unittest
import os
import sys
import json
import importlib.util

# Add compiler and lsp server paths
compiler_dir = os.path.join(os.path.dirname(__file__), '..', 'compiler')
sys.path.insert(0, compiler_dir)

# Import LSP server module
try:
    from ailang_lsp_server import AILangLSPServer, HOVER_DOCS, COMPLETIONS
except ImportError:
    # Fallback: load from file
    lsp_path = os.path.join(compiler_dir, 'ailang_lsp_server.py')
    spec = importlib.util.spec_from_file_location("ailang_lsp_server", lsp_path)
    lsp_module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lsp_module)
    
    AILangLSPServer = getattr(lsp_module, 'AILangLSPServer', None)
    HOVER_DOCS = getattr(lsp_module, 'HOVER_DOCS', {})
    COMPLETIONS = getattr(lsp_module, 'COMPLETIONS', [])


class TestAILangLSPServer(unittest.TestCase):
    """Test suite for AILang Language Server Protocol capabilities."""

    def setUp(self):
        self.server = AILangLSPServer()

    def test_initialize_handshake(self):
        req = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {"processId": 1234}
        }
        resp = self.server.handle_request(req)
        self.assertIsNotNone(resp)
        self.assertEqual(resp["id"], 1)
        self.assertTrue(resp["result"]["capabilities"]["hoverProvider"])
        self.assertEqual(resp["result"]["serverInfo"]["name"], "ailang-language-server")

    def test_valid_document_diagnostics(self):
        valid_code = '''
        @description("User account schema")
        schema UserAccount {
            username: string @description("User handle"),
            balance: float?
        }

        ai_func GetProfile(id: string) -> UserAccount {
            using gpt4o { temperature: 0.1 }
            prompt {# Get user {{ id }} #}
        }
        '''
        req = {
            "jsonrpc": "2.0",
            "method": "textDocument/didOpen",
            "params": {
                "textDocument": {
                    "uri": "file:///workspace/sample.ailang",
                    "text": valid_code
                }
            }
        }
        resp = self.server.handle_request(req)
        self.assertEqual(resp["method"], "textDocument/publishDiagnostics")
        diagnostics = resp["params"]["diagnostics"]
        self.assertEqual(len(diagnostics), 0, f"Expected 0 diagnostics for valid code, got: {diagnostics}")

    def test_malformed_document_diagnostics(self):
        malformed_code = '''
        schema BadSchema {
            username: string,
            age: 
        }
        '''
        req = {
            "jsonrpc": "2.0",
            "method": "textDocument/didOpen",
            "params": {
                "textDocument": {
                    "uri": "file:///workspace/bad.ailang",
                    "text": malformed_code
                }
            }
        }
        resp = self.server.handle_request(req)
        self.assertEqual(resp["method"], "textDocument/publishDiagnostics")
        diagnostics = resp["params"]["diagnostics"]
        self.assertGreater(len(diagnostics), 0)
        error = diagnostics[0]
        self.assertIn("Syntax Error", error["message"])
        self.assertEqual(error["severity"], 1)

    def test_hover_documentation(self):
        # Hover over schema keyword
        self.server.documents["file:///workspace/test.ailang"] = "schema UserAccount {\n  id: string\n}"
        req = {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "textDocument/hover",
            "params": {
                "textDocument": {"uri": "file:///workspace/test.ailang"},
                "position": {"line": 0, "character": 2}
            }
        }
        resp = self.server.handle_request(req)
        self.assertIsNotNone(resp)
        hover_val = resp["result"]["contents"]["value"]
        self.assertIn("`schema`", hover_val)

    def test_completion_items(self):
        req = {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "textDocument/completion",
            "params": {
                "textDocument": {"uri": "file:///workspace/test.ailang"},
                "position": {"line": 0, "character": 0}
            }
        }
        resp = self.server.handle_request(req)
        completions = resp["result"]
        labels = [c["label"] for c in completions]
        self.assertIn("schema", labels)
        self.assertIn("ai_func", labels)
        self.assertIn("@gpu_memory", labels)
        self.assertIn("qwen7b_int4", labels)


if __name__ == "__main__":
    unittest.main(verbosity=2)
