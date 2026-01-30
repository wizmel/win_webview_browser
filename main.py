import json
import os
import sys
import threading
import webview

import database
from browser import get_home_html, get_toolbar_js
from terminal import TerminalManager, get_terminal_html

TOOLBAR_JS = get_toolbar_js()
HOME_HTML = get_home_html()
TERMINAL_HTML = get_terminal_html()

_window = None
_is_home = True  # Track whether we're on the home page
_term_mgr = TerminalManager()


def _normalize_url(input_str):
    """Normalize user input to a valid URL or search query."""
    input_str = input_str.strip()
    if not input_str:
        return ""
    if input_str.startswith("http://") or input_str.startswith("https://"):
        return input_str
    # Looks like a domain
    if "." in input_str and " " not in input_str:
        return "https://" + input_str
    # Search query
    settings = database.get_settings()
    engine = settings.get("search_engine", "google")
    engines = {
        "google": "https://www.google.com/search?q=",
        "bing": "https://www.bing.com/search?q=",
        "duckduckgo": "https://duckduckgo.com/?q=",
    }
    base = engines.get(engine, engines["google"])
    return base + input_str


def _inject_toolbar():
    """Inject the toolbar into the currently loaded page."""
    global _window
    if _window and not _is_home:
        try:
            _window.evaluate_js(TOOLBAR_JS)
        except Exception:
            pass


def _on_loaded():
    """Called when a page finishes loading."""
    global _is_home
    if not _is_home:
        # Record history
        try:
            url = _window.evaluate_js("location.href")
            title = _window.evaluate_js("document.title") or url
            if url and not url.startswith("data:"):
                database.add_history(url, title)
        except Exception:
            pass
        # Inject toolbar
        _inject_toolbar()


class PythonBridge:
    """JavaScript API exposed via pywebview."""

    def navigate(self, input_str):
        global _is_home
        url = _normalize_url(input_str)
        if not url:
            return
        _is_home = False

        def _nav():
            import time
            time.sleep(0.1)
            _window.load_url(url)
        threading.Thread(target=_nav, daemon=True).start()

    def go_home(self):
        global _is_home
        _is_home = True

        def _nav():
            import time
            time.sleep(0.1)
            _window.load_html(HOME_HTML)
        threading.Thread(target=_nav, daemon=True).start()

    # ---- History ----

    def get_top_sites(self):
        return json.dumps(database.get_top_sites(), ensure_ascii=False)

    def get_history(self):
        return json.dumps(database.get_history(), ensure_ascii=False)

    def clear_history(self):
        database.clear_history()

    def delete_history_item(self, item_id):
        database.delete_history_item(int(item_id))

    # ---- Bookmarks ----

    def add_bookmark(self, url, title=""):
        database.add_bookmark(url, title)

    def get_bookmarks(self):
        return json.dumps(database.get_bookmarks(), ensure_ascii=False)

    def remove_bookmark(self, bookmark_id):
        database.remove_bookmark(int(bookmark_id))

    def is_bookmarked(self, url):
        return database.is_bookmarked(url)

    def toggle_bookmark(self):
        """Toggle bookmark for the current page."""
        try:
            url = _window.evaluate_js("location.href")
            title = _window.evaluate_js("document.title") or url
        except Exception:
            return
        if not url:
            return
        if database.is_bookmarked(url):
            conn = database.get_connection()
            conn.execute("DELETE FROM bookmarks WHERE url = ?", (url,))
            conn.commit()
            conn.close()
            _window.evaluate_js(
                "var b=document.getElementById('_brStar');if(b){b.innerHTML='&#9734;';b.style.color='#665200';}"
            )
        else:
            database.add_bookmark(url, title)
            _window.evaluate_js(
                "var b=document.getElementById('_brStar');if(b){b.innerHTML='&#9733;';b.style.color='#ffff00';}"
            )

    # ---- Panels (open on home page) ----

    def open_panel(self, name):
        """Go home and show a panel overlay."""
        global _is_home
        if name == "bookmarks":
            data = json.dumps(database.get_bookmarks(), ensure_ascii=False)
        elif name == "history":
            data = json.dumps(database.get_history(), ensure_ascii=False)
        elif name == "downloads":
            data = json.dumps(database.get_downloads(), ensure_ascii=False)
        elif name == "settings":
            data = json.dumps(database.get_settings(), ensure_ascii=False)
        else:
            return

        _is_home = True
        _window.load_html(HOME_HTML)

        # Wait a moment for the page to load, then show the panel
        def _show():
            import time
            time.sleep(0.5)
            escaped = data.replace("\\", "\\\\").replace("'", "\\'").replace("\n", "\\n")
            _window.evaluate_js(f"window._showPanel('{name}', '{escaped}')")
        threading.Thread(target=_show, daemon=True).start()

    def delete_bookmark_and_refresh(self, bookmark_id):
        database.remove_bookmark(int(bookmark_id))
        self.open_panel("bookmarks")

    def delete_history_and_refresh(self, item_id):
        database.delete_history_item(int(item_id))
        self.open_panel("history")

    def clear_history_and_refresh(self):
        database.clear_history()
        self.open_panel("history")

    # ---- Settings ----

    def get_settings(self):
        return json.dumps(database.get_settings(), ensure_ascii=False)

    def save_settings(self, data_json):
        data = json.loads(data_json)
        database.save_settings(data)

    # ---- Downloads ----

    def get_downloads(self):
        return json.dumps(database.get_downloads(), ensure_ascii=False)

    # ---- Terminal ----

    def open_terminal(self):
        """Open terminal: if no sessions, create one and go to terminal.
        If sessions exist, show session selection panel on home page."""
        global _is_home
        _term_mgr.cleanup_dead()
        sessions = _term_mgr.list_sessions()
        if len(sessions) == 0:
            # No sessions -- create one and go directly to terminal
            _term_mgr.create_session()
            _is_home = True

            def _nav():
                import time
                time.sleep(0.1)
                _window.load_html(TERMINAL_HTML)
            threading.Thread(target=_nav, daemon=True).start()
        else:
            # Sessions exist -- show selection panel on home page
            _is_home = True
            _window.load_html(HOME_HTML)

            def _show():
                import time
                data = json.dumps(sessions, ensure_ascii=False)
                escaped = data.replace("\\", "\\\\").replace("'", "\\'").replace("\n", "\\n")
                js = f"window._showTerminalPanel('{escaped}')"
                for _ in range(20):
                    time.sleep(0.3)
                    try:
                        ready = _window.evaluate_js("typeof window._showTerminalPanel === 'function'")
                        if ready:
                            _window.evaluate_js(js)
                            return
                    except Exception:
                        pass
            threading.Thread(target=_show, daemon=True).start()

    def terminal_list_sessions(self):
        _term_mgr.cleanup_dead()
        return json.dumps(_term_mgr.list_sessions(), ensure_ascii=False)

    def terminal_new_session(self, cols=120, rows=30):
        """Create a new session and navigate to terminal."""
        global _is_home
        _term_mgr.create_session(cols=int(cols), rows=int(rows))
        _is_home = True

        def _nav():
            import time
            time.sleep(0.1)
            _window.load_html(TERMINAL_HTML)
        threading.Thread(target=_nav, daemon=True).start()

    def terminal_connect_session(self, sid):
        """Connect to an existing session and navigate to terminal."""
        global _is_home
        sid = int(sid)
        if _term_mgr.connect(sid):
            _is_home = True

            def _nav():
                import time
                time.sleep(0.1)
                _window.load_html(TERMINAL_HTML)
            threading.Thread(target=_nav, daemon=True).start()

    def terminal_kill_session(self, sid):
        """Kill a session and refresh the panel."""
        _term_mgr.kill_session(int(sid))
        # Re-open terminal to refresh panel (or go home if no sessions left)
        self.open_terminal()

    def terminal_ensure_active(self, cols=120, rows=30):
        """Called by terminal HTML on init. Ensures active session is running.
        Returns the session name."""
        t = _term_mgr.active
        if t is None:
            _term_mgr.create_session(cols=int(cols), rows=int(rows))
            t = _term_mgr.active
        elif not t.alive:
            # Dead session -- kill and create a new one
            _term_mgr.kill_session(t.id)
            _term_mgr.create_session(cols=int(cols), rows=int(rows))
            t = _term_mgr.active
        else:
            t.resize(int(cols), int(rows))
        return t.name if t else "Terminal"

    def copy_to_clipboard(self, text):
        """Copy text to clipboard using Windows clip.exe."""
        try:
            import subprocess
            p = subprocess.Popen(
                ["clip.exe"],
                stdin=subprocess.PIPE,
                creationflags=0x08000000,  # CREATE_NO_WINDOW
            )
            p.communicate(input=text.encode("utf-16-le"))
        except Exception:
            pass

    def read_clipboard(self):
        """Read text from clipboard using PowerShell."""
        try:
            import subprocess
            r = subprocess.run(
                ["powershell", "-NoProfile", "-Command", "Get-Clipboard"],
                capture_output=True, text=True,
                creationflags=0x08000000,  # CREATE_NO_WINDOW
            )
            return r.stdout.rstrip("\r\n")
        except Exception:
            return ""

    def terminal_replay(self):
        """Return buffered output for reconnection replay."""
        t = _term_mgr.active
        if t:
            return t.get_replay()
        return ""

    def terminal_write(self, data):
        t = _term_mgr.active
        if t:
            t.write(data)

    def terminal_read(self):
        t = _term_mgr.active
        if t:
            return t.read_output()
        return ""

    def terminal_resize(self, cols, rows):
        t = _term_mgr.active
        if t:
            t.resize(int(cols), int(rows))


def main():
    global _window

    database.init_db()

    api = PythonBridge()

    _window = webview.create_window(
        title="WebView Browser",
        html=HOME_HTML,
        js_api=api,
        width=1200,
        height=800,
        min_size=(800, 500),
    )

    _window.events.loaded += _on_loaded

    webview.start(debug=("--debug" in sys.argv))


if __name__ == "__main__":
    main()
