#!/usr/bin/env python3
"""
AILang Ollama Local Inference Bridge
Connects RTX 3070 Ti running Ollama (Qwen2.5 / Llama3.1) to AILang PartialJSONParser
for real-time streaming JSON repair and Pydantic validation.
"""

import os
import sys
import json
import time
import urllib.request
import urllib.error
from typing import Dict, Any, Generator, Optional

# Load AILang Compiler & PartialJSONParser
try:
    from importlib.machinery import SourceFileLoader
    compiler_module = SourceFileLoader("ailang_compiler_v3", os.path.join(os.path.dirname(__file__), 'ailang-compiler-v3.py')).load_module()
    PartialJSONParser = compiler_module.PartialJSONParser
    compile_source = compiler_module.compile_source
except Exception as e:
    print(f"[Warning] Could not load compiler module directly: {e}")
    PartialJSONParser = None

# Sample AILang Spec
AILANG_SCHEMA_SPEC = """
@description("Live Agent Action Payload")
schema AgentCommand {
    action: "Search" | "ExecuteCode" | "Synthesize" | "Terminate",
    target: string,
    priority: int @assert("priority >= 1 && priority <= 10"),
    parameters: string?
}

ai_func PlanNextStep(user_intent: string) -> AgentCommand {
    using qwen2_5_7b_int4 {
        temperature: 0.2,
        max_tokens: 256,
        max_context: 4096
    }
    prompt {#
        System: You are an autonomous AI agent. Formulate the next action step in valid JSON matching schema.
        User Intent: {{ user_intent }}
    #}
}
"""

SYSTEM_PROMPT = """You are a strict JSON generator. Output ONLY a valid JSON object matching this schema:
{
  "action": "Search" | "ExecuteCode" | "Synthesize" | "Terminate",
  "target": "string target description",
  "priority": 1-10,
  "parameters": "optional details"
}
Do NOT include markdown block tags (like ```json), commentary, or extra text."""

def stream_ollama_tokens(model_name: str, prompt: str, ollama_url: str = "http://localhost:11434") -> Generator[str, None, None]:
    """Streams raw text tokens from a local Ollama instance via HTTP POST."""
    endpoint = f"{ollama_url}/api/generate"
    payload = {
        "model": model_name,
        "prompt": prompt,
        "system": SYSTEM_PROMPT,
        "stream": True,
        "options": {
            "temperature": 0.2,
            "num_ctx": 4096
        }
    }
    
    req = urllib.request.Request(
        endpoint,
        data=json.dumps(payload).encode('utf-8'),
        headers={'Content-Type': 'application/json'}
    )
    
    try:
        with urllib.request.urlopen(req) as response:
            for line in response:
                if line:
                    chunk = json.loads(line.decode('utf-8'))
                    token = chunk.get("response", "")
                    yield token
                    if chunk.get("done", False):
                        break
    except urllib.error.URLError as e:
        raise ConnectionError(f"Could not connect to Ollama at {ollama_url}. Is Ollama running? Error: {e}")

def run_live_ailang_stream(user_intent: str, model_name: str = "qwen2.5:7b-instruct-q4_K_M"):
    """Demonstrates live token-by-token streaming JSON repair using PartialJSONParser."""
    print("=================================================================")
    print(f"   AILANG OLLAMA INFERENCE BRIDGE — TARGET: {model_name}")
    print("=================================================================")
    print(f"\n[User Intent]: \"{user_intent}\"")
    print("\n[Streaming & Reconciling Live Tokens via PartialJSONParser]:\n")
    
    parser = PartialJSONParser() if PartialJSONParser else None
    accumulated_buffer = ""
    start_time = time.perf_counter()
    token_count = 0
    
    try:
        prompt_text = f"User Intent: {user_intent}"
        for token in stream_ollama_tokens(model_name, prompt_text):
            accumulated_buffer += token
            token_count += 1
            
            # Reconcile partial JSON state
            if parser:
                parsed_state = parser.parse(accumulated_buffer)
                print(f"  ⚡ [Token #{token_count:02d}] Real-Time Parsed State: {json.dumps(parsed_state)}", end='\r')
            else:
                print(f"  ⚡ [Token #{token_count:02d}] Raw Buffer: {accumulated_buffer}", end='\r')
                
        elapsed = time.perf_counter() - start_time
        tokens_per_sec = token_count / elapsed if elapsed > 0 else 0
        
        print(f"\n\n✓ Stream Finished! Processed {token_count} tokens in {elapsed:.2f}s ({tokens_per_sec:.1f} tokens/sec)")
        print(f"✓ Final Raw Output Buffer: {accumulated_buffer.strip()}")
        
        if parser:
            final_obj = parser.parse(accumulated_buffer)
            print(f"✓ Reconciled Final JSON Object:\n{json.dumps(final_obj, indent=2)}")
            
    except ConnectionError as ce:
        print(f"\n⚠️  {ce}")
        print("\n💡 Quick Setup Instructions for Ollama:")
        print("  1. Download and install Ollama from https://ollama.com")
        print(f"  2. Pull model: ollama pull {model_name}")
        print("  3. Run backend: ollama serve")
        print("  4. Re-run this script: python ollama_ailang_bridge.py")

def main():
    user_query = sys.argv[1] if len(sys.argv) > 1 else "Analyze hardware performance logs and execute system optimization"
    model_arg = sys.argv[2] if len(sys.argv) > 2 else "qwen2.5:7b"
    run_live_ailang_stream(user_query, model_arg)

if __name__ == "__main__":
    main()
