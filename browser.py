"""Browser UI: home page HTML and injectable toolbar."""


def get_home_html():
    """Home page (new tab page) with search and top sites."""
    return r"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="UTF-8">
<title>新しいタブ</title>
<style>
@import url('https://fonts.googleapis.com/css2?family=Share+Tech+Mono&display=swap');
* { margin: 0; padding: 0; box-sizing: border-box; }
body {
    font-family: 'Share Tech Mono', 'Cascadia Mono', 'Consolas', monospace;
    background: #0a0a00;
    min-height: 100vh;
    display: flex;
    flex-direction: column;
    align-items: center;
    padding-top: 10vh;
    color: #ffff00;
    position: relative;
    overflow: hidden;
}
body::before {
    content: '';
    position: fixed; top: 0; left: 0; right: 0; bottom: 0;
    background: repeating-linear-gradient(
        0deg, rgba(255,255,0,0.03) 0px, rgba(255,255,0,0.03) 1px, transparent 1px, transparent 3px
    );
    pointer-events: none; z-index: 0;
}
body::after {
    content: '';
    position: fixed; top: 0; left: 0; right: 0; bottom: 0;
    background: radial-gradient(ellipse at center, transparent 50%, rgba(0,0,0,0.6) 100%);
    pointer-events: none; z-index: 0;
}
body > * { position: relative; z-index: 1; }
h1 {
    font-size: 32px; font-weight: 400; margin-bottom: 8px; color: #ffff00;
    text-shadow: 0 0 10px rgba(255,255,0,0.5), 0 0 20px rgba(255,255,0,0.2);
    letter-spacing: 4px; text-transform: uppercase;
}
.subtitle {
    font-size: 12px; color: #999900; margin-bottom: 28px; letter-spacing: 6px;
}
#search-box { width: 90%; max-width: 560px; margin-bottom: 40px; }
#search-input {
    width: 100%; height: 44px; padding: 0 16px; font-size: 15px;
    font-family: 'Share Tech Mono', 'Consolas', monospace;
    background: rgba(255,255,0,0.05); border: 1px solid #666600;
    border-radius: 2px; color: #ffff00; outline: none;
    text-shadow: 0 0 4px rgba(255,255,0,0.3);
}
#search-input::placeholder { color: #666600; }
#search-input:focus { border-color: #ffff00; background: rgba(255,255,0,0.08);
    box-shadow: 0 0 8px rgba(255,255,0,0.2); }
#top-sites {
    display: grid; grid-template-columns: repeat(4, 80px);
    gap: 16px; justify-content: center;
}
.site-card {
    display: flex; flex-direction: column; align-items: center;
    cursor: pointer; color: #cccc00; transition: transform 0.15s;
}
.site-card:hover { transform: scale(1.08); }
.site-card:hover .site-icon { border-color: #ffff00; box-shadow: 0 0 12px rgba(255,255,0,0.3); }
.site-icon {
    width: 52px; height: 52px; background: rgba(255,255,0,0.08);
    border: 1px solid #4d4d00; border-radius: 4px;
    display: flex; align-items: center; justify-content: center;
    font-size: 22px; font-weight: 600; color: #ffff00; margin-bottom: 6px;
    text-shadow: 0 0 6px rgba(255,255,0,0.4);
    transition: border-color 0.2s, box-shadow 0.2s;
}
.site-label {
    font-size: 11px; text-align: center; width: 80px; color: #999900;
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}

/* --- Panels --- */
#overlay-panel {
    position: fixed; top: 0; left: 0; right: 0; bottom: 0;
    background: #0a0a00; z-index: 9999; display: none; flex-direction: column; color: #ffff00;
}
#overlay-panel.show { display: flex; }
#panel-header {
    display: flex; align-items: center; height: 48px; padding: 0 12px;
    background: #1a1a00; border-bottom: 1px solid #333300; gap: 12px;
}
#panel-header h2 { flex: 1; font-size: 16px; font-weight: 400; color: #ffff00;
    font-family: 'Share Tech Mono', monospace; letter-spacing: 2px; }
#panel-close {
    background: none; border: none; color: #999900; font-size: 20px;
    cursor: pointer; padding: 4px 8px; border-radius: 2px;
}
#panel-close:hover { background: #333300; color: #ffff00; }
#panel-body { flex: 1; overflow-y: auto; padding: 12px; }
#panel-body::-webkit-scrollbar { width: 6px; }
#panel-body::-webkit-scrollbar-track { background: #0a0a00; }
#panel-body::-webkit-scrollbar-thumb { background: #4d4d00; border-radius: 3px; }
.panel-item {
    display: flex; align-items: center; padding: 10px 12px;
    border-bottom: 1px solid #1a1a00; cursor: pointer; border-radius: 2px;
}
.panel-item:hover { background: rgba(255,255,0,0.05); }
.panel-item-info { flex: 1; overflow: hidden; }
.panel-item-title { font-size: 14px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; color: #ffff00; }
.panel-item-url { font-size: 11px; color: #666600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.panel-item-date { font-size: 11px; color: #4d4d00; margin-left: 8px; white-space: nowrap; }
.panel-item-delete {
    margin-left: 8px; background: none; border: none; color: #666600;
    font-size: 16px; cursor: pointer; padding: 2px 6px; border-radius: 2px;
}
.panel-item-delete:hover { background: #333300; color: #ff4444; }
.panel-empty { text-align: center; color: #4d4d00; padding: 40px; font-size: 14px; }
#panel-actions { display: flex; gap: 8px; padding: 0 12px 12px; }
.panel-action-btn {
    padding: 6px 16px; background: #333300; border: 1px solid #666600; color: #ffff00;
    border-radius: 2px; cursor: pointer; font-size: 13px;
    font-family: 'Share Tech Mono', monospace;
}
.panel-action-btn:hover { background: #4d4d00; border-color: #ffff00;
    box-shadow: 0 0 6px rgba(255,255,0,0.2); }
.panel-action-btn.danger { background: #3a0000; border-color: #880000; color: #ff4444; }
.panel-action-btn.danger:hover { background: #550000; border-color: #ff4444; }
.settings-group { margin-bottom: 20px; }
.settings-group h3 { font-size: 14px; color: #999900; margin-bottom: 8px; }
.settings-row {
    display: flex; align-items: center; justify-content: space-between;
    padding: 10px 0; border-bottom: 1px solid #1a1a00;
}
.settings-row label { font-size: 14px; color: #cccc00; }
.settings-row input[type="text"], .settings-row select {
    width: 200px; padding: 4px 8px; background: #1a1a00;
    border: 1px solid #4d4d00; border-radius: 2px; color: #ffff00; font-size: 13px;
    font-family: 'Share Tech Mono', monospace;
}
</style>
</head>
<body>

<h1>WebView Browser</h1>
<div class="subtitle">RETRO TERMINAL EDITION</div>
<div id="search-box">
    <input type="text" id="search-input" placeholder="> URLを入力 または 検索..." autofocus>
</div>
<div id="top-sites"></div>

<div style="margin-top:32px;">
    <button onclick="if(window.pywebview)setTimeout(function(){pywebview.api.open_terminal()},0)"
        style="padding:10px 24px;background:rgba(255,255,0,0.08);border:1px solid #666600;color:#ffff00;
        font-family:'Share Tech Mono','Consolas',monospace;font-size:14px;border-radius:2px;
        cursor:pointer;letter-spacing:2px;text-shadow:0 0 6px rgba(255,255,0,0.3);
        transition:all 0.2s;"
        onmouseover="this.style.borderColor='#ffff00';this.style.boxShadow='0 0 12px rgba(255,255,0,0.3)'"
        onmouseout="this.style.borderColor='#666600';this.style.boxShadow='none'"
        >&gt;_ TERMINAL</button>
</div>

<!-- Overlay Panel (used on home page) -->
<div id="overlay-panel">
    <div id="panel-header">
        <button id="panel-close" onclick="closePanel()">&#10005;</button>
        <h2 id="panel-title"></h2>
    </div>
    <div id="panel-body"></div>
    <div id="panel-actions"></div>
</div>

<script>
// --- Search ---
document.getElementById('search-input').addEventListener('keydown', function(e) {
    if (e.key === 'Enter') {
        var val = this.value.trim();
        if (val && window.pywebview) {
            pywebview.api.navigate(val);
        }
    }
});

// --- Top Sites ---
function getColorForLetter(letter) {
    var colors = ['#999900','#808000','#999900','#cccc00','#666600','#aaaa00','#888800','#999900','#777700','#666600'];
    return colors[letter.charCodeAt(0) % colors.length];
}
function renderTopSites(sites) {
    var c = document.getElementById('top-sites');
    c.innerHTML = '';
    sites.forEach(function(s) {
        var letter = '?';
        try { letter = new URL(s.url).hostname.replace('www.','').charAt(0).toUpperCase(); } catch(e){}
        var card = document.createElement('div');
        card.className = 'site-card';
        card.onclick = function() { pywebview.api.navigate(s.url); };
        card.innerHTML = '<div class="site-icon" style="background:'+getColorForLetter(letter)+'">'+letter+'</div>'
            + '<div class="site-label" title="'+(s.title||s.url)+'">'+(s.title||s.url)+'</div>';
        c.appendChild(card);
    });
}
function loadTopSites() {
    if (window.pywebview) {
        pywebview.api.get_top_sites().then(function(json) {
            var sites = JSON.parse(json);
            if (sites.length > 0) renderTopSites(sites);
        });
    }
}

// --- Panels (called from toolbar menu via pywebview.api.open_panel) ---
function escapeHtml(s) {
    var d = document.createElement('div'); d.textContent = s; return d.innerHTML;
}
function escapeAttr(s) {
    return String(s).replace(/&/g,'&amp;').replace(/'/g,'&#39;').replace(/"/g,'&quot;');
}
function formatDate(iso) {
    if (!iso) return '';
    var d = new Date(iso);
    return d.toLocaleDateString('ja-JP') + ' ' + d.toLocaleTimeString('ja-JP',{hour:'2-digit',minute:'2-digit'});
}

window._showPanel = function(name, dataJson) {
    var panel = document.getElementById('overlay-panel');
    var title = document.getElementById('panel-title');
    var body = document.getElementById('panel-body');
    var actions = document.getElementById('panel-actions');
    actions.innerHTML = '';
    var data = JSON.parse(dataJson);

    if (name === 'bookmarks') {
        title.textContent = 'ブックマーク';
        if (data.length === 0) {
            body.innerHTML = '<div class="panel-empty">ブックマークはありません</div>';
        } else {
            body.innerHTML = data.map(function(b) {
                return '<div class="panel-item" onclick="pywebview.api.navigate(\''+escapeAttr(b.url)+'\')">'
                    + '<div class="panel-item-info"><div class="panel-item-title">'+escapeHtml(b.title||b.url)+'</div>'
                    + '<div class="panel-item-url">'+escapeHtml(b.url)+'</div></div>'
                    + '<button class="panel-item-delete" onclick="event.stopPropagation();setTimeout(function(){pywebview.api.delete_bookmark_and_refresh('+b.id+')},0)" title="削除">&#10005;</button></div>';
            }).join('');
        }
    } else if (name === 'history') {
        title.textContent = '閲覧履歴';
        if (data.length === 0) {
            body.innerHTML = '<div class="panel-empty">履歴はありません</div>';
        } else {
            body.innerHTML = data.map(function(h) {
                return '<div class="panel-item" onclick="pywebview.api.navigate(\''+escapeAttr(h.url)+'\')">'
                    + '<div class="panel-item-info"><div class="panel-item-title">'+escapeHtml(h.title||h.url)+'</div>'
                    + '<div class="panel-item-url">'+escapeHtml(h.url)+'</div></div>'
                    + '<span class="panel-item-date">'+formatDate(h.last_visited)+'</span>'
                    + '<button class="panel-item-delete" onclick="event.stopPropagation();setTimeout(function(){pywebview.api.delete_history_and_refresh('+h.id+')},0)" title="削除">&#10005;</button></div>';
            }).join('');
        }
        actions.innerHTML = '<button class="panel-action-btn danger" onclick="setTimeout(function(){pywebview.api.clear_history_and_refresh()},0)">履歴をすべて削除</button>';
    } else if (name === 'downloads') {
        title.textContent = 'ダウンロード';
        if (data.length === 0) {
            body.innerHTML = '<div class="panel-empty">ダウンロード履歴はありません</div>';
        } else {
            body.innerHTML = data.map(function(d) {
                return '<div class="panel-item"><div class="panel-item-info">'
                    + '<div class="panel-item-title">'+escapeHtml(d.filename||d.url)+'</div>'
                    + '<div class="panel-item-url">'+escapeHtml(d.status)+' - '+formatDate(d.created_at)+'</div></div></div>';
            }).join('');
        }
    } else if (name === 'settings') {
        title.textContent = '設定';
        var homepage = data.homepage || 'newtab';
        var searchEngine = data.search_engine || 'google';
        body.innerHTML = '<div class="settings-group"><h3>一般</h3>'
            + '<div class="settings-row"><label>ホームページ</label>'
            + '<input type="text" id="setting-homepage" value="'+escapeAttr(homepage)+'" placeholder="newtab or URL"></div>'
            + '<div class="settings-row"><label>検索エンジン</label>'
            + '<select id="setting-search-engine">'
            + '<option value="google"'+(searchEngine==='google'?' selected':'')+'>Google</option>'
            + '<option value="bing"'+(searchEngine==='bing'?' selected':'')+'>Bing</option>'
            + '<option value="duckduckgo"'+(searchEngine==='duckduckgo'?' selected':'')+'>DuckDuckGo</option>'
            + '</select></div></div>';
        actions.innerHTML = '<button class="panel-action-btn" onclick="var h=document.getElementById(\'setting-homepage\').value;var s=document.getElementById(\'setting-search-engine\').value;pywebview.api.save_settings(JSON.stringify({homepage:h,search_engine:s}));closePanel();">保存</button>';
    }
    panel.classList.add('show');
};

function closePanel() {
    document.getElementById('overlay-panel').classList.remove('show');
}

window._showTerminalPanel = function(dataJson) {
    var panel = document.getElementById('overlay-panel');
    var title = document.getElementById('panel-title');
    var body = document.getElementById('panel-body');
    var actions = document.getElementById('panel-actions');
    actions.innerHTML = '';
    title.textContent = 'ターミナルセッション';
    var sessions = JSON.parse(dataJson);

    if (sessions.length === 0) {
        body.innerHTML = '<div class="panel-empty">セッションはありません</div>';
    } else {
        body.innerHTML = sessions.map(function(s) {
            var status = s.alive
                ? '<span style="color:#ffff00;font-size:12px;">● 実行中</span>'
                : '<span style="color:#4d4d00;font-size:12px;">○ 停止</span>';
            return '<div class="panel-item" style="cursor:default;">'
                + '<div class="panel-item-info">'
                + '<div class="panel-item-title">' + escapeHtml(s.name) + '</div>'
                + '<div class="panel-item-url">' + status + '</div>'
                + '</div>'
                + (s.alive ? '<button class="panel-action-btn" style="margin-left:8px;padding:4px 12px;font-size:12px;" onclick="setTimeout(function(){pywebview.api.terminal_connect_session(' + s.id + ')},0)">接続</button>' : '')
                + '<button class="panel-item-delete" onclick="setTimeout(function(){pywebview.api.terminal_kill_session(' + s.id + ')},0)" title="終了">&#10005;</button>'
                + '</div>';
        }).join('');
    }

    actions.innerHTML = '<button class="panel-action-btn" onclick="setTimeout(function(){pywebview.api.terminal_new_session()},0)">+ 新しいセッション</button>';
    panel.classList.add('show');
};

// --- Init ---
function _init() { loadTopSites(); }
if (window.pywebview) { _init(); }
else { window.addEventListener('pywebviewready', _init); }
</script>
</body>
</html>"""


def get_toolbar_js():
    """JavaScript to inject a floating toolbar into any page."""
    return r"""
(function() {
    if (document.getElementById('_brtoolbar')) return;

    var bar = document.createElement('div');
    bar.id = '_brtoolbar';
    bar.style.cssText = 'position:fixed;top:0;left:0;right:0;height:40px;background:#0a0a00;display:flex;align-items:center;padding:0 8px;gap:4px;z-index:2147483647;font-family:Share Tech Mono,Consolas,monospace;border-bottom:1px solid #333300;';

    var btnStyle = 'width:32px;height:32px;display:flex;align-items:center;justify-content:center;background:none;border:none;color:#999900;font-size:16px;cursor:pointer;border-radius:2px;';

    bar.innerHTML = ''
        + '<button id="_brBack" style="'+btnStyle+'" title="戻る">&#9664;</button>'
        + '<button id="_brFwd" style="'+btnStyle+'" title="進む">&#9654;</button>'
        + '<button id="_brReload" style="'+btnStyle+'" title="再読み込み">&#8635;</button>'
        + '<input id="_brUrl" style="flex:1;height:28px;padding:0 12px;background:rgba(255,255,0,0.05);border:1px solid #333300;border-radius:2px;color:#ffff00;font-size:13px;outline:none;font-family:Share Tech Mono,Consolas,monospace;" value="'+location.href+'">'
        + '<button id="_brStar" style="'+btnStyle+';color:#999900;" title="ブックマーク">&#9734;</button>'
        + '<button id="_brHome" style="'+btnStyle+'" title="ホーム">&#8962;</button>'
        + '<button id="_brMenu" style="'+btnStyle+';position:relative;" title="メニュー">&#8942;</button>'
        + '<div id="_brDropdown" style="display:none;position:fixed;top:40px;right:8px;background:#0a0a00;border:1px solid #333300;border-radius:2px;min-width:180px;padding:4px 0;z-index:2147483647;box-shadow:0 4px 12px rgba(0,0,0,0.8);">'
        + '<div class="_brmi" data-action="bookmarks" style="display:flex;align-items:center;gap:10px;padding:10px 16px;cursor:pointer;font-size:13px;color:#cccc00;">&#9734; ブックマーク</div>'
        + '<div class="_brmi" data-action="history" style="display:flex;align-items:center;gap:10px;padding:10px 16px;cursor:pointer;font-size:13px;color:#cccc00;">&#128340; 閲覧履歴</div>'
        + '<div class="_brmi" data-action="downloads" style="display:flex;align-items:center;gap:10px;padding:10px 16px;cursor:pointer;font-size:13px;color:#cccc00;">&#8615; ダウンロード</div>'
        + '<div class="_brmi" data-action="settings" style="display:flex;align-items:center;gap:10px;padding:10px 16px;cursor:pointer;font-size:13px;color:#cccc00;">&#9881; 設定</div>'
        + '<div style="border-top:1px solid #333300;margin:4px 0;"></div>'
        + '<div class="_brmi" data-action="terminal" style="display:flex;align-items:center;gap:10px;padding:10px 16px;cursor:pointer;font-size:13px;color:#ffff00;text-shadow:0 0 6px rgba(255,255,0,0.4);">&gt;_ TERMINAL</div>'
        + '</div>';

    document.documentElement.appendChild(bar);

    // Push page content down
    document.body.style.marginTop = '40px';

    // Events
    document.getElementById('_brBack').onclick = function() { history.back(); };
    document.getElementById('_brFwd').onclick = function() { history.forward(); };
    document.getElementById('_brReload').onclick = function() { location.reload(); };
    document.getElementById('_brHome').onclick = function() { setTimeout(function(){pywebview.api.go_home()},0); };

    document.getElementById('_brUrl').addEventListener('keydown', function(e) {
        if (e.key === 'Enter') { pywebview.api.navigate(this.value); }
    });

    document.getElementById('_brStar').onclick = function() { pywebview.api.toggle_bookmark(); };
    // Update star on load
    if (window.pywebview) {
        pywebview.api.is_bookmarked(location.href).then(function(v) {
            var btn = document.getElementById('_brStar');
            if (btn) { btn.innerHTML = v ? '&#9733;' : '&#9734;'; btn.style.color = v ? '#ffff00' : '#666600'; }
        });
    }

    var dd = document.getElementById('_brDropdown');
    document.getElementById('_brMenu').onclick = function(e) {
        e.stopPropagation();
        dd.style.display = dd.style.display === 'none' ? 'block' : 'none';
    };
    document.addEventListener('click', function() { dd.style.display = 'none'; });
    dd.querySelectorAll('._brmi').forEach(function(el) {
        el.onmouseenter = function() { this.style.background = 'rgba(255,255,0,0.1)'; };
        el.onmouseleave = function() { this.style.background = 'none'; };
        el.onclick = function(e) {
            e.stopPropagation();
            dd.style.display = 'none';
            var action = this.getAttribute('data-action');
            if (action === 'terminal') { setTimeout(function(){pywebview.api.open_terminal()},0); }
            else { setTimeout(function(){pywebview.api.open_panel(action)},0); }
        };
    });
})();
"""
