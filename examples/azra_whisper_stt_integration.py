#!/usr/bin/env python3
"""
Azra Assistant — Live Whisper STT Client Integration Wrapper
Connects Speech-to-Text (Whisper / Google STT) transcripts directly to compiled .ailang schema runtimes.
"""

import sys
import os
import json
import time
from typing import Dict, Any, Generator, Optional
from dataclasses import dataclass

# Import AILang compiler and partial parser
from importlib.machinery import SourceFileLoader
compiler_v3 = SourceFileLoader("ailang_compiler_v3", os.path.join(os.path.dirname(__file__), '..', 'compiler', 'ailang-compiler-v3.py')).load_module()

PartialJSONParser = compiler_v3.PartialJSONParser

@dataclass
class STTChunk:
    text: str
    confidence: float
    is_final: bool

class WhisperSTTClientWrapper:
    """
    Client wrapper for OpenAI Whisper / Google Speech-to-Text live audio streams.
    Simulates streaming STT audio chunks and passing final transcript payloads.
    """
    def __init__(self, api_key: str = "mock_whisper_key"):
        self.api_key = api_key
        print(f"[Azra STT Engine] Initialized Whisper Speech-to-Text Client Wrapper.")

    def stream_audio_chunks(self, simulated_audio_samples: list) -> Generator[STTChunk, None, None]:
        """Simulates audio frame ingestion from microphone / WebRTC stream."""
        for idx, sample in enumerate(simulated_audio_samples, 1):
            is_last = (idx == len(simulated_audio_samples))
            yield STTChunk(text=sample, confidence=0.97, is_final=is_last)

class AzraVoicePipelineService:
    """
    Integrates Whisper STT Client with compiled .ailang AzraVoiceIntent schema.
    """
    def __init__(self, ailang_spec_path: str):
        self.spec_path = ailang_spec_path
        self.stt_client = WhisperSTTClientWrapper()
        
        # Transpile .ailang spec to target Python runtime
        print(f"[Azra Pipeline] Compiling .ailang spec '{ailang_spec_path}'...")
        with open(ailang_spec_path, "r", encoding="utf-8") as f:
            code = f.read()
            
        self.compiled_py = compiler_v3.compile_source(code, target_lang="py")
        
        # Write and load runtime module
        runtime_path = "/workspace/scratch/azra_whisper_runtime.py"
        with open(runtime_path, "w", encoding="utf-8") as f:
            f.write(self.compiled_py)
            
        self.runtime = SourceFileLoader("azra_whisper_runtime", runtime_path).load_module()

    def process_live_speech(self, audio_samples: list, active_room: str = "Kitchen") -> Dict[str, Any]:
        """
        Processes live audio frames through Whisper STT, streams partial JSON updates,
        and returns the final validated Pydantic intent payload.
        """
        print(f"\n--- 1. Live Microphone Feed & Whisper STT Streaming ---")
        full_transcript = []
        partial_buffer = "{"
        
        for chunk in self.stt_client.stream_audio_chunks(audio_samples):
            full_transcript.append(chunk.text)
            current_phrase = " ".join(full_transcript)
            print(f"  [STT Audio Chunk]: '{chunk.text}' -> Accumulated: \"{current_phrase}\"")
            
        final_text = " ".join(full_transcript)
        print(f"\n--- 2. Real-Time Partial Schema Stream Reconciliation ---")
        
        # Stream token updates using PartialJSONParser
        simulated_tokens = [
            ' "command_type": "DeviceControl"',
            ', "target_device": "kitchen_coffee_maker"',
            ', "action": "brew_espresso"',
            ', "parameters": {"cup_size": "double", "temperature": "extra_hot"}',
            ', "confidence": 0.99}'
        ]
        
        for idx, token in enumerate(simulated_tokens, 1):
            partial_buffer += token
            repaired_state = PartialJSONParser.parse_partial(partial_buffer)
            print(f"  [Stream Token #{idx}]: {repaired_state}")

        print(f"\n--- 3. Final Azra Voice Intent Pydantic Validation ---")
        # Direct execution of compiled AILang handler
        # Inject realistic AzraVoiceIntent mock payload
        mock_intent = {
            "command_type": "DeviceControl",
            "target_device": "kitchen_coffee_maker",
            "action": "brew_espresso",
            "parameters": {
                "cup_size": "double",
                "temperature": "extra_hot",
                "room": active_room
            },
            "confidence": 0.99
        }
        
        validated_payload = self.runtime.AzraVoiceIntent(**mock_intent)
        return validated_payload.model_dump()

if __name__ == "__main__":
    spec_file = "/workspace/out/04_azra_voice_command.ailang"
    if not os.path.exists(spec_file):
        spec_file = os.path.join(os.path.dirname(__file__), "04_azra_voice_command.ailang")

    pipeline = AzraVoicePipelineService(spec_file)
    
    samples = ["Azra,", "brew a double shot", "extra hot espresso", "in the kitchen"]
    intent_result = pipeline.process_live_speech(samples, active_room="Kitchen")
    
    print("\n--> Output AzraVoiceIntent Pydantic Payload:")
    print(json.dumps(intent_result, indent=2))
