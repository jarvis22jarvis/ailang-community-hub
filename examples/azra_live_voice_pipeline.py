#!/usr/bin/env python3
"""
Azra Live Voice Command Pipeline Integration Script
Demonstrates connecting raw Speech-To-Text (STT) audio streams to .ailang compiled runtime handlers.
"""

import sys
import os
import time
import json

# Ensure compiler module is accessible
from importlib.machinery import SourceFileLoader

compiler_v3 = SourceFileLoader("ailang_compiler_v3", os.path.join(os.path.dirname(__file__), '..', 'compiler', 'ailang-compiler-v3.py')).load_module()

def simulate_mic_stt_stream():
    """Simulates real-time Speech-To-Text (STT) audio chunk streaming from a microphone."""
    speech_chunks = [
        "Azra, ",
        "turn on ",
        "the living room lights ",
        "and set brightness ",
        "to 70 percent ",
        "with warm color temperature."
    ]
    return speech_chunks

def run_azra_live_pipeline():
    print("=================================================================")
    print("      AZRA LIVE VOICE COMMAND PIPELINE (.AILANG RUNTIME)        ")
    print("=================================================================\n")
    
    # 1. Load .ailang specification for Azra
    spec_path = "/workspace/scratch/04_azra_voice_command.ailang"
    if not os.path.exists(spec_path):
        spec_path = os.path.join(os.path.dirname(__file__), "04_azra_voice_command.ailang")
        
    print(f"[1. Pipeline Init] Loading Azra voice syntax from '{spec_path}'...")
    with open(spec_path, "r", encoding="utf-8") as f:
        ailang_code = f.read()

    # 2. Compile to Python Target Runtime
    print("[2. Compiler Pipeline] Transpiling .ailang -> Target Python Pydantic Runtime...")
    target_py_code = compiler_v3.compile_source(ailang_code, target_lang="py")
    
    runtime_path = "/workspace/scratch/azra_compiled_runtime.py"
    with open(runtime_path, "w", encoding="utf-8") as f:
        f.write(target_py_code)
        
    print(f"    -> Compiled runtime saved to '{runtime_path}'.\n")

    # 3. Simulate Mic Stream & Token-by-Token Partial Schema Parsing
    print("[3. Live Microphone Stream Input]")
    mic_chunks = simulate_mic_stt_stream()
    accumulated_transcript = ""
    
    print("    [Mic -> STT Stream]: ", end="", flush=True)
    for chunk in mic_chunks:
        accumulated_transcript += chunk
        print(f"'{chunk.strip()}' ", end="", flush=True)
        time.sleep(0.05)
    print(f"\n    [STT Final Transcript]: \"{accumulated_transcript.strip()}\"\n")

    # 4. Stream Parsing via PartialJSONParser
    print("[4. Real-Time Partial Schema Stream Reconciliation]")
    partial_parser = compiler_v3.PartialJSONParser()
    
    simulated_tokens = [
        '{"command_type": "DeviceControl',
        '", "target_device": "living_room_lights',
        '", "action": "set_brightness_and_color',
        '", "parameters": {"brightness": 70, "color_temp": "warm"}',
        ', "confidence": 0.98}'
    ]
    
    raw_buffer = ""
    for idx, token in enumerate(simulated_tokens, 1):
        raw_buffer += token
        partial_state = partial_parser.parse_partial(raw_buffer)
        print(f"    Token Step #{idx}: {json.dumps(partial_state)}")

    # 5. Executing Compiled Synchronous Handler
    print("\n[5. Final Command Intent Dispatch]")
    print(f"    Executing compiled 'ParseAzraVoiceCommand' handler...")
    
    # Import compiled module dynamically
    azra_runtime = SourceFileLoader("azra_compiled_runtime", runtime_path).load_module()
    
    result_obj = azra_runtime.ParseAzraVoiceCommand(
        audio_transcript=accumulated_transcript.strip(),
        active_room="Living Room"
    )
    
    print("\n--> Final Validated AzraVoiceIntent Pydantic Payload:")
    print(json.dumps(result_obj.model_dump(), indent=2))
    print("\n=================================================================")
    print("           AZRA VOICE PIPELINE EXECUTED SUCCESSFULLY             ")
    print("=================================================================")

if __name__ == "__main__":
    run_azra_live_pipeline()
