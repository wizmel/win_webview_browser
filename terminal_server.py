"""Background terminal session server.

Keeps terminal sessions alive independently of the main GUI app.
Communicates with the main app via JSON-line protocol over localhost TCP.
"""

import sys
import os
import json
import socket
import threading
import base64

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from terminal import Terminal

DATA_DIR = os.path.join(os.path.expanduser("~"), ".win_webview_browser")
PORT_FILE = os.path.join(DATA_DIR, "terminal_server.port")
PID_FILE = os.path.join(DATA_DIR, "terminal_server.pid")


class SessionManager:
    """Server-side manager for multiple terminal sessions."""

    def __init__(self):
        self.sessions: dict[int, Terminal] = {}
        self._next_id = 1
        self._lock = threading.Lock()

    def create(self, cols=120, rows=30):
        with self._lock:
            sid = self._next_id
            self._next_id += 1
            t = Terminal(session_id=sid, name=f"Session {sid}")
            t.start(cols=cols, rows=rows)
            self.sessions[sid] = t
            return {"ok": True, "id": sid, "name": t.name}

    def list_sessions(self):
        with self._lock:
            self._cleanup_dead()
            result = []
            for t in self.sessions.values():
                result.append({"id": t.id, "name": t.name, "alive": t.alive})
            return {"ok": True, "sessions": result}

    def kill(self, sid):
        with self._lock:
            t = self.sessions.pop(sid, None)
            if t:
                t.stop()
                return {"ok": True}
            return {"ok": False, "error": "Session not found"}

    def write(self, sid, data):
        t = self.sessions.get(sid)
        if t:
            t.write(data)
            return {"ok": True}
        return {"ok": False, "error": "Session not found"}

    def read(self, sid):
        t = self.sessions.get(sid)
        if t:
            raw = t.read_output()
            b64 = base64.b64encode(raw.encode("utf-8", errors="surrogateescape")).decode("ascii")
            return {"ok": True, "data": b64}
        return {"ok": False, "error": "Session not found", "data": ""}

    def resize(self, sid, cols, rows):
        t = self.sessions.get(sid)
        if t:
            t.resize(cols, rows)
            return {"ok": True}
        return {"ok": False, "error": "Session not found"}

    def get_name(self, sid):
        t = self.sessions.get(sid)
        if t:
            return {"ok": True, "name": t.name, "alive": t.alive}
        return {"ok": False, "error": "Session not found"}

    def replay(self, sid):
        t = self.sessions.get(sid)
        if t:
            raw = t.get_replay()
            b64 = base64.b64encode(raw.encode("utf-8", errors="surrogateescape")).decode("ascii")
            return {"ok": True, "data": b64}
        return {"ok": False, "error": "Session not found", "data": ""}

    def _cleanup_dead(self):
        dead = [sid for sid, t in self.sessions.items() if not t.alive]
        for sid in dead:
            self.sessions.pop(sid, None)


def handle_client(conn, mgr):
    """Handle a single client connection (JSON-line protocol)."""
    buf = b""
    try:
        while True:
            data = conn.recv(8192)
            if not data:
                break
            buf += data
            while b"\n" in buf:
                line, buf = buf.split(b"\n", 1)
                try:
                    req = json.loads(line.decode("utf-8"))
                    resp = dispatch(req, mgr)
                except Exception as e:
                    resp = {"ok": False, "error": str(e)}
                conn.sendall(json.dumps(resp).encode("utf-8") + b"\n")
    except (ConnectionResetError, BrokenPipeError, OSError):
        pass
    finally:
        conn.close()


def dispatch(req, mgr):
    """Route a request to the appropriate SessionManager method."""
    cmd = req.get("cmd", "")
    if cmd == "ping":
        return {"ok": True}
    elif cmd == "create":
        return mgr.create(cols=req.get("cols", 120), rows=req.get("rows", 30))
    elif cmd == "list":
        return mgr.list_sessions()
    elif cmd == "kill":
        return mgr.kill(req["id"])
    elif cmd == "write":
        return mgr.write(req["id"], req["data"])
    elif cmd == "read":
        return mgr.read(req["id"])
    elif cmd == "resize":
        return mgr.resize(req["id"], req["cols"], req["rows"])
    elif cmd == "get_name":
        return mgr.get_name(req["id"])
    elif cmd == "replay":
        return mgr.replay(req["id"])
    elif cmd == "shutdown":
        for t in list(mgr.sessions.values()):
            t.stop()
        os._exit(0)
    else:
        return {"ok": False, "error": f"Unknown command: {cmd}"}


def main():
    os.makedirs(DATA_DIR, exist_ok=True)

    mgr = SessionManager()

    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("127.0.0.1", 0))
    port = srv.getsockname()[1]
    srv.listen(5)

    # Save port and PID so the main app can find us
    with open(PORT_FILE, "w") as f:
        f.write(str(port))
    with open(PID_FILE, "w") as f:
        f.write(str(os.getpid()))

    try:
        while True:
            conn, _ = srv.accept()
            threading.Thread(target=handle_client, args=(conn, mgr), daemon=True).start()
    except KeyboardInterrupt:
        pass
    finally:
        srv.close()
        try:
            os.remove(PORT_FILE)
            os.remove(PID_FILE)
        except OSError:
            pass


if __name__ == "__main__":
    main()
