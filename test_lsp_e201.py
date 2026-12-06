#!/usr/bin/env python3
"""Live test for the .ailang LSP server (compiler/ailang_lsp_server.py).

Run from the ailang-community-hub repo root:
    python test_lsp_e201.py

It starts the server, opens a bad file where the undefined type
NoSuchType sits on line 6, and prints what diagnostics the server
reports. PASS = E201 reported on line 6 (character 32).

Works on Windows and Linux. Uses the same Python you run the
compiler with, so run it with that python (venv or system).
"""
import json
import queue
import subprocess
import sys
import os
import threading

REPO_ROOT = os.path.dirname(os.path.abspath(__file__))
SERVER = (os.path.join(REPO_ROOT, sys.argv[1]) if len(sys.argv) > 1
          else os.path.join(REPO_ROOT, "compiler", "ailang_lsp_server.py"))

BAD_CODE = """// bad file for LSP E201 live test
schema Good {
    name: string
}

ai_func Broken(text: string) -> NoSuchType {
    using gpt4o {
        temperature: 0.1
    }

    prompt {#
        Do it: {{ text }}
    #}
}
"""

EXPECTED_LINE_1BASED = 6
EXPECTED_CHAR = 32


def send(proc, obj):
    body = json.dumps(obj).encode("utf-8")
    proc.stdin.write(b"Content-Length: %d\r\n\r\n" % len(body) + body)
    proc.stdin.flush()


def reader_thread(proc, out_queue):
    """One thread owns all stdout reads, so buffering is never an issue."""
    try:
        while True:
            headers = {}
            while True:
                line = proc.stdout.readline()
                if not line:
                    return
                line = line.strip()
                if not line:
                    break
                if b":" in line:
                    k, v = line.decode("utf-8", "replace").split(":", 1)
                    headers[k.strip().lower()] = v.strip()
            length = int(headers.get("content-length", "0"))
            if not length:
                continue
            body = b""
            while len(body) < length:
                chunk = proc.stdout.read(length - len(body))
                if not chunk:
                    return
                body += chunk
            out_queue.put(json.loads(body.decode("utf-8")))
    except Exception:
        return


def read_msg(out_queue, timeout=15):
    try:
        return out_queue.get(timeout=timeout)
    except queue.Empty:
        return None


def main():
    if not os.path.exists(SERVER):
        print("SERVER NOT FOUND:", SERVER)
        print("Run this script from the ailang-community-hub repo root,")
        print("next to the compiler folder. If the file is missing,")
        print("re-download the hub from GitHub - the LSP server was")
        print("added after the last fresh download.")
        return 1

    proc = subprocess.Popen(
        [sys.executable, SERVER],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        cwd=REPO_ROOT,
    )
    out_queue = queue.Queue()
    t = threading.Thread(target=reader_thread, args=(proc, out_queue), daemon=True)
    t.start()

    send(proc, {"jsonrpc": "2.0", "id": 1, "method": "initialize",
                "params": {"processId": None, "rootUri": None, "capabilities": {}}})
    init = read_msg(out_queue)
    print("initialize reply:", "OK" if init and "result" in init else init)

    send(proc, {"jsonrpc": "2.0", "method": "textDocument/didOpen",
                "params": {"textDocument": {
                    "uri": "file:///test_bad.ailang",
                    "languageId": "ailang",
                    "version": 1,
                    "text": BAD_CODE}}})

    diags = None
    for _ in range(5):
        msg = read_msg(out_queue, timeout=15)
        if msg is None:
            break
        if msg.get("method") == "textDocument/publishDiagnostics":
            diags = msg["params"]["diagnostics"]
            break

    if diags is None:
        print("NO DIAGNOSTICS MESSAGE RECEIVED - server may not have loaded the compiler.")
        print("(Check compiler/ailang_lsp_server.py exists and ailang-compiler-v4.py is in the repo.)")
    elif not diags:
        print("DIAGNOSTICS: empty - no E201 reported. Server likely did not load the compiler,")
        print("or the bad file parsed as valid. Check the server started with hub v4 loaded.")
    else:
        for d in diags:
            r = d["range"]["start"]
            print(f"  {d.get('code')}: line {r['line'] + 1} char {r['character']} - {d.get('message')}")
        e201 = [d for d in diags if d.get("code") == "E201"]
        if e201:
            r = e201[0]["range"]["start"]
            if r["line"] + 1 == EXPECTED_LINE_1BASED and r["character"] == EXPECTED_CHAR:
                print("RESULT: PASS - E201 on the right line (line 6, char 32).")
            else:
                print(f"RESULT: FAIL - E201 reported on line {r['line'] + 1} char {r['character']}, "
                      f"expected line {EXPECTED_LINE_1BASED} char {EXPECTED_CHAR}.")
        else:
            print("RESULT: FAIL - no E201 diagnostic at all.")

    try:
        send(proc, {"jsonrpc": "2.0", "id": 99, "method": "shutdown", "params": None})
        read_msg(out_queue, timeout=5)
        send(proc, {"jsonrpc": "2.0", "method": "exit"})
    except Exception:
        pass
    try:
        proc.wait(timeout=5)
    except Exception:
        proc.kill()
    return 0


if __name__ == "__main__":
    sys.exit(main())
