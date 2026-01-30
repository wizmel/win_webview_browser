"""Terminal module: ConPTY-based terminal using pywinpty + xterm.js for full TUI support."""

import threading
import queue
import os
import sys
import json
import socket
import subprocess
import base64

from winpty import PtyProcess

DATA_DIR = os.path.join(os.path.expanduser("~"), ".win_webview_browser")
PORT_FILE = os.path.join(DATA_DIR, "terminal_server.port")
PID_FILE = os.path.join(DATA_DIR, "terminal_server.pid")


class Terminal:
    """Manages a ConPTY-based interactive terminal session."""

    REPLAY_BUFFER_MAX = 128 * 1024  # 128KB of recent output for reconnection

    def __init__(self, session_id=0, name=""):
        self.id = session_id
        self.name = name or f"Session {session_id}"
        self._proc = None
        self._output_queue = queue.Queue()
        self._running = False
        self._replay_buf = []
        self._replay_len = 0

    @property
    def alive(self):
        return self._running and self._proc is not None and self._proc.isalive()

    def start(self, cols=120, rows=30):
        if self._running and self._proc is not None and self._proc.isalive():
            return
        self._running = True
        home = os.path.expanduser("~")
        self._proc = PtyProcess.spawn(
            "cmd.exe",
            dimensions=(rows, cols),
            cwd=home,
        )
        t = threading.Thread(target=self._read_loop, daemon=True)
        t.start()

    def _read_loop(self):
        try:
            while self._running and self._proc is not None and self._proc.isalive():
                try:
                    data = self._proc.read(4096)
                    if data:
                        self._output_queue.put(data)
                        # Append to replay buffer
                        self._replay_buf.append(data)
                        self._replay_len += len(data)
                        # Trim if over limit
                        while self._replay_len > self.REPLAY_BUFFER_MAX and self._replay_buf:
                            removed = self._replay_buf.pop(0)
                            self._replay_len -= len(removed)
                except EOFError:
                    break
                except Exception:
                    break
        except Exception:
            pass
        self._running = False

    def write(self, data):
        """Write raw data to the PTY (keystrokes, escape sequences, etc.)."""
        if not self._running or self._proc is None or not self._proc.isalive():
            self.start()
        try:
            self._proc.write(data)
        except Exception as e:
            self._output_queue.put(f"\r\n[Error: {e}]\r\n")

    def read_output(self):
        """Read all available output from the queue."""
        chunks = []
        while not self._output_queue.empty():
            try:
                chunks.append(self._output_queue.get_nowait())
            except queue.Empty:
                break
        return "".join(chunks)

    def get_replay(self):
        """Return buffered output for reconnection replay."""
        return "".join(self._replay_buf)

    def resize(self, cols, rows):
        if self._proc and self._proc.isalive():
            try:
                self._proc.setwinsize(rows, cols)
            except Exception:
                pass

    def stop(self):
        self._running = False
        if self._proc:
            try:
                self._proc.terminate()
            except Exception:
                pass
            self._proc = None


class _SessionProxy:
    """Lightweight proxy for a remote terminal session on the server."""

    def __init__(self, mgr, sid):
        self._mgr = mgr
        self.id = sid

    @property
    def name(self):
        resp = self._mgr._cmd({"cmd": "get_name", "id": self.id})
        return resp.get("name", f"Session {self.id}")

    @property
    def alive(self):
        resp = self._mgr._cmd({"cmd": "get_name", "id": self.id})
        return resp.get("alive", False)

    def write(self, data):
        self._mgr._cmd({"cmd": "write", "id": self.id, "data": data})

    def read_output(self):
        resp = self._mgr._cmd({"cmd": "read", "id": self.id})
        b64 = resp.get("data", "")
        if b64:
            return base64.b64decode(b64).decode("utf-8", errors="surrogateescape")
        return ""

    def resize(self, cols, rows):
        self._mgr._cmd({"cmd": "resize", "id": self.id, "cols": cols, "rows": rows})

    def get_replay(self):
        resp = self._mgr._cmd({"cmd": "replay", "id": self.id})
        b64 = resp.get("data", "")
        if b64:
            return base64.b64decode(b64).decode("utf-8", errors="surrogateescape")
        return ""


class TerminalManager:
    """Client that communicates with the background terminal server."""

    def __init__(self):
        self.active_id: int | None = None
        self._sock = None
        self._lock = threading.Lock()
        self._buf = b""

    # ---- Server connection management ----

    def _ensure_server(self):
        """Connect to existing server or start a new one."""
        if self._sock is not None:
            try:
                resp = self._send({"cmd": "ping"})
                if resp.get("ok"):
                    return
            except Exception:
                self._sock = None

        # Try connecting to existing server
        port = self._read_port()
        if port:
            try:
                self._connect(port)
                resp = self._send({"cmd": "ping"})
                if resp.get("ok"):
                    return
            except Exception:
                self._sock = None

        # Start new server and wait for it
        self._start_server()
        import time
        for _ in range(30):
            time.sleep(0.2)
            port = self._read_port()
            if port:
                try:
                    self._connect(port)
                    resp = self._send({"cmd": "ping"})
                    if resp.get("ok"):
                        return
                except Exception:
                    self._sock = None

    def _read_port(self):
        try:
            with open(PORT_FILE, "r") as f:
                return int(f.read().strip())
        except (FileNotFoundError, ValueError):
            return None

    def _start_server(self):
        CREATE_NO_WINDOW = 0x08000000
        DETACHED_PROCESS = 0x00000008
        server_script = os.path.join(
            os.path.dirname(os.path.abspath(__file__)), "terminal_server.py"
        )
        subprocess.Popen(
            [sys.executable, server_script],
            creationflags=DETACHED_PROCESS | CREATE_NO_WINDOW,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

    def _connect(self, port):
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(3)
        s.connect(("127.0.0.1", port))
        s.settimeout(5)
        self._sock = s
        self._buf = b""

    def _send(self, req):
        data = json.dumps(req, ensure_ascii=False).encode("utf-8") + b"\n"
        self._sock.sendall(data)
        while b"\n" not in self._buf:
            chunk = self._sock.recv(65536)
            if not chunk:
                raise ConnectionError("Server closed connection")
            self._buf += chunk
        line, self._buf = self._buf.split(b"\n", 1)
        return json.loads(line.decode("utf-8"))

    def _cmd(self, req):
        with self._lock:
            self._ensure_server()
            try:
                return self._send(req)
            except Exception:
                self._sock = None
                self._ensure_server()
                return self._send(req)

    # ---- Public API (same interface as before) ----

    def create_session(self, cols=120, rows=30) -> int:
        resp = self._cmd({"cmd": "create", "cols": cols, "rows": rows})
        sid = resp["id"]
        self.active_id = sid
        return sid

    def list_sessions(self) -> list[dict]:
        resp = self._cmd({"cmd": "list"})
        return resp.get("sessions", [])

    def kill_session(self, sid: int):
        self._cmd({"cmd": "kill", "id": sid})
        if self.active_id == sid:
            self.active_id = None

    def connect(self, sid: int) -> bool:
        self.active_id = sid
        return True

    @property
    def active(self) -> _SessionProxy | None:
        if self.active_id is not None:
            return _SessionProxy(self, self.active_id)
        return None

    def cleanup_dead(self):
        # Server handles cleanup automatically in list_sessions
        pass


def get_terminal_html():
    """Full-page terminal UI using xterm.js for proper TUI rendering."""
    return r"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="UTF-8">
<title>Terminal</title>
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/@xterm/xterm@5.5.0/css/xterm.min.css">
<style>
@import url('https://fonts.googleapis.com/css2?family=Share+Tech+Mono&display=swap');
* { margin: 0; padding: 0; box-sizing: border-box; }
html, body { height: 100%; background: #0a0a00; color: #ffff00;
    font-family: 'Share Tech Mono', 'Consolas', monospace; overflow: hidden; }
body { display: flex; flex-direction: column; }

#term-toolbar {
    display: flex; align-items: center; height: 32px;
    background: #0a0a00; border-bottom: 1px solid #333300;
    padding: 0 8px; gap: 6px; flex-shrink: 0;
    user-select: none;
}
#term-toolbar button {
    background: none; border: none; color: #999900; font-size: 12px;
    cursor: pointer; padding: 3px 8px; border-radius: 2px;
    font-family: 'Share Tech Mono', monospace;
}
#term-toolbar button:hover { background: rgba(255,255,0,0.1); color: #ffff00; }
#term-toolbar .title { flex: 1; font-size: 12px; color: #999900; letter-spacing: 1px; }
.ctrl-btn { background: rgba(255,255,0,0.08) !important; color: #ffff00 !important;
    border: 1px solid #333300 !important; }
.ctrl-btn:hover { background: rgba(255,255,0,0.15) !important; }

#term-container { flex: 1; overflow: hidden; }

#term-input-row {
    display: flex; align-items: center;
    background: #0a0a00; padding: 4px 8px; flex-shrink: 0;
    border-top: 1px solid #333300;
}
#term-input {
    flex: 1; background: rgba(255,255,0,0.05); border: 1px solid #333300; color: #ffff00;
    font-family: 'Share Tech Mono','Consolas',monospace; font-size: 14px; outline: none;
    padding: 6px 8px; border-radius: 2px; caret-color: #ffff00;
    text-shadow: 0 0 4px rgba(255,255,0,0.3);
}
#term-input:focus { border-color: #ffff00; box-shadow: 0 0 6px rgba(255,255,0,0.2); }
#term-send {
    background: #333300; border: 1px solid #666600; color: #ffff00; padding: 6px 14px;
    border-radius: 2px; cursor: pointer; font-size: 13px; margin-left: 6px;
    font-family: 'Share Tech Mono', monospace;
}
#term-send:hover { background: #4d3d00; border-color: #ffff00; }

#term-keys {
    display: flex; gap: 4px; padding: 4px 8px; background: #050500;
    flex-shrink: 0; flex-wrap: wrap; border-top: 1px solid #1a1a00;
}
#term-keys button {
    background: rgba(255,255,0,0.06); border: 1px solid #333300; color: #999900;
    font-size: 12px; padding: 4px 10px;
    border-radius: 2px; cursor: pointer; min-width: 36px;
    font-family: 'Share Tech Mono', monospace;
}
#term-keys button:hover { background: rgba(255,255,0,0.12); color: #ffff00;
    border-color: #666600; }

/* Context Menu */
#ctx-menu {
    display: none; position: fixed; z-index: 99999;
    background: #111100; border: 1px solid #333300;
    border-radius: 4px; min-width: 160px; padding: 4px 0;
    box-shadow: 0 4px 12px rgba(0,0,0,0.8);
    font-family: 'Share Tech Mono', monospace;
}
#ctx-menu .ctx-item {
    display: flex; align-items: center; gap: 10px;
    padding: 8px 16px; cursor: pointer; font-size: 13px; color: #cccc00;
    white-space: nowrap;
}
#ctx-menu .ctx-item:hover { background: rgba(255,255,0,0.1); color: #ffff00; }
#ctx-menu .ctx-item .ctx-shortcut { margin-left: auto; font-size: 11px; color: #666600; }
#ctx-menu .ctx-sep { border-top: 1px solid #333300; margin: 4px 0; }
</style>
</head>
<body>

<div id="term-toolbar">
    <span class="title" id="term-session-name">Terminal</span>
    <button class="ctrl-btn" onclick="sendRaw('\x03')">Ctrl+C</button>
    <button class="ctrl-btn" onclick="sendRaw('\x04')">Ctrl+D</button>
    <button onclick="copySelection()">&#128203; コピー</button>
    <button onclick="_termActive=false;setTimeout(function(){pywebview.api.open_terminal()},0)">&#9776; セッション一覧</button>
    <button onclick="_termActive=false;setTimeout(function(){pywebview.api.go_home()},0)">&#8962; ブラウザ</button>
</div>

<div id="term-container"></div>

<div id="ctx-menu">
    <div class="ctx-item" id="ctx-copy">コピー<span class="ctx-shortcut">Ctrl+C</span></div>
    <div class="ctx-item" id="ctx-paste">貼り付け<span class="ctx-shortcut">Ctrl+V</span></div>
    <div class="ctx-sep"></div>
    <div class="ctx-item" id="ctx-select-all">すべて選択<span class="ctx-shortcut">Ctrl+A</span></div>
    <div class="ctx-item" id="ctx-clear">画面クリア</div>
</div>

<div id="term-input-row">
    <span style="color:#ffff00;margin-right:4px;font-size:14px;text-shadow:0 0 6px rgba(255,255,0,0.4);">&gt;</span>
    <input type="text" id="term-input" autocomplete="off" autocorrect="off" autocapitalize="off"
           spellcheck="false" placeholder="コマンドを入力してEnterで送信">
</div>

<div id="term-keys">
    <button onclick="sendRaw('\x1b[A')">↑</button>
    <button onclick="sendRaw('\x1b[B')">↓</button>
    <button onclick="sendRaw('\x1b[D')">←</button>
    <button onclick="sendRaw('\x1b[C')">→</button>
    <button onclick="sendRaw('\t')">Tab</button>
    <button onclick="sendRaw(' ')">Space</button>
    <button onclick="sendRaw('\x1b')">Esc</button>
    <button onclick="sendRaw('\r')">Enter</button>
    <button onclick="sendRaw('y')">y</button>
    <button onclick="sendRaw('n')">n</button>
</div>

<script src="https://cdn.jsdelivr.net/npm/@xterm/xterm@5.5.0/lib/xterm.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/@xterm/addon-fit@0.10.0/lib/addon-fit.min.js"></script>
<script>
var _termActive = true;
var term = null;
var fitAddon = null;
var inputEl = document.getElementById('term-input');
var cmdHistory = [];
var histIdx = -1;

// --- Send raw data to PTY ---
function sendRaw(data) {
    if (window.pywebview) pywebview.api.terminal_write(data);
}

// --- Copy ---
function copySelection() {
    var sel = term ? term.getSelection() : '';
    if (!sel) return;
    if (window.pywebview) {
        pywebview.api.copy_to_clipboard(sel);
    }
}

// --- Context Menu ---
var ctxMenu = document.getElementById('ctx-menu');
function showCtxMenu(x, y) {
    ctxMenu.style.left = x + 'px';
    ctxMenu.style.top = y + 'px';
    ctxMenu.style.display = 'block';
    // Keep within viewport
    var rect = ctxMenu.getBoundingClientRect();
    if (rect.right > window.innerWidth) ctxMenu.style.left = (window.innerWidth - rect.width - 4) + 'px';
    if (rect.bottom > window.innerHeight) ctxMenu.style.top = (window.innerHeight - rect.height - 4) + 'px';
}
function hideCtxMenu() { ctxMenu.style.display = 'none'; }

document.addEventListener('click', hideCtxMenu);
document.addEventListener('contextmenu', function(e) {
    e.preventDefault();
    showCtxMenu(e.clientX, e.clientY);
});
document.getElementById('ctx-copy').onclick = function() {
    hideCtxMenu();
    copySelection();
};
document.getElementById('ctx-paste').onclick = function() {
    hideCtxMenu();
    pasteToTerm();
};
document.getElementById('ctx-select-all').onclick = function() {
    hideCtxMenu();
    if (term) term.selectAll();
};
document.getElementById('ctx-clear').onclick = function() {
    hideCtxMenu();
    if (term) term.clear();
};

// --- Send command from input field ---
function sendCmd() {
    var cmd = inputEl.value;
    if (cmd) { cmdHistory.push(cmd); histIdx = cmdHistory.length; }
    inputEl.value = '';
    sendRaw(cmd + '\r');
    inputEl.focus();
}

// --- Input field key handling ---
inputEl.addEventListener('keydown', function(e) {
    if (e.key === 'Enter') {
        e.preventDefault();
        sendCmd();
    } else if (e.key === 'ArrowUp' && (inputEl.value === '' || histIdx >= 0)) {
        e.preventDefault();
        if (histIdx > 0) { histIdx--; inputEl.value = cmdHistory[histIdx]; }
        else if (histIdx === 0) { inputEl.value = cmdHistory[0]; }
    } else if (e.key === 'ArrowDown' && histIdx >= 0) {
        e.preventDefault();
        if (histIdx < cmdHistory.length - 1) { histIdx++; inputEl.value = cmdHistory[histIdx]; }
        else { histIdx = cmdHistory.length; inputEl.value = ''; }
    } else if (e.ctrlKey && !e.altKey && !e.metaKey) {
        var code = e.key.toLowerCase();
        // Allow Ctrl+C/V/A/X for clipboard operations in input field
        if (code === 'c' || code === 'v' || code === 'a' || code === 'x') {
            return; // Let browser handle copy/paste/select-all/cut
        }
        if (code.length === 1 && code >= 'a' && code <= 'z') {
            e.preventDefault();
            sendRaw(String.fromCharCode(code.charCodeAt(0) - 96));
        }
    }
});

// --- Paste from clipboard into xterm ---
function pasteToTerm() {
    if (window.pywebview) {
        pywebview.api.read_clipboard().then(function(text) {
            if (text) sendRaw(text);
        });
    }
}

// --- xterm.js keyboard: also forward to PTY ---
function setupXtermKeyboard() {
    term.attachCustomKeyEventHandler(function(e) {
        // Ctrl+V: paste from clipboard
        if (e.ctrlKey && e.key === 'v' && e.type === 'keydown') {
            pasteToTerm();
            return false; // prevent xterm default
        }
        // Ctrl+C: copy selection (if any), else send SIGINT
        if (e.ctrlKey && e.key === 'c' && e.type === 'keydown') {
            var sel = term.getSelection();
            if (sel) {
                pywebview.api.copy_to_clipboard(sel);
                term.clearSelection();
                return false;
            }
            // No selection: let onKey send Ctrl+C to PTY
        }
        return true;
    });
    term.onKey(function(ev) {
        sendRaw(ev.key);
    });
    // Handle paste into xterm (onData catches paste + terminal queries)
    term.onData(function(data) {
        // Only forward multi-char data that is NOT an escape sequence.
        // xterm.js sends device queries (e.g. \x1b[c) via onData which
        // ConPTY echoes as garbage like ^[[?1;2c on the command line.
        if (data.length > 1 && data.charCodeAt(0) !== 0x1b) {
            sendRaw(data);
        }
    });
}

// --- Poll output from PTY ---
function pollOutput() {
    if (!_termActive) return;
    if (window.pywebview) {
        pywebview.api.terminal_read().then(function(text) {
            if (!_termActive) return;
            if (text && term) term.write(text);
            setTimeout(pollOutput, 30);
        }).catch(function() {});
    } else {
        setTimeout(pollOutput, 200);
    }
}

// --- Resize handling ---
function fitTerminal() {
    if (fitAddon && term) {
        fitAddon.fit();
        var dims = fitAddon.proposeDimensions();
        if (dims && window.pywebview) {
            pywebview.api.terminal_resize(dims.cols, dims.rows);
        }
    }
}

// --- Init ---
function _init() {
    term = new window.Terminal({
        cursorBlink: true,
        fontSize: 14,
        fontFamily: "'Share Tech Mono', 'Cascadia Mono', 'Consolas', 'Courier New', monospace",
        theme: {
            background: '#0a0a00',
            foreground: '#CCCCCC',
            cursor: '#ffff00',
            cursorAccent: '#0a0a00',
            selectionBackground: 'rgba(255,255,0,0.25)',
            selectionForeground: '#FFFFFF',
            black: '#000000',
            brightBlack: '#666666',
            white: '#CCCCCC',
            brightWhite: '#FFFFFF',
            green: '#00CC00',
            brightGreen: '#00FF00',
            yellow: '#CCCC00',
            brightYellow: '#FFFF00',
            blue: '#0000CC',
            brightBlue: '#0000FF',
            cyan: '#00CCCC',
            brightCyan: '#00FFFF',
            red: '#CC0000',
            brightRed: '#FF0000',
            magenta: '#CC00CC',
            brightMagenta: '#FF00FF',
        },
        allowProposedApi: true,
    });

    fitAddon = new window.FitAddon.FitAddon();
    term.loadAddon(fitAddon);
    term.open(document.getElementById('term-container'));
    fitAddon.fit();

    setupXtermKeyboard();

    // Get initial size and start polling
    var dims = fitAddon.proposeDimensions();
    var cols = dims ? dims.cols : 120;
    var rows = dims ? dims.rows : 30;

    // Ensure active session exists, then replay buffered output
    pywebview.api.terminal_ensure_active(cols, rows).then(function(name) {
        if (name) {
            document.getElementById('term-session-name').textContent = name;
        }
        // Replay previous output so the screen isn't blank on reconnect
        return pywebview.api.terminal_replay();
    }).then(function(replay) {
        if (replay && term) {
            term.write(replay);
        }
    }).catch(function(err) {
        // Ignore errors
    }).then(function() {
        pollOutput();
    });

    // Resize on window resize
    window.addEventListener('resize', function() {
        fitTerminal();
    });

    inputEl.focus();
}

if (window.pywebview) { _init(); }
else { window.addEventListener('pywebviewready', _init); }
</script>
</body>
</html>"""
