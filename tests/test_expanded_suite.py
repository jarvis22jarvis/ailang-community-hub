#!/usr/bin/env python3
"""
Expanded Test & Stress Harness for AILang Compiler & Toolchain (v0.3.5)
Covers:
  1. Fuzz & Property-Based Random Slice Testing (PartialJSONParser)
  2. Edge-Case AST & Union Type Parsing
  3. Dynamic Pydantic Runtime Execution & Field Assertion Checks
  4. High-Volume Stress & Throughput Benchmarks
  5. LSP Diagnostics & Range Extraction
"""

import unittest
import sys
import os
import random
import time
import json
import importlib.util

# Add compiler directory to path
compiler_dir = os.path.join(os.path.dirname(__file__), '..', 'compiler')
sys.path.insert(0, compiler_dir)

# Import compiler module
try:
    import ailang_compiler as compiler
except ImportError:
    # Fallback: load from file
    compiler_path = os.path.join(compiler_dir, 'ailang_compiler.py')
    spec = importlib.util.spec_from_file_location("ailang_compiler", compiler_path)
    compiler = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(compiler)

# Import LSP module
try:
    from ailang_lsp_server import AILangLSPServer
except ImportError:
    # Fallback: load from file
    lsp_path = os.path.join(compiler_dir, 'ailang_lsp_server.py')
    spec = importlib.util.spec_from_file_location("ailang_lsp_server", lsp_path)
    lsp_module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lsp_module)
    AILangLSPServer = getattr(lsp_module, 'AILangLSPServer', None)

build_parser = getattr(compiler, 'build_parser', None)
compile_source = getattr(compiler, 'compile_source', None)
PartialJSONParser = getattr(compiler, 'PartialJSONParser', None)

class TestFuzzPartialJSONParser(unittest.TestCase):
    """Property-based fuzz testing for PartialJSONParser resiliency under arbitrary token cuts."""

    def setUp(self):
        self.complex_json_str = json.dumps({
            "command_type": "DeviceControl",
            "target_device": "living_room_lights",
            "action": "set_brightness_and_color",
            "parameters": {
                "brightness": 75,
                "color_temp": "warm",
                "nested_array": [1, 2, {"key": "value"}, True, None]
            },
            "confidence": 0.985,
            "tags": ["smart_home", "vibrance", "dimming"]
        })

    def test_random_truncation_resiliency(self):
        """Verify PartialJSONParser never throws an unhandled exception when parsing truncated JSON."""
        random.seed(42)  # Deterministic seed for reproducible tests
        str_len = len(self.complex_json_str)

        for _ in range(150):
            # Pick a random cut index
            cut_idx = random.randint(1, str_len)
            truncated_buf = self.complex_json_str[:cut_idx]
            
            try:
                res = PartialJSONParser.parse_partial(truncated_buf)
                self.assertIsNotNone(res)
                self.assertTrue(isinstance(res, (dict, str, list)))
            except Exception as e:
                self.fail(f"PartialJSONParser crashed on buffer cut at index {cut_idx}: '{truncated_buf}' -> Error: {e}")

    def test_character_by_character_stream_reconciliation(self):
        """Simulate single-character token streaming and verify progressive key population."""
        buf = ""
        states = []
        for char in self.complex_json_str:
            buf += char
            state = PartialJSONParser.parse_partial(buf)
            states.append(state)
        
        # Final state must equal full original dictionary
        final_state = states[-1]
        self.assertIsInstance(final_state, dict)
        self.assertEqual(final_state.get("command_type"), "DeviceControl")
        self.assertEqual(final_state.get("target_device"), "living_room_lights")


class TestEdgeCaseASTParsing(unittest.TestCase):
    """Test suite for complex schemas, nested types, and annotations."""

    def setUp(self):
        self.parser = build_parser()

    def test_multi_attribute_schema_fields(self):
        source = """
        @description("Advanced telemetry event schema")
        schema TelemetryEvent {
            event_id: string @description("UUID v4 identifier"),
            timestamp: float @description("Epoch timestamp in seconds"),
            severity: "Low" | "Medium" | "High" | "Critical",
            payload: json @description("Arbitrary telemetry metadata"),
            is_flagged: bool? @description("Optional flag status")
        }
        """
        ast = self.parser.parse_string(source, parse_all=True)
        self.assertEqual(len(ast), 1)
        schema = ast[0]
        self.assertEqual(schema.name, "TelemetryEvent")
        self.assertEqual(len(schema.fields), 5)
        
        # Check union severity options
        severity_field = schema.fields[2]
        self.assertEqual(severity_field.type_expr.base_type, "union")
        self.assertEqual(len(severity_field.type_expr.union_options), 4)

    def test_prompt_block_with_braces_and_comments(self):
        source = """
        ai_func GenerateCodeSnippet(prompt_text: string) -> string {
            using gpt4o {
                temperature: 0.3
            }
            prompt {#
                Write Python code for: {{ prompt_text }}
                Ensure output is wrapped in ```python ... ``` blocks.
                Handle { JSON braces } properly inside prompts.
            #}
        }
        """
        ast = self.parser.parse_string(source, parse_all=True)
        self.assertEqual(len(ast), 1)
        ai_func = ast[0]
        self.assertEqual(ai_func.name, "GenerateCodeSnippet")
        self.assertIn("Handle { JSON braces } properly", ai_func.prompt_template)


class TestPydanticRuntimeExecution(unittest.TestCase):
    """Compiles .ailang code to Python and executes it to verify live Pydantic model validation."""

    def test_transpiled_pydantic_model_validation(self):
        source = """
        @description("Device status payload")
        schema DeviceStatus {
            device_id: string,
            battery_level: float,
            status: "Online" | "Offline" | "Standby"
        }

        ai_func QueryDeviceStatus(id: string) -> DeviceStatus {
            using gpt4o {
                temperature: 0.1
            }
            prompt {# Query status for device {{ id }} #}
        }
        """
        py_code = compile_source(source, target_lang="python")
        
        # Execute generated code in isolated scope
        scope = {}
        exec(py_code, scope)
        
        self.assertIn("DeviceStatus", scope)
        DeviceStatus = scope["DeviceStatus"]
        
        # Valid instance check
        valid_inst = DeviceStatus(device_id="dev-101", battery_level=94.5, status="Online")
        self.assertEqual(valid_inst.device_id, "dev-101")
        self.assertEqual(valid_inst.status, "Online")
        
        # Invalid status literal check
        from pydantic import ValidationError
        with self.assertRaises(ValidationError):
            DeviceStatus(device_id="dev-102", battery_level=50.0, status="Broken")


class TestStressAndThroughput(unittest.TestCase):
    """Stress testing parser throughput and memory efficiency under heavy repetition."""

    def test_parser_throughput_benchmark(self):
        source = """
        schema BatchItem {
            id: int,
            label: string,
            weight: float
        }
        ai_func ProcessBatch(items: string) -> BatchItem {
            using gpt4o { temperature: 0.0 }
            prompt {# Process batch {{ items }} #}
        }
        """
        parser = build_parser()
        iterations = 300
        start_time = time.perf_counter()
        
        for _ in range(iterations):
            _ = parser.parse_string(source, parse_all=True)
            
        elapsed_ms = (time.perf_counter() - start_time) * 1000
        per_iter_ms = elapsed_ms / iterations
        
        print(f"\n  [Stress Benchmark] Parsed {iterations} ASTs in {elapsed_ms:.2f} ms ({per_iter_ms:.3f} ms/ast)")
        self.assertLess(per_iter_ms, 5.0, "AST parser throughput exceeded 5.0ms per file threshold.")

    def test_streaming_token_reconciliation_stress(self):
        token_chunks = ['{"items": [', '{"id": 1, "name": "Item A"}, ', '{"id": 2, "name": "Item B"}', '], "status": "Done"}']
        iterations = 2000
        
        start_time = time.perf_counter()
        for _ in range(iterations):
            buf = ""
            for chunk in token_chunks:
                buf += chunk
                _ = PartialJSONParser.parse_partial(buf)
                
        elapsed_ms = (time.perf_counter() - start_time) * 1000
        per_chunk_us = (elapsed_ms * 1000) / (iterations * len(token_chunks))
        
        print(f"  [Stress Benchmark] Processed {iterations * len(token_chunks)} streaming tokens in {elapsed_ms:.2f} ms ({per_chunk_us:.2f} µs/token)")
        self.assertLess(per_chunk_us, 20.0, "Streaming repair latency exceeded 20µs per token limit.")


class TestLSPDiagnosticsIntegration(unittest.TestCase):
    """Verify Language Server Protocol diagnostics correctly pinpoint line & column locations."""

    def setUp(self):
        self.lsp = AILangLSPServer()

    def test_lsp_diagnostics_range_precision(self):
        invalid_source = """schema ValidSchema {
    id: int
}

schema BrokenSchema {
    bad_field: @invalid_type
}
"""
        response = self.lsp._get_publish_diagnostics("file:///test.ailang", invalid_source)
        diagnostics = response["params"]["diagnostics"]
        self.assertGreater(len(diagnostics), 0)
        diag = diagnostics[0]
        self.assertEqual(diag["severity"], 1)  # Error severity
        self.assertIn("range", diag)
        self.assertIn("line", diag["range"]["start"])
        self.assertIn("character", diag["range"]["start"])


if __name__ == "__main__":
    print("=================================================================")
    print("       AILANG EXTENDED SUITE & STRESS TEST HARNESS (v0.4)        ")
    print("=================================================================")
    unittest.main()
