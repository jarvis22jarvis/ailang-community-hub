#!/usr/bin/env python3
"""
Unit Test Suite for AILang Compiler Pipeline (v0.3.5)
Tests Lexer, Parser, AST Construction, and Target Code Generators (Python, TypeScript, Go).
"""

import unittest
import os
import sys
import importlib.util
import subprocess
import tempfile
from pathlib import Path

# Add compiler directory to path
compiler_dir = os.path.join(os.path.dirname(__file__), '..', 'compiler')
repo_root = Path(__file__).resolve().parents[1]
sys.path.insert(0, compiler_dir)

# Import compiler module
try:
    import ailang_compiler as compiler_module
except ImportError:
    # Fallback: load from file
    compiler_path = os.path.join(compiler_dir, 'ailang_compiler.py')
    spec = importlib.util.spec_from_file_location("ailang_compiler", compiler_path)
    compiler_module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(compiler_module)

# Try to import key components from the compiler module
try:
    from ailang_compiler import (
        build_parser, parse_type_expr, compile_source,
        ProgramAST, SchemaDef, FieldDef, AIFuncDef, 
        FnDef, ParamDef, TypeExpr, Attribute,
        TargetCodeGenerator
    )
except (ImportError, AttributeError):
    # If direct import fails, get from loaded module
    build_parser = getattr(compiler_module, 'build_parser', None)
    parse_type_expr = getattr(compiler_module, 'parse_type_expr', None)
    compile_source = getattr(compiler_module, 'compile_source', None)
    ProgramAST = getattr(compiler_module, 'ProgramAST', None)
    SchemaDef = getattr(compiler_module, 'SchemaDef', None)
    FieldDef = getattr(compiler_module, 'FieldDef', None)
    AIFuncDef = getattr(compiler_module, 'AIFuncDef', None)
    FnDef = getattr(compiler_module, 'FnDef', None)
    ParamDef = getattr(compiler_module, 'ParamDef', None)
    TypeExpr = getattr(compiler_module, 'TypeExpr', None)
    Attribute = getattr(compiler_module, 'Attribute', None)
    TargetCodeGenerator = getattr(compiler_module, 'TargetCodeGenerator', None)


class TestTypeExpressionParsing(unittest.TestCase):
    """Test type expression resolution and format conversions."""

    def test_primitive_types(self):
        source = 'schema TestPrimitive { f_str: string, f_int: int, f_float: float, f_bool: bool }'
        parser = build_parser()
        ast_items = parser.parse_string(source, parse_all=True)
        schema = ast_items[0]
        self.assertEqual(schema.name, "TestPrimitive")
        types = {f.name: f.type_expr.base_type for f in schema.fields}
        self.assertEqual(types["f_str"], "string")
        self.assertEqual(types["f_int"], "int")
        self.assertEqual(types["f_float"], "float")
        self.assertEqual(types["f_bool"], "bool")

    def test_array_and_optional_types(self):
        source = 'schema TestArrayOpt { list_field: string[], opt_field: int?, opt_arr: float[]? }'
        parser = build_parser()
        ast_items = parser.parse_string(source, parse_all=True)
        schema = ast_items[0]
        fields = {f.name: f.type_expr for f in schema.fields}
        
        self.assertTrue(fields["list_field"].is_array)
        self.assertFalse(fields["list_field"].is_optional)
        
        self.assertFalse(fields["opt_field"].is_array)
        self.assertTrue(fields["opt_field"].is_optional)
        
        self.assertTrue(fields["opt_arr"].is_array)
        self.assertTrue(fields["opt_arr"].is_optional)

    def test_union_literal_types(self):
        source = 'schema TestUnion { status: "Active" | "Inactive" | "Pending" }'
        parser = build_parser()
        ast_items = parser.parse_string(source, parse_all=True)
        schema = ast_items[0]
        union_field = schema.fields[0].type_expr
        self.assertEqual(union_field.base_type, "union")
        # Parser strips quotes from string literals - this is correct behavior
        self.assertEqual(union_field.union_options, ['Active', 'Inactive', 'Pending'])


class TestSchemaAndAttributeParsing(unittest.TestCase):
    """Test parsing of Schema definitions, field attributes, and descriptions."""

    def test_schema_with_attributes(self):
        source = '''
        @description("User Account Schema")
        schema UserProfile {
            username: string @description("Unique handle"),
            age: int @assert("age >= 18")
        }
        '''
        parser = build_parser()
        ast_items = parser.parse_string(source, parse_all=True)
        schema = ast_items[0]
        self.assertEqual(schema.name, "UserProfile")
        self.assertEqual(len(schema.attributes), 1)
        self.assertEqual(schema.attributes[0].name, "description")
        # Parser strips quotes from string arguments - this is correct behavior
        self.assertEqual(schema.attributes[0].args, ['User Account Schema'])
        
        field_attrs = schema.fields[0].attributes
        self.assertEqual(field_attrs[0].name, "description")
        self.assertEqual(field_attrs[0].args, ['Unique handle'])


class TestAIFuncParsing(unittest.TestCase):
    """Test AI Function parsing, model config, and prompt block extraction."""

    def test_ai_func_structure(self):
        source = '''
        ai_func GenerateCode(spec: string, lang: string) -> string {
            using claude35 {
                temperature: 0.1,
                max_tokens: 2000
            }
            prompt {#
                Write a program in {{ lang }} matching this specification:
                {{ spec }}
            #}
        }
        '''
        parser = build_parser()
        ast_items = parser.parse_string(source, parse_all=True)
        ai_func = ast_items[0]
        self.assertTrue(isinstance(ai_func, AIFuncDef))
        self.assertEqual(ai_func.name, "GenerateCode")
        self.assertEqual(len(ai_func.params), 2)
        self.assertEqual(ai_func.params[0].name, "spec")
        self.assertEqual(ai_func.params[1].name, "lang")
        self.assertEqual(ai_func.model_name, "claude35")
        self.assertEqual(ai_func.model_config, {"temperature": 0.1, "max_tokens": 2000})
        self.assertIn("Write a program in {{ lang }}", ai_func.prompt_template)


class TestTargetCodeGenerators(unittest.TestCase):
    """Test Python, TypeScript, and Go code generation from AST."""

    def setUp(self):
        self.source = '''
        @description("Article Analysis Result")
        schema AnalysisResult {
            headline: string @description("Document title"),
            topics: string[],
            sentiment: "Positive" | "Negative",
            rating: float?
        }

        ai_func AnalyzeArticle(text: string) -> AnalysisResult {
            using gpt4o {
                temperature: 0.2
            }
            prompt {#
                Analyze text: {{ text }}
            #}
        }
        '''
        parser = build_parser()
        ast_items = parser.parse_string(self.source, parse_all=True)
        self.ast = ProgramAST()
        for item in ast_items:
            if isinstance(item, SchemaDef):
                self.ast.schemas.append(item)
            elif isinstance(item, AIFuncDef):
                self.ast.ai_funcs.append(item)

    def test_python_generator(self):
        gen = TargetCodeGenerator(self.ast)
        py_code = gen.generate_python()
        self.assertIn("class AnalysisResult(BaseModel):", py_code)
        self.assertIn('headline: str = Field(..., description="Document title")', py_code)
        self.assertIn("topics: List[str]", py_code)
        self.assertIn('sentiment: Literal["Positive", "Negative"]', py_code)
        self.assertIn("rating: Optional[float]", py_code)
        self.assertIn("def AnalyzeArticle(text: str) -> AnalysisResult:", py_code)

    def test_typescript_generator(self):
        gen = TargetCodeGenerator(self.ast)
        ts_code = gen.generate_typescript()
        self.assertIn("export interface AnalysisResult {", ts_code)
        self.assertIn("headline: string;", ts_code)
        self.assertIn("topics: string[];", ts_code)
        self.assertIn('sentiment: "Positive" | "Negative";', ts_code)
        self.assertIn("rating?: number | null;", ts_code)
        self.assertIn("export async function AnalyzeArticle(text: string): Promise<AnalysisResult> {", ts_code)

    def test_go_generator(self):
        gen = TargetCodeGenerator(self.ast)
        go_code = gen.generate_go()
        self.assertIn("type AnalysisResult struct {", go_code)
        self.assertIn('Headline string `json:"headline"`', go_code)
        self.assertIn('Topics []string `json:"topics"`', go_code)
        self.assertIn('Sentiment string `json:"sentiment"`', go_code)
        self.assertIn('Rating *float64 `json:"rating,omitempty"`', go_code)
        self.assertIn("func AnalyzeArticle(ctx context.Context, text string) (*AnalysisResult, error)", go_code)


class TestEndToEndTranspilation(unittest.TestCase):
    """End-to-End compilation tests across target languages."""

    def test_full_pipeline_python(self):
        source = 'schema Item { id: int } ai_func GetItem(id: int) -> Item { using gpt4 { } prompt {# Get {{ id }} #} }'
        py_out = compile_source(source, target_lang="py")
        self.assertIn("class Item(BaseModel):", py_out)
        self.assertIn("def GetItem(id: int) -> Item:", py_out)

    def test_full_pipeline_typescript(self):
        source = 'schema Item { id: int } ai_func GetItem(id: int) -> Item { using gpt4 { } prompt {# Get {{ id }} #} }'
        ts_out = compile_source(source, target_lang="ts")
        self.assertIn("export interface Item {", ts_out)
        self.assertIn("export async function GetItem(id: number): Promise<Item>", ts_out)

    def test_full_pipeline_go(self):
        source = 'schema Item { id: int } ai_func GetItem(id: int) -> Item { using gpt4 { } prompt {# Get {{ id }} #} }'
        go_out = compile_source(source, target_lang="go")
        self.assertIn("type Item struct {", go_out)
        self.assertIn("func GetItem(ctx context.Context, id int64) (*Item, error)", go_out)

    def test_python_demo_runs_for_different_programs(self):
        sources = [
            'schema Item { id: int }',
            'schema Item { id: int } ai_func GetItem(id: int) -> Item { using gpt4 { } prompt {# Get {{ id }} #} }',
        ]
        for source in sources:
            with self.subTest(source=source):
                result = subprocess.run(
                    [sys.executable, "-c", compile_source(source, target_lang="py")],
                    capture_output=True, text=True,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("'message': 'Hello from AILang'", result.stdout)

    def test_cli_propagates_generated_program_failure(self):
        with tempfile.TemporaryDirectory(prefix="ailang test ") as temp_dir:
            source = Path(temp_dir) / "input.ailang"
            output = Path(temp_dir) / "generated.py"
            source.write_text("fn broken() { return ???; }", encoding="utf-8")
            compilers = (
                Path(compiler_dir) / "ailang_compiler.py",
                Path(compiler_dir) / "ailang-compiler-v3.py",
                repo_root / "ailang-compiler-v4.py",
            )
            for compiler_path in compilers:
                with self.subTest(compiler=compiler_path.name):
                    result = subprocess.run(
                        [sys.executable, str(compiler_path), str(source), "-o", str(output), "-r"],
                        capture_output=True, text=True,
                    )
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn("SyntaxError", result.stderr)

    def test_cli_runs_output_with_spaces_in_path(self):
        with tempfile.TemporaryDirectory(prefix="ailang test ") as temp_dir:
            source = Path(temp_dir) / "input.ailang"
            output = Path(temp_dir) / "generated demo.py"
            source.write_text("schema Item { id: int }", encoding="utf-8")
            compilers = (
                Path(compiler_dir) / "ailang_compiler.py",
                Path(compiler_dir) / "ailang-compiler-v3.py",
                repo_root / "ailang-compiler-v4.py",
            )
            for compiler_path in compilers:
                with self.subTest(compiler=compiler_path.name):
                    result = subprocess.run(
                        [sys.executable, str(compiler_path), str(source), "-o", str(output), "-r"],
                        capture_output=True, text=True,
                    )
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertIn("'message': 'Hello from AILang'", result.stdout)


if __name__ == '__main__':
    unittest.main(verbosity=2)
