const vscode = require('vscode');
const child_process = require('child_process');
const path = require('path');

let lspProcess = null;
let diagnosticCollection = null;
let reqIdCounter = 1;
const pendingRequests = new Map();

function sendLspMessage(process, msg) {
    const json = JSON.stringify(msg);
    const header = `Content-Length: ${Buffer.byteLength(json, 'utf8')}\r\n\r\n`;
    process.stdin.write(header + json);
}

function sendLspRequest(process, method, params) {
    const id = reqIdCounter++;
    const msg = { jsonrpc: '2.0', id: id, method: method, params: params };
    sendLspMessage(process, msg);
    return id;
}

function sendLspNotification(process, method, params) {
    const msg = { jsonrpc: '2.0', method: method, params: params };
    sendLspMessage(process, msg);
}

function activate(context) {
    console.log('[AILang VSCode] Activating AILang extension...');
    const serverScript = context.asAbsolutePath(path.join('server', 'ailang_lsp_server.py'));
    
    diagnosticCollection = vscode.languages.createDiagnosticCollection('ailang');
    context.subscriptions.push(diagnosticCollection);

    try {
        const pythonCommand = process.platform === 'win32' ? 'python' : 'python3';
        lspProcess = child_process.spawn(pythonCommand, [serverScript], { cwd: context.extensionPath });
    } catch (e) {
        vscode.window.showErrorMessage('Failed to start AILang LSP Python server. Ensure Python is installed and available on PATH.');
        return;
    }

    let buffer = '';
    lspProcess.stdout.on('data', (chunk) => {
        buffer += chunk.toString('utf8');
        while (true) {
            const match = buffer.match(/Content-Length: (\d+)\r\n\r\n/);
            if (!match) break;
            const contentLength = parseInt(match[1], 10);
            const headerLength = match[0].length;
            const totalLength = headerLength + contentLength;

            if (buffer.length < totalLength) break;

            const jsonStr = buffer.substring(headerLength, totalLength);
            buffer = buffer.substring(totalLength);

            try {
                const msg = JSON.parse(jsonStr);
                if (msg.id && pendingRequests.has(msg.id)) {
                    const callback = pendingRequests.get(msg.id);
                    pendingRequests.delete(msg.id);
                    callback(msg);
                } else if (msg.method === 'textDocument/publishDiagnostics') {
                    const uri = vscode.Uri.parse(msg.params.uri);
                    const diagnostics = (msg.params.diagnostics || []).map(d => new vscode.Diagnostic(
                        new vscode.Range(d.range.start.line, d.range.start.character, d.range.end.line, d.range.end.character),
                        d.message,
                        d.severity === 1 ? vscode.DiagnosticSeverity.Error : vscode.DiagnosticSeverity.Warning
                    ));
                    diagnosticCollection.set(uri, diagnostics);
                }
            } catch (err) {
                console.error('[AILang LSP Parse Error]', err);
            }
        }
    });

    // Initial handshake
    sendLspRequest(lspProcess, 'initialize', { processId: process.pid, rootUri: null, capabilities: {} });

    // Document events
    vscode.workspace.onDidOpenTextDocument((doc) => {
        if (doc.languageId === 'ailang') {
            sendLspNotification(lspProcess, 'textDocument/didOpen', {
                textDocument: { uri: doc.uri.toString(), languageId: 'ailang', version: doc.version, text: doc.getText() }
            });
        }
    }, null, context.subscriptions);

    vscode.workspace.onDidChangeTextDocument((event) => {
        if (event.document.languageId === 'ailang') {
            sendLspNotification(lspProcess, 'textDocument/didChange', {
                textDocument: { uri: event.document.uri.toString(), version: event.document.version },
                contentChanges: [{ text: event.document.getText() }]
            });
        }
    }, null, context.subscriptions);

    // Hover provider
    context.subscriptions.push(vscode.languages.registerHoverProvider('ailang', {
        provideHover(document, position) {
            return new Promise((resolve) => {
                const reqId = sendLspRequest(lspProcess, 'textDocument/hover', {
                    textDocument: { uri: document.uri.toString() },
                    position: { line: position.line, character: position.character }
                });
                pendingRequests.set(reqId, (res) => {
                    if (res.result && res.result.contents) {
                        const val = typeof res.result.contents === 'string' ? res.result.contents : res.result.contents.value;
                        resolve(new vscode.Hover(new vscode.MarkdownString(val)));
                    } else {
                        resolve(null);
                    }
                });
            });
        }
    }));

    // Completion provider
    context.subscriptions.push(vscode.languages.registerCompletionItemProvider('ailang', {
        provideCompletionItems(document, position) {
            return new Promise((resolve) => {
                const reqId = sendLspRequest(lspProcess, 'textDocument/completion', {
                    textDocument: { uri: document.uri.toString() },
                    position: { line: position.line, character: position.character }
                });
                pendingRequests.set(reqId, (res) => {
                    if (res.result && Array.isArray(res.result)) {
                        const items = res.result.map(i => {
                            const item = new vscode.CompletionItem(i.label, i.kind || vscode.CompletionItemKind.Keyword);
                            item.detail = i.detail;
                            item.documentation = new vscode.MarkdownString(i.documentation || '');
                            return item;
                        });
                        resolve(items);
                    } else {
                        resolve([]);
                    }
                });
            });
        }
    }));
}

function deactivate() {
    if (lspProcess) {
        lspProcess.kill();
    }
}

module.exports = { activate, deactivate };
