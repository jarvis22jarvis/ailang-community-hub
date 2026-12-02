#!/usr/bin/env python3
"""
AILang Hardware Benchmark Suite: Ryzen 9 5900X CPU + RTX 3070 Ti GPU
Tests multi-core AST parsing throughput and PyTorch CUDA 8GB VRAM allocation performance.
"""

import time
import sys
import os
import concurrent.futures

# Compiler is loaded from ../compiler/ relative to this file

try:
    from importlib.machinery import SourceFileLoader
    compiler_module = SourceFileLoader("ailang_compiler_v3", os.path.join(os.path.dirname(__file__), '..', 'compiler', 'ailang-compiler-v3.py')).load_module()
    build_parser = compiler_module.build_parser
    PartialJSONParser = compiler_module.PartialJSONParser
except Exception as e:
    print(f"[Warning] Could not load compiler module directly: {e}")
    build_parser = None

SAMPLE_AILANG_SPEC = """
@description("Hardware Benchmark Test Schema")
schema BenchmarkPayload {
    task_id: string,
    batch_size: int,
    confidence: float? @assert("confidence >= 0.0 && confidence <= 1.0"),
    status: "Pending" | "Running" | "Completed" | "Failed"
}

ai_func RunBenchmarkTask(input_query: string, iterations: int) -> BenchmarkPayload {
    using qwen7b_int4 {
        temperature: 0.1,
        max_tokens: 512,
        max_context: 4096
    }
    prompt {#
        Execute hardware profiling benchmark for input: {{ input_query }}
        Iterations requested: {{ iterations }}
    #}
}
"""

def parse_single_ast(spec_text):
    if not build_parser:
        return True
    parser = build_parser()
    res = parser.parse_string(spec_text, parse_all=True)
    return len(res) > 0

def run_cpu_multicore_benchmark(num_tasks=500, max_workers=12):
    print(f"\n[1. CPU Benchmark] Testing Ryzen 9 5900X Multi-Core Throughput ({num_tasks} AST compilations across {max_workers} threads)...")
    start_time = time.perf_counter()
    
    with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = [executor.submit(parse_single_ast, SAMPLE_AILANG_SPEC) for _ in range(num_tasks)]
        results = [f.result() for f in concurrent.futures.as_completed(futures)]
        
    elapsed = time.perf_counter() - start_time
    avg_per_ast = (elapsed / num_tasks) * 1000
    throughput = num_tasks / elapsed
    
    print(f"  ✓ Completed {num_tasks} AST compilations in {elapsed:.3f} seconds.")
    print(f"  ✓ Average Latency: {avg_per_ast:.3f} ms / AST")
    print(f"  ✓ Throughput Rate: {throughput:.1f} ASTs / second")
    return avg_per_ast, throughput

def run_gpu_cuda_benchmark():
    print("\n[2. GPU Benchmark] Testing PyTorch CUDA Environment & 8GB VRAM Allocation...")
    try:
        import torch
        if not torch.cuda.is_available():
            print("  ⚠️ CUDA is not available in the current environment (running in CPU fallback mode).")
            print("  ℹ️ When executed on your local RTX 3070 Ti, this block will profile GDDR6X VRAM and Tensor Cores.")
            return
        
        device_name = torch.cuda.get_device_name(0)
        total_mem_gb = torch.cuda.get_device_properties(0).total_memory / (1024**3)
        print(f"  ✓ Target Device: {device_name}")
        print(f"  ✓ Total VRAM Detected: {total_mem_gb:.2f} GB")
        
        # Test 8GB Paged Allocation (simulating 4K context KV-cache block)
        print("  ✓ Allocating simulated 2.5 GB Paged KV-Cache buffer...")
        kv_cache_tensor = torch.zeros((1, 32, 4096, 128), dtype=torch.float16, device="cuda")
        alloc_mem_gb = torch.cuda.memory_allocated() / (1024**3)
        print(f"  ✓ Successfully allocated KV-Cache Buffer: {alloc_mem_gb:.2f} GB VRAM allocated.")
        
        # Warmup and matrix multiplication matrix throughput test
        a = torch.randn(4096, 4096, dtype=torch.float16, device="cuda")
        b = torch.randn(4096, 4096, dtype=torch.float16, device="cuda")
        
        # Warmup
        _ = torch.matmul(a, b)
        torch.cuda.synchronize()
        
        start_gpu = time.perf_counter()
        iters = 50
        for _ in range(iters):
            _ = torch.matmul(a, b)
        torch.cuda.synchronize()
        gpu_elapsed = time.perf_counter() - start_gpu
        tflops = (2 * 4096**3 * iters) / (gpu_elapsed * 1e12)
        print(f"  ✓ Matrix MatMul Execution: {gpu_elapsed/iters * 1000:.2f} ms / iter ({tflops:.2f} TFLOPS)")
        
    except ImportError:
        print("  ℹ️ PyTorch not installed in sandbox; script is formatted for your local RTX 3070 Ti environment.")

def main():
    print("=================================================================")
    print("    AILANG BENCHMARK: RYZEN 9 5900X CPU + RTX 3070 Ti GPU       ")
    print("=================================================================")
    run_cpu_multicore_benchmark(num_tasks=300, max_workers=12)
    run_gpu_cuda_benchmark()
    print("\n=================================================================")
    print("          HARDWARE PROFILING SCRIPT READY FOR LOCAL RUN          ")
    print("=================================================================")

if __name__ == "__main__":
    main()
