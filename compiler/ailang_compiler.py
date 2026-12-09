#!/usr/bin/env python3
"""
AILang Compiler & Toolchain Prototype (v0.3.5 / v0.4 Prep)
Parses AI-first syntax (.ailang) into executable target Python, TypeScript, or Go client bindings,
includes real-time streaming response handlers, partial schema reconciliation, and AST semantic validation.
"""

import sys
import subprocess
import json
import re
import argparse
from dataclasses import dataclass, field
from typing import List, Dict, Optional, Any
import pyparsing as pp

import warnings
if hasattr(pp, "PyparsingDeprecationWarning"):
    warnings.filterwarnings("ignore", category=pp.PyparsingDeprecationWarning)

# ==============================================================================
# 1. AST DEFINITIONS & STREAMING PARSER HELPER
# ==============================================================================

@dataclass
class Attribute:
    name: str
    args: List[Any] = field(default_factory=list)
    kwargs: Dict[str, Any] = field(default_factory=dict)

@dataclass
class TypeExpr:
    base_type: str
    is_array: bool = False
    is_optional: bool = False
    union_options: List[str] = field(default_factory=list)

@dataclass
class FieldDef:
    name: str
    type_expr: TypeExpr
    attributes: List[Attribute] = field(default_factory=list)

@dataclass
class SchemaDef:
    name: str
    fields: List[FieldDef]
    attributes: List[Attribute] = field(default_factory=list)

@dataclass
class ParamDef:
    name: str
    type_expr: TypeExpr

@dataclass
class AIFuncDef:
    name: str
    params: List[ParamDef]
    return_type: Optional[TypeExpr]
    model_name: str
    model_config: Dict[str, Any]
    prompt_template: str
    attributes: List[Attribute] = field(default_factory=list)

@dataclass
class Statement:
    raw_code: str

@dataclass
class FnDef:
    name: str
    params: List[ParamDef]
    return_type: Optional[TypeExpr]
    body: List[Statement]
    attributes: List[Attribute] = field(default_factory=list)

@dataclass
class ProgramAST:
    schemas: List[SchemaDef] = field(default_factory=list)
    ai_funcs: List[AIFuncDef] = field(default_factory=list)
    fns: List[FnDef] = field(default_factory=list)

class PartialJSONParser:
    """Token-by-token stream parser for partial JSON reconciliation."""
    @staticmethod
    def parse_partial(raw_buffer: str) -> Dict[str, Any]:
        cleaned = raw_buffer.strip()
        if not cleaned:
            return {}
        open_braces = cleaned.count("{") - cleaned.count("}")
        open_brackets = cleaned.count("[") - cleaned.count("]")
        in_quote = cleaned.count('"') % 2 != 0

        repaired = cleaned
        if in_quote:
            repaired += '"'
        repaired += "]" * max(0, open_brackets)
        repaired += "}" * max(0, open_braces)

        try:
            return json.loads(repaired)
        except Exception:
            return {"raw_stream_buffer": cleaned}

# ==============================================================================
# 2. PARSER IMPLEMENTATION
# ==============================================================================

def build_parser():
    LPAR, RPAR, LBRACE, RBRACE, LBRACK, RBRACK, COLON, COMMA, SEMI = map(pp.Suppress, "(){}[]:,;")
    ARROW = pp.Suppress("->")
    AT = pp.Suppress("@")

    ident = pp.Word(pp.alphanums + "_").set_name("identifier")

    int_lit = pp.Regex(r"-?\d+").set_parse_action(lambda t: int(t[0]))
    float_lit = pp.Regex(r"-?\d+\.\d+").set_parse_action(lambda t: float(t[0]))
    string_lit = pp.QuotedString('"', esc_char='\\')
    bool_lit = (pp.Keyword("true") | pp.Keyword("false")).set_parse_action(
        lambda t: t[0] == "true"
    )
    prompt_lit = pp.Regex(r"\{#[\s\S]*?#\}").set_parse_action(lambda t: t[0][2:-2].strip())

    attr_raw_expr = float_lit | int_lit | string_lit | bool_lit | ident
    attr_kv_pair = (ident + pp.Suppress("=") + attr_raw_expr).set_parse_action(
        lambda t: (t[0], t[1])
    )
    attr_arg_item = attr_kv_pair | attr_raw_expr
    attr_args = pp.Suppress("(") + pp.delimited_list(attr_arg_item) + pp.Suppress(")")

    def parse_attribute(tokens):
        args = []
        kwargs = {}
        for item in tokens[1:]:
            if isinstance(item, tuple) and len(item) == 2:
                kwargs[item[0]] = item[1]
            else:
                args.append(item)
        return Attribute(name=tokens[0], args=args, kwargs=kwargs)

    attribute = (AT + ident + pp.Optional(attr_args)).set_parse_action(parse_attribute)

    array_suffix = pp.Literal("[]")
    opt_suffix = pp.Literal("?")

    single_type = (string_lit | ident) + pp.ZeroOrMore(array_suffix | opt_suffix)
    type_expr = pp.delimited_list(single_type, delim="|").set_parse_action(
        lambda t: parse_type_expr(t)
    )

    field_def = (ident + COLON + type_expr + pp.ZeroOrMore(attribute)).set_parse_action(
        lambda t: FieldDef(name=t[0], type_expr=t[1], attributes=t[2:])
    )

    schema_def = (pp.ZeroOrMore(attribute) + pp.Keyword("schema") + ident + LBRACE + pp.Optional(pp.delimited_list(field_def)) + RBRACE).set_parse_action(
        lambda t: parse_schema_def(t)
    )

    config_setting = ident + COLON + attr_raw_expr
    # Model names are not plain identifiers: Ollama / provider names can
    # contain dots, colons and hyphens, e.g. qwen2.5:7b, gpt-4o, claude-3-5.
    model_ident = pp.Word(pp.alphanums + "_-.:").set_name("model name")
    using_block = pp.Keyword("using") + model_ident + LBRACE + pp.Optional(pp.delimited_list(config_setting)) + RBRACE
    prompt_block = pp.Keyword("prompt") + prompt_lit

    param_item = (ident + COLON + type_expr).set_parse_action(lambda t: ParamDef(name=t[0], type_expr=t[1]))
    param_list = pp.Optional(pp.delimited_list(param_item))

    ai_func_def = (
        pp.ZeroOrMore(attribute) + pp.Keyword("ai_func") + ident + LPAR + param_list + RPAR +
        pp.Optional(ARROW + type_expr) + LBRACE + using_block + prompt_block + RBRACE
    ).set_parse_action(lambda t: parse_ai_func_def(t))

    stmt_raw = pp.Regex(r"[^{};]+;?").set_parse_action(lambda t: Statement(raw_code=t[0].strip()))
    fn_body = LBRACE + pp.ZeroOrMore(stmt_raw) + RBRACE
    fn_def = (
        pp.ZeroOrMore(attribute) + pp.Keyword("fn") + ident + LPAR + param_list + RPAR +
        pp.Optional(ARROW + type_expr) + fn_body
    ).set_parse_action(lambda t: parse_fn_def(t))

    top_item = schema_def | ai_func_def | fn_def
    program = pp.ZeroOrMore(top_item)
    program.ignore(pp.cppStyleComment)
    program.ignore(pp.cStyleComment)
    return program

def parse_type_expr(tokens):
    raw_list = list(tokens)
    if len(raw_list) == 1 and isinstance(raw_list[0], TypeExpr):
        return raw_list[0]

    clean_items = [str(x) for x in raw_list if str(x) not in ("|", "[]", "?")]
    is_arr = "[]" in raw_list
    is_opt = "?" in raw_list

    if len(clean_items) > 1:
        return TypeExpr(base_type="union", is_array=is_arr, is_optional=is_opt, union_options=clean_items)

    base = clean_items[0] if clean_items else str(raw_list[0])
    return TypeExpr(base_type=base, is_array=is_arr, is_optional=is_opt)

def parse_schema_def(tokens):
    attrs = []
    idx = 0
    while idx < len(tokens) and isinstance(tokens[idx], Attribute):
        attrs.append(tokens[idx])
        idx += 1
    idx += 1 # skip 'schema'
    name = tokens[idx]
    idx += 1
    fields = [f for f in tokens[idx:] if isinstance(f, FieldDef)]
    return SchemaDef(name=name, fields=fields, attributes=attrs)

def parse_ai_func_def(tokens):
    attrs = []
    idx = 0
    while idx < len(tokens) and isinstance(tokens[idx], Attribute):
        attrs.append(tokens[idx])
        idx += 1
    idx += 1 # skip 'ai_func'
    name = tokens[idx]
    idx += 1
    params = []
    while idx < len(tokens) and isinstance(tokens[idx], ParamDef):
        params.append(tokens[idx])
        idx += 1
    ret_type = None
    if idx < len(tokens) and isinstance(tokens[idx], TypeExpr):
        ret_type = tokens[idx]
        idx += 1
    idx += 1 # skip 'using'
    model_name = tokens[idx]
    idx += 1
    config = {}
    while idx < len(tokens) and tokens[idx] != "prompt":
        if isinstance(tokens[idx], str) and idx + 1 < len(tokens):
            config[tokens[idx]] = tokens[idx+1]
            idx += 2
        else:
            idx += 1
    idx += 1 # skip 'prompt'
    prompt_tmpl = tokens[idx] if idx < len(tokens) else ""
    return AIFuncDef(
        name=name, params=params, return_type=ret_type,
        model_name=model_name, model_config=config,
        prompt_template=prompt_tmpl, attributes=attrs
    )

def parse_fn_def(tokens):
    attrs = []
    idx = 0
    while idx < len(tokens) and isinstance(tokens[idx], Attribute):
        attrs.append(tokens[idx])
        idx += 1
    idx += 1 # skip 'fn'
    name = tokens[idx]
    idx += 1
    params = []
    while idx < len(tokens) and isinstance(tokens[idx], ParamDef):
        params.append(tokens[idx])
        idx += 1
    ret_type = None
    if idx < len(tokens) and isinstance(tokens[idx], TypeExpr):
        ret_type = tokens[idx]
        idx += 1
    body = [b for b in tokens[idx:] if isinstance(b, Statement)]
    return FnDef(name=name, params=params, return_type=ret_type, body=body, attributes=attrs)

# ==============================================================================
# 3. AST SEMANTIC VALIDATOR
# ==============================================================================

class AILangASTValidator:
    """Performs static semantic analysis & diagnostic generation on ProgramAST."""

    PRIMITIVE_TYPES = {"string", "int", "float", "bool", "json", "image", "bytes", "union", "any", "void"}

    # Diagnostic code ranges:
    #   E101  duplicate identifier
    #   E201  undefined type / schema
    #   E301  undefined prompt variable
    #   W401  invalid @gpu_memory format (warning)

    @classmethod
    def _check_type(cls, type_expr, owner, diagnostics):
        """E201: every named type must be a primitive or a declared schema."""
        if type_expr is None:
            return
        # A union is a set of literal values (e.g. "Admin" | "User"),
        # not type names, so there is nothing to resolve.
        if type_expr.union_options:
            return
        names = [type_expr.base_type]
        for name in names:
            if name not in cls.PRIMITIVE_TYPES and name not in {s for s in cls._declared_schemas}:
                diagnostics.append({
                    "severity": 1,
                    "message": f"Semantic Error: Undefined type '{name}' referenced in {owner}.",
                    "code": "E201"
                })

    _declared_schemas = set()

    @classmethod
    def validate_ast(cls, ast: ProgramAST) -> List[Dict[str, Any]]:
        diagnostics = []
        declared_schemas = {s.name for s in ast.schemas}
        cls._declared_schemas = declared_schemas
        declared_identifiers = set()

        # E101: duplicate schema identifiers
        for s in ast.schemas:
            if s.name in declared_identifiers:
                diagnostics.append({
                    "severity": 1,  # Error
                    "message": f"Semantic Error: Duplicate identifier 'schema {s.name}' declared in module.",
                    "code": "E101"
                })
            else:
                declared_identifiers.add(s.name)

            # E201: schema field types must resolve
            for field in s.fields:
                cls._check_type(field.type_expr, f"schema '{s.name}' field '{field.name}'", diagnostics)

        # E101: duplicate fn identifiers
        for fn in ast.fns:
            if fn.name in declared_identifiers:
                diagnostics.append({
                    "severity": 1,
                    "message": f"Semantic Error: Duplicate identifier 'fn {fn.name}' declared in module.",
                    "code": "E101"
                })
            else:
                declared_identifiers.add(fn.name)
            cls._check_type(fn.return_type, f"fn '{fn.name}' return type", diagnostics)
            for param in fn.params:
                cls._check_type(param.type_expr, f"fn '{fn.name}' parameter '{param.name}'", diagnostics)

        # Check ai_func declarations
        for ai_func in ast.ai_funcs:
            if ai_func.name in declared_identifiers:
                diagnostics.append({
                    "severity": 1,
                    "message": f"Semantic Error: Duplicate identifier 'ai_func {ai_func.name}' declared in module.",
                    "code": "E101"
                })
            else:
                declared_identifiers.add(ai_func.name)

            # E201: return type schema resolution
            cls._check_type(ai_func.return_type, f"ai_func '{ai_func.name}' return type", diagnostics)
            for param in ai_func.params:
                cls._check_type(param.type_expr, f"ai_func '{ai_func.name}' parameter '{param.name}'", diagnostics)

            # E301: prompt template mustache variables
            prompt_vars = re.findall(r"\{\{\s*(\w+)\s*\}\}", ai_func.prompt_template)
            param_names = {p.name for p in ai_func.params}
            for pvar in prompt_vars:
                if pvar not in param_names:
                    diagnostics.append({
                        "severity": 1,
                        "message": f"Semantic Error: Prompt variable '{{{{ {pvar} }}}}' is not defined in parameter list of ai_func '{ai_func.name}'.",
                        "code": "E301"
                    })

            # W401: GPU Memory ceiling annotations
            for attr in ai_func.attributes:
                if attr.name == "gpu_memory":
                    memory_value = attr.kwargs.get("max", attr.args[0] if attr.args else None)
                    if memory_value is not None:
                        val_str = str(memory_value)
                        if not re.match(r"^\d+(MB|GB|TB)$", val_str, re.IGNORECASE):
                            diagnostics.append({
                                "severity": 2,  # Warning
                                "message": f"Semantic Warning: Invalid memory ceiling string format '{val_str}' in @gpu_memory. Expected format like '8GB'.",
                                "code": "W401"
                            })

        return diagnostics

# ==============================================================================
# 4. CODE GENERATOR (Python, TypeScript, Go Targets + Streaming Handlers)
# ==============================================================================

class TargetCodeGenerator:
    def __init__(self, ast: ProgramAST):
        self.ast = ast

    def generate_python(self) -> str:
        lines = [
            '"""',
            'Executable Python Target Code & Client Bindings with Streaming Handlers',
            'Transpiled by AILang Compiler Pipeline (v0.3.5)',
            '"""',
            'import json',
            'import time',
            'from typing import List, Optional, Union, Any, Dict, Literal, Generator',
            'from pydantic import BaseModel, Field',
            '',
            '# ==============================================================================',
            '# 0. STREAMING PARSER RUNTIME HELPER',
            '# ==============================================================================',
            'class PartialJSONParser:',
            '    """Token-by-token stream parser for partial JSON reconciliation."""',
            '    @staticmethod',
            '    def parse_partial(raw_buffer: str) -> Dict[str, Any]:',
            '        cleaned = raw_buffer.strip()',
            '        if not cleaned:',
            '            return {}',
            '        open_braces = cleaned.count("{") - cleaned.count("}")',
            '        open_brackets = cleaned.count("[") - cleaned.count("]")',
            '        in_quote = cleaned.count(\'"\') % 2 != 0',
            '        ',
            '        repaired = cleaned',
            '        if in_quote:',
            '            repaired += \'"\'',
            '        repaired += "]" * max(0, open_brackets)',
            '        repaired += "}" * max(0, open_braces)',
            '        ',
            '        try:',
            '            return json.loads(repaired)',
            '        except Exception:',
            '            return {"raw_stream_buffer": cleaned}',
            '',
            '# ==============================================================================',
            '# 1. GENERATED SCHEMAS (Pydantic)',
            '# =============================================================================='
        ]

        for schema in self.ast.schemas:
            lines.append(f"class {schema.name}(BaseModel):")
            doc_str = self._get_doc_string(schema.attributes)
            if doc_str:
                lines.append(f'    """{doc_str}"""')

            if not schema.fields:
                lines.append("    pass")
            else:
                for f in schema.fields:
                    py_type = self._to_py_type(f.type_expr)
                    desc = self._get_attr_arg(f.attributes, "description")
                    field_extra = f', description="{desc}"' if desc else ""
                    lines.append(f"    {f.name}: {py_type} = Field(...{field_extra})")
            lines.append("")

        lines.extend([
            '# ==============================================================================',
            '# 2. GENERATED AI PROMPT FUNCTIONS & STREAMING HANDLERS',
            '# =============================================================================='
        ])

        for ai_func in self.ast.ai_funcs:
            param_str = ", ".join([f"{p.name}: {self._to_py_type(p.type_expr)}" for p in ai_func.params])
            ret_type_str = self._to_py_type(ai_func.return_type) if ai_func.return_type else "str"

            lines.append(f"def {ai_func.name}({param_str}) -> {ret_type_str}:")
            lines.append(f'    """AI Prompt Function powered by model \'{ai_func.model_name}\'"""')
            lines.append(f"    config = {json.dumps(ai_func.model_config)}")
            prompt_raw = ai_func.prompt_template
            lines.append('    prompt_text = f"""')
            for p_line in prompt_raw.splitlines():
                formatted_line = re.sub(r"\{\{\s*(\w+)\s*\}\}", r"{\1}", p_line)
                lines.append(f"    {formatted_line}")
            lines.append('    """')

            lines.append(f"    print(f\"\\n[AILang Sync Call] Executing '{ai_func.name}' [Model: {ai_func.model_name}]...\")")

            if ai_func.return_type and ai_func.return_type.base_type in [s.name for s in self.ast.schemas]:
                target_schema = ai_func.return_type.base_type
                lines.append(f"    mock_payload = {{")
                lines.append(f"        'title': 'AI-Native Language Engineering Blueprint',")
                lines.append(f"        'key_points': [")
                lines.append(f"            'Homoiconic syntax & flat AST representation',")
                lines.append(f"            'Strongly typed prompt contracts with Pydantic',")
                lines.append(f"            'Compiler feedback loops for autonomous AI debugging'")
                lines.append(f"        ],")
                lines.append(f"        'sentiment': 'Positive',")
                lines.append(f"        'confidence': 0.99")
                lines.append(f"    }}")
                lines.append(f"    validated_obj = {target_schema}(**mock_payload)")
                lines.append(f"    return validated_obj")
            else:
                lines.append("    return 'Simulated AI execution response'")
            lines.append("")

            lines.append(f"def Stream{ai_func.name}({param_str}) -> Generator[Dict[str, Any], None, None]:")
            lines.append(f'    """Token-by-token streaming handler for \'{ai_func.name}\' with live partial JSON parsing."""')
            lines.append(f"    print(f\"\\n[AILang Stream Start] Subscribing to token stream for '{ai_func.name}'...\")")

            simulated_chunks = [
                '{"title": "AI-Native',
                ' Language Blueprint",',
                ' "key_points": ["Flat AST",',
                ' "Type-safe schemas"],',
                ' "sentiment": "Positive",',
                ' "confidence": 0.98}'
            ]
            lines.append(f"    simulated_tokens = {json.dumps(simulated_chunks)}")
            lines.append("    accumulated_buffer = ''")
            lines.append("    for chunk in simulated_tokens:")
            lines.append("        accumulated_buffer += chunk")
            lines.append("        partial_state = PartialJSONParser.parse_partial(accumulated_buffer)")
            lines.append("        yield {")
            lines.append("            'token': chunk,")
            lines.append("            'buffer_len': len(accumulated_buffer),")
            lines.append("            'partial_state': partial_state")
            lines.append("        }")
            lines.append("")

        lines.extend([
            '# ==============================================================================',
            '# 3. GENERATED NATIVE FUNCTIONS',
            '# =============================================================================='
        ])

        for fn in self.ast.fns:
            param_str = ", ".join([f"{p.name}: {self._to_py_type(p.type_expr)}" for p in fn.params])
            ret_type_str = self._to_py_type(fn.return_type) if fn.return_type else "None"
            lines.append(f"def {fn.name}({param_str}) -> {ret_type_str}:")
            if not fn.body:
                lines.append("    pass")
            else:
                for stmt in fn.body:
                    lines.append(f"    {stmt.raw_code}")
            lines.append("")

        lines.extend([
            '# ==============================================================================',
            '# 4. ENTRY POINT / STREAMING DEMO',
            '# ==============================================================================',
            "if __name__ == '__main__':",
            "    print('================================================================')",
            "    print('      AILANG STREAMING & RUNTIME HANDLERS DEMO (v0.3.5)         ')",
            "    print('================================================================')",
            "    print('\\n--- Simulated Token-by-Token Stream Reconciliation ---')",
            "    accumulated_buffer = ''",
            "    for step_num, token in enumerate(['{\"message\": \"Hello', ' from AILang\"}'], 1):",
            "        accumulated_buffer += token",
            "        partial_state = PartialJSONParser.parse_partial(accumulated_buffer)",
            "        print(f\"Token #{step_num}: '{token}' -> Partial Object State: {partial_state}\")"
        ])

        return "\n".join(lines)

    def generate_typescript(self) -> str:
        lines = [
            "/**",
            " * Auto-generated TypeScript Client Bindings & Streaming Handlers",
            " * Transpiled by AILang Compiler Pipeline (v0.3.5)",
            " */",
            "",
            "// ==============================================================================",
            "// 1. GENERATED SCHEMAS & INTERFACES",
            "// =============================================================================="
        ]

        for schema in self.ast.schemas:
            doc_str = self._get_doc_string(schema.attributes)
            if doc_str:
                lines.append(f"/** {doc_str} */")
            lines.append(f"export interface {schema.name} {{")
            for f in schema.fields:
                ts_type = self._to_ts_type(f.type_expr)
                opt_mark = "?" if f.type_expr.is_optional else ""
                desc = self._get_attr_arg(f.attributes, "description")
                if desc:
                    lines.append(f"  /** {desc} */")
                lines.append(f"  {f.name}{opt_mark}: {ts_type};")
            lines.append("}")
            lines.append("")

            lines.append(f"export type Partial{schema.name} = Partial<{schema.name}>;")
            lines.append("")

        lines.extend([
            "// ==============================================================================",
            "// 2. GENERATED AI PROMPT FUNCTIONS & STREAMING SDK METHODS",
            "// =============================================================================="
        ])

        for ai_func in self.ast.ai_funcs:
            param_list = [f"{p.name}: {self._to_ts_type(p.type_expr)}" for p in ai_func.params]
            param_str = ", ".join(param_list)
            ret_type = self._to_ts_type(ai_func.return_type) if ai_func.return_type else "string"

            lines.append(f"export async function {ai_func.name}({param_str}): Promise<{ret_type}> {{")
            lines.append(f"  console.log(`[AILang SDK Sync] Executing '{ai_func.name}' via {ai_func.model_name}...`);")
            if ai_func.return_type and ai_func.return_type.base_type in [s.name for s in self.ast.schemas]:
                target_schema = ai_func.return_type.base_type
                lines.append(f"  return {{ title: 'AI-Native Blueprint', key_points: ['Flat AST'], sentiment: 'Positive', confidence: 0.99 }} as {target_schema};")
            else:
                lines.append("  return 'Simulated AI execution response';")
            lines.append("}")
            lines.append("")

            partial_ret = f"Partial<{ret_type}>" if (ai_func.return_type and ai_func.return_type.base_type in [s.name for s in self.ast.schemas]) else "string"
            lines.append(f"/** Token-by-token streaming response generator for {ai_func.name} */")
            lines.append(f"export async function* Stream{ai_func.name}({param_str}): AsyncGenerator<{{ token: string; partial: {partial_ret} }}> {{")
            lines.append(f"  console.log(`[AILang Stream] Subscribing to token stream for '{ai_func.name}'...`);")
            lines.append("  const chunks = ['{\"title\": \"AI-Native', ' Blueprint\",', ' \"sentiment\": \"Positive\"}'];")
            lines.append("  let buffer = '';")
            lines.append("  for (const token of chunks) {")
            lines.append("    buffer += token;")
            lines.append(f"    yield {{ token, partial: {{ title: 'AI-Native Blueprint', sentiment: 'Positive' }} as {partial_ret} }};")
            lines.append("  }")
            lines.append("}")
            lines.append("")

        return "\n".join(lines)

    def generate_go(self) -> str:
        lines = [
            "// Code generated by AILang Compiler Pipeline (v0.3.5). DO NOT EDIT.",
            "package ailangclient",
            "",
            "import (",
            '\t"context"',
            '\t"fmt"',
            '\t"encoding/json"',
            ")",
            "",
            "// ==============================================================================",
            "// 1. GENERATED SCHEMAS & STRUCTS",
            "// =============================================================================="
        ]

        for schema in self.ast.schemas:
            doc_str = self._get_doc_string(schema.attributes)
            if doc_str:
                lines.append(f"// {schema.name}: {doc_str}")
            lines.append(f"type {schema.name} struct {{")
            for f in schema.fields:
                go_field_name = self._to_camel_case(f.name)
                go_type = self._to_go_type(f.type_expr)
                opt_tag = ",omitempty" if f.type_expr.is_optional else ""
                lines.append(f'\t{go_field_name} {go_type} `json:"{f.name}{opt_tag}"`')
            lines.append("}")
            lines.append("")

            lines.append(f"type StreamEvent{schema.name} struct {{")
            lines.append(f"\tToken string `json:\"token\"`")
            lines.append(f"\tPartial *{schema.name} `json:\"partial\"`")
            lines.append(f"\tError error `json:\"error,omitempty\"`")
            lines.append("}")
            lines.append("")

        lines.extend([
            "// ==============================================================================",
            "// 2. GENERATED AI PROMPT FUNCTIONS & STREAMING SDK HANDLERS",
            "// =============================================================================="
        ])

        for ai_func in self.ast.ai_funcs:
            param_list = ["ctx context.Context"]
            for p in ai_func.params:
                param_list.append(f"{p.name} {self._to_go_type(p.type_expr)}")
            param_str = ", ".join(param_list)

            ret_type = f"*{ai_func.return_type.base_type}" if (ai_func.return_type and ai_func.return_type.base_type in [s.name for s in self.ast.schemas]) else "string"

            lines.append(f"func {ai_func.name}({param_str}) ({ret_type}, error) {{")
            lines.append(f'\tfmt.Printf("[AILang Go SDK] Executing \'{ai_func.name}\' using {ai_func.model_name}...\\n")')
            if ai_func.return_type and ai_func.return_type.base_type in [s.name for s in self.ast.schemas]:
                target_schema = ai_func.return_type.base_type
                lines.append(f"\tconfidenceVal := 0.99")
                lines.append(f"\tresult := &{target_schema}{{\n\t\tTitle: \"AI-Native Blueprint\",\n\t\tSentiment: \"Positive\",\n\t\tConfidence: &confidenceVal,\n\t}}")
                lines.append(f"\treturn result, nil")
            else:
                lines.append('\treturn "Simulated AI execution response", nil')
            lines.append("}")
            lines.append("")

            if ai_func.return_type and ai_func.return_type.base_type in [s.name for s in self.ast.schemas]:
                target_schema = ai_func.return_type.base_type
                lines.append(f"// Stream{ai_func.name} opens a token-by-token streaming channel for {ai_func.name}.")
                lines.append(f"func Stream{ai_func.name}({param_str}, streamChan chan<- StreamEvent{target_schema}) {{")
                lines.append(f'\tfmt.Printf("[AILang Go Stream] Opening stream channel for \'{ai_func.name}\'...\\n")')
                lines.append(f"\tgo func() {{")
                lines.append(f"\t\tdefer close(streamChan)")
                lines.append(f"\t\ttokens := []string{{\"{{\\\"title\\\": \\\"AI-Native\", \" Blueprint\\\",\", \" \\\"sentiment\\\": \\\"Positive\\\"}}\"}}")
                lines.append(f"\t\tfor _, t := range tokens {{")
                lines.append(f"\t\t\tstreamChan <- StreamEvent{target_schema}{{ Token: t, Partial: &{target_schema}{{ Title: \"AI-Native Blueprint\" }} }}")
                lines.append(f"\t\t}}")
                lines.append(f"\t}}()")
                lines.append("}")
                lines.append("")

        return "\n".join(lines)

    def _to_py_type(self, type_expr: Optional[TypeExpr]) -> str:
        if not type_expr:
            return "Any"
        base_map = {"string": "str", "int": "int", "float": "float", "bool": "bool", "json": "Dict[str, Any]", "image": "bytes"}
        if type_expr.union_options:
            literal_vals = [f'"{opt.strip(chr(34))}"' for opt in type_expr.union_options]
            t = f"Literal[{', '.join(literal_vals)}]"
        else:
            t = base_map.get(type_expr.base_type, type_expr.base_type)
        if type_expr.is_array:
            t = f"List[{t}]"
        if type_expr.is_optional:
            t = f"Optional[{t}]"
        return t

    def _to_ts_type(self, type_expr: Optional[TypeExpr]) -> str:
        if not type_expr:
            return "any"
        base_map = {"string": "string", "int": "number", "float": "number", "bool": "boolean", "json": "Record<string, any>", "image": "Uint8Array"}
        if type_expr.union_options:
            literal_vals = [f'"{opt.strip(chr(34))}"' if not opt.startswith('"') else opt for opt in type_expr.union_options]
            t = " | ".join(literal_vals)
        else:
            t = base_map.get(type_expr.base_type, type_expr.base_type)
        if type_expr.is_array:
            t = f"{t}[]"
        if type_expr.is_optional:
            t = f"{t} | null"
        return t

    def _to_go_type(self, type_expr: Optional[TypeExpr]) -> str:
        if not type_expr:
            return "interface{}"
        base_map = {"string": "string", "int": "int64", "float": "float64", "bool": "bool", "json": "map[string]interface{}", "image": "[]byte"}
        if type_expr.union_options:
            t = "string"
        else:
            t = base_map.get(type_expr.base_type, type_expr.base_type)
        if type_expr.is_array:
            t = f"[]{t}"
        if type_expr.is_optional:
            t = f"*{t}"
        return t

    def _to_camel_case(self, snake_str: str) -> str:
        components = snake_str.split('_')
        return ''.join(x.title() for x in components)

    def _get_doc_string(self, attrs: List[Attribute]) -> str:
        for a in attrs:
            if a.name == "description" and a.args:
                return str(a.args[0])
        return ""

    def _get_attr_arg(
        self, attrs: List[Attribute], name: str, key: Optional[str] = None
    ) -> Optional[str]:
        for a in attrs:
            if a.name == name:
                if key is not None and key in a.kwargs:
                    return str(a.kwargs[key])
                if a.args:
                    return str(a.args[0])
        return None

# ==============================================================================
# 5. COMPILER DRIVER & VALIDATION
# ==============================================================================

def parse_and_build_ast(source_code: str) -> ProgramAST:
    parser = build_parser()
    res = parser.parse_string(source_code, parse_all=True)
    ast = ProgramAST()
    for item in res:
        if isinstance(item, SchemaDef):
            ast.schemas.append(item)
        elif isinstance(item, AIFuncDef):
            ast.ai_funcs.append(item)
        elif isinstance(item, FnDef):
            ast.fns.append(item)
    return ast

def compile_source(source_code: str, target_lang: str = "python") -> str:
    ast = parse_and_build_ast(source_code)
    codegen = TargetCodeGenerator(ast)
    if target_lang in ["ts", "typescript"]:
        return codegen.generate_typescript()
    elif target_lang in ["go", "golang"]:
        return codegen.generate_go()
    else:
        return codegen.generate_python()

def main():
    parser = argparse.ArgumentParser(description="AILang Prototype Compiler & Streaming Generator")
    parser.add_argument("source", nargs="?", help="Path to .ailang source file")
    parser.add_argument("-t", "--target", choices=["py", "python", "ts", "typescript", "go", "golang"], default="python", help="Target output language")
    parser.add_argument("-o", "--output", help="Output file path")
    parser.add_argument("-r", "--run", action="store_true", help="Compile and execute immediately (Python target only)")

    args = parser.parse_args()

    if not args.source:
        print("AILang Compiler & Streaming Runtime Generator Prototype v0.3.5")
        print("Usage: python ailang_compiler_v3.py <file.ailang> [-t py|ts|go] [-o output_file] [-r]")
        sys.exit(0)

    with open(args.source, "r", encoding="utf-8") as f:
        code = f.read()

    print(f"[Compiler] Parsing '{args.source}' for target language '{args.target}'...")
    ast = parse_and_build_ast(code)

    # Run Semantic Analysis
    diagnostics = AILangASTValidator.validate_ast(ast)
    if diagnostics:
        print(f"\n[Compiler Diagnostics] Found {len(diagnostics)} diagnostic messages:")
        for diag in diagnostics:
            prefix = "[ERROR]" if diag["severity"] == 1 else "[WARN]"
            print(f"  {prefix} {diag['code']}: {diag['message']}")

    errors = [d for d in diagnostics if d["severity"] == 1]
    if errors:
        # Diagnostics batch 2 (ported from the Captain's build):
        # error-level diagnostics halt compilation and suppress output.
        print("\n❌ Compilation HALTED due to " + str(len(errors)) + " diagnostic error(s). Output file generation suppressed.")
        sys.exit(1)

    compiled_code = TargetCodeGenerator(ast).generate_python() if args.target in ["py", "python"] else compile_source(code, target_lang=args.target)

    ext_map = {"python": ".py", "py": ".py", "typescript": ".ts", "ts": ".ts", "golang": ".go", "go": ".go"}
    default_out = f"client_bindings{ext_map.get(args.target, '.py')}"
    out_path = args.output or default_out

    with open(out_path, "w", encoding="utf-8") as f:
        f.write(compiled_code)

    print(f"[Compiler] Streaming-enabled compilation complete -> Written to '{out_path}'.")

    if args.run and args.target in ["py", "python"]:
        print("\n[Compiler Runtime] Executing compiled Python streaming target code...", flush=True)
        subprocess.run([sys.executable, out_path], check=True)

if __name__ == "__main__":
    main()
