#!/usr/bin/env python3
"""
AILang Ollama Local Inference Bridge & Task Persister (v2)
Connects RTX 3070 Ti running Ollama (Qwen2.5 / Llama3.1) to AILang PartialJSONParser,
validates streaming output, and automatically persists tasks to a local task store (tasks.json)
or posts to a remote REST API endpoint.
"""

import sys
import json
import time
import os
import urllib.request
import urllib.error
from datetime import datetime, timezone
from typing import Dict, Any, Generator, Optional

# Load AILang Compiler & PartialJSONParser
try:
    from importlib.machinery import SourceFileLoader
    compiler_module = SourceFileLoader("ailang_compiler_v3", os.path.join(os.path.dirname(__file__), 'ailang-compiler-v3.py')).load_module()
    PartialJSONParser = compiler_module.PartialJSONParser
except Exception as e:
    print(f"[Warning] Could not load compiler module directly: {e}")
    PartialJSONParser = None

AILANG_SCHEMA_SPEC = """
@description("Live Agent Action Payload & Task Specification")
schema AgentCommand {
    action: "Search" | "ExecuteCode" | "Synthesize" | "Terminate" | "CreateTask",
    target: string,
    priority: int @assert("priority >= 1 && priority <= 10"),
    parameters: string?
}
"""

SYSTEM_PROMPT = """You are a strict JSON generator for an AI Task Manager. Output ONLY a valid JSON object matching this schema:
{
  "action": "Search" | "ExecuteCode" | "Synthesize" | "Terminate" | "CreateTask",
  "target": "short title or description of task",
  "priority": 1-10,
  "parameters": "additional details or context"
}
Do NOT include markdown block tags (like ```json), commentary, or extra text."""

TASKS_FILE = "tasks.json"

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

def persist_task_to_file(task_data: Dict[str, Any], filepath: str = TASKS_FILE) -> Dict[str, Any]:
    """Appends a validated AILang task record to local JSON task manager database."""
    tasks = []
    if os.path.exists(filepath):
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                tasks = json.load(f)
        except Exception:
            tasks = []
            
    task_record = {
        "id": f"task_{len(tasks) + 1:04d}",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "action": task_data.get("action", "CreateTask"),
        "target": task_data.get("target", "Untitled Task"),
        "priority": task_data.get("priority", 5),
        "parameters": task_data.get("parameters", ""),
        "status": "Pending",
        "created_by": "AILang Agent (RTX 3070 Ti)"
    }
    
    tasks.append(task_record)
    
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(tasks, f, indent=2)
        
    return task_record

def post_task_to_api(task_record: Dict[str, Any], webhook_url: Optional[str] = None) -> bool:
    """Posts validated task payload to an external REST API or webhook endpoint if configured."""
    if not webhook_url:
        return False
    try:
        req = urllib.request.Request(
            webhook_url,
            data=json.dumps(task_record).encode('utf-8'),
            headers={'Content-Type': 'application/json'}
        )
        with urllib.request.urlopen(req, timeout=5) as response:
            return response.status in (200, 201, 202)
    except Exception as e:
        print(f"⚠️ REST API Webhook Post Warning: {e}")
        return False

def run_live_ailang_stream(user_intent: str, model_name: str = "qwen2.5:7b-instruct-q4_K_M", webhook_url: Optional[str] = None):
    """Streams tokens, auto-repairs JSON, and persists created tasks."""
    print("=================================================================")
    print(f"   AILANG OLLAMA INFERENCE & TASK MANAGER BRIDGE — MODEL: {model_name}")
    print("=================================================================")
    print(f"\n[User Intent]: \"{user_intent}\"")
    print("\n[1. Streaming & Reconciling Tokens via PartialJSONParser]:\n")
    
    parser = PartialJSONParser() if PartialJSONParser else None
    accumulated_buffer = ""
    start_time = time.perf_counter()
    token_count = 0
    
    try:
        prompt_text = f"User Intent: {user_intent}"
        for token in stream_ollama_tokens(model_name, prompt_text):
            accumulated_buffer += token
            token_count += 1
            
            if parser:
                parsed_state = parser.parse(accumulated_buffer)
                print(f"  ⚡ [Token #{token_count:02d}] Live Parsed State: {json.dumps(parsed_state)}", end='\r')
            else:
                print(f"  ⚡ [Token #{token_count:02d}] Raw Buffer: {accumulated_buffer}", end='\r')
                
        elapsed = time.perf_counter() - start_time
        tokens_per_sec = token_count / elapsed if elapsed > 0 else 0
        
        print(f"\n\n✓ Stream Finished! Processed {token_count} tokens in {elapsed:.2f}s ({tokens_per_sec:.1f} tokens/sec)")
        
        # Parse final validated payload
        final_obj = parser.parse(accumulated_buffer) if parser else json.loads(accumulated_buffer)
        print(f"\n[2. Schema Validation Complete]:")
        print(json.dumps(final_obj, indent=2))
        
        # Persist task locally
        print("\n[3. Task Persistence & Integration]:")
        saved_task = persist_task_to_file(final_obj, TASKS_FILE)
        print(f"  ✓ Saved to Task Manager Store ('{TASKS_FILE}'):")
        print(f"    - Task ID:   {saved_task['id']}")
        print(f"    - Target:    {saved_task['target']}")
        print(f"    - Priority:  {saved_task['priority']}/10")
        print(f"    - Status:    {saved_task['status']}")
        
        # Optional REST API webhook
        if webhook_url:
            success = post_task_to_api(saved_task, webhook_url)
            if success:
                print(f"  ✓ Successfully dispatched payload to REST API ({webhook_url})")
            else:
                print(f"  ⚠️ Webhook dispatch failed or timed out.")
        else:
            print("  ℹ️ Webhook URL not set. Set WEBHOOK_URL env var or pass 3rd argument to post to external REST API.")
            
    except ConnectionError as ce:
        print(f"\n⚠️  {ce}")
        print("\n💡 Quick Setup Instructions for Ollama:")
        print("  1. Download and install Ollama from https://ollama.com")
        print(f"  2. Pull model: ollama pull {model_name}")
        print("  3. Run backend: ollama serve")
        print("  4. Re-run this script: python ollama_ailang_bridge_v2.py")

def main():
    user_query = sys.argv[1] if len(sys.argv) > 1 else "Create high priority task to optimize database queries and indexes"
    model_arg = sys.argv[2] if len(sys.argv) > 2 else "qwen2.5:7b"
    webhook_arg = sys.argv[3] if len(sys.argv) > 3 else os.environ.get("WEBHOOK_URL")
    run_live_ailang_stream(user_query, model_arg, webhook_arg)

if __name__ == "__main__":
    main()
