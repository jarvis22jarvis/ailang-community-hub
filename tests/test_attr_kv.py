#!/usr/bin/env python3
"""Tests for key-value attribute arguments in the hub v4 compiler."""

import importlib.util
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
COMPILER_PATH = REPO_ROOT / "ailang-compiler-v4.py"
SPEC = importlib.util.spec_from_file_location("ailang_compiler_v4", COMPILER_PATH)
compiler = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(compiler)


class TestAttributeKeyValueParsing(unittest.TestCase):
    def test_key_value_attributes(self):
        ast = compiler.parse_and_build_ast(
            """
            @gpu_memory(max="8GB", strategy="paged")
            ai_func Process() -> string {
                using qwen2.5:7b { temperature: 0.1 }
                prompt {# Do work #}
            }
            """
        )
        attr = ast.ai_funcs[0].attributes[0]
        self.assertEqual(attr.name, "gpu_memory")
        self.assertEqual(attr.args, [])
        self.assertEqual(attr.kwargs, {"max": "8GB", "strategy": "paged"})

    def test_mixed_positional_and_kwargs(self):
        ast = compiler.parse_and_build_ast(
            """
            @device("RTX 3070 Ti", vram="8GB", active=true)
            schema HardwareSpec { id: string }
            """
        )
        attr = ast.schemas[0].attributes[0]
        self.assertEqual(attr.args, ["RTX 3070 Ti"])
        self.assertEqual(attr.kwargs, {"vram": "8GB", "active": True})

    def test_legacy_positional_string(self):
        ast = compiler.parse_and_build_ast(
            """
            schema User {
                id: string @description("User profile")
            }
            """
        )
        attr = ast.schemas[0].fields[0].attributes[0]
        self.assertEqual(attr.name, "description")
        self.assertEqual(attr.args, ["User profile"])
        self.assertEqual(attr.kwargs, {})

    def test_legacy_zero_arg_flag(self):
        ast = compiler.parse_and_build_ast(
            """
            @target
            ai_func Run() -> string {
                using gpt4o { temperature: 0.1 }
                prompt {# test #}
            }
            """
        )
        attr = ast.ai_funcs[0].attributes[0]
        self.assertEqual(attr.name, "target")
        self.assertEqual(attr.args, [])
        self.assertEqual(attr.kwargs, {})

    def test_type_preservation_in_kwargs(self):
        ast = compiler.parse_and_build_ast(
            """
            @config(port=8080, ratio=1.5, debug=false)
            schema Config { id: string }
            """
        )
        attr = ast.schemas[0].attributes[0]
        self.assertEqual(
            attr.kwargs,
            {"port": 8080, "ratio": 1.5, "debug": False},
        )

    def test_w401_checks_kwargs_max(self):
        valid = compiler.parse_and_build_ast(
            """
            @gpu_memory(max="8GB", strategy="paged")
            ai_func Process() -> string {
                using qwen2.5:7b { temperature: 0.1 }
                prompt {# Do work #}
            }
            """
        )
        invalid = compiler.parse_and_build_ast(
            """
            @gpu_memory(max="eight", strategy="paged")
            ai_func Process() -> string {
                using qwen2.5:7b { temperature: 0.1 }
                prompt {# Do work #}
            }
            """
        )
        valid_codes = [
            d["code"] for d in compiler.AILangASTValidator.validate_ast(valid)
        ]
        invalid_codes = [
            d["code"] for d in compiler.AILangASTValidator.validate_ast(invalid)
        ]
        self.assertNotIn("W401", valid_codes)
        self.assertIn("W401", invalid_codes)

    def test_examples_still_parse_without_diagnostics(self):
        for path in sorted((REPO_ROOT / "examples").glob("0*.ailang")):
            with self.subTest(example=path.name):
                ast = compiler.parse_and_build_ast(path.read_text())
                diagnostics = compiler.AILangASTValidator.validate_ast(ast)
                self.assertEqual(diagnostics, [])


if __name__ == "__main__":
    unittest.main()
