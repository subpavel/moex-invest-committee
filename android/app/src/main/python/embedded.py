"""Embedded Android entry point. Uses identical web committee and APIs."""
from collections import deque
import hmac
import json
from http.cookies import SimpleCookie, CookieError
from http.server import ThreadingHTTPServer
import ipaddress
from pathlib import Path
import re
import threading
from urllib.parse import urlsplit
import server
from committee import LocalModel
from decisions import Journal

_LOCK = threading.RLock()
_httpd = None
_model = None
_notifications_enabled = False
_notifications = deque(maxlen=8)

def set_notifications(enabled):
    global _notifications_enabled
    with _LOCK:
        _notifications_enabled = bool(enabled)
        _notifications.clear()

def take_notification():
    with _LOCK:
        return json.dumps(_notifications.popleft()) if _notifications else ""

def configure_model(base_url, model_name, api_key):
    """Update an explicit local model configuration; key stays only in memory."""
    global _model
    base_url, model_name = str(base_url).strip(), str(model_name).strip()
    if not base_url and not model_name:
        with _LOCK:
            _model = None
        return
    try:
        parts = urlsplit(base_url)
        if (parts.scheme not in ("http", "https") or not parts.hostname
                or parts.username or parts.password or parts.query or parts.fragment):
            raise ValueError()
        if parts.port is not None and not 1 <= parts.port <= 65535:
            raise ValueError()
        if parts.hostname != "localhost":
            address = ipaddress.ip_address(parts.hostname)
            private_networks = tuple(ipaddress.ip_network(cidr) for cidr in (
                "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "127.0.0.0/8",
                "fc00::/7", "::1/128"))
            if not any(address in network for network in private_networks):
                raise ValueError()
        if not model_name or len(model_name) > 200 or len(str(api_key)) > 4096:
            raise ValueError()
        if any(c in str(api_key) for c in ("\r", "\n")):
            raise ValueError()
        model = LocalModel(base_url, model_name, str(api_key))
    except (ValueError, TypeError):
        raise ValueError("Укажи локальный IP/localhost, порт, имя загруженной модели и адрес /v1.") from None
    with _LOCK:
        _model = model

def _current_model():
    with _LOCK:
        return _model

class EmbeddedHandler(server.Handler):
    def reply_json(self, code, obj):
        # Summaries only: never ticker, prices, token, portfolio or report content.
        if self.path == "/api/evaluate" and code == 200 and isinstance(obj, dict):
            reviews = obj.get("signal_reviews") or []
            if reviews:
                with _LOCK:
                    if _notifications_enabled:
                        _notifications.append({
                            "count": len(reviews),
                            "ready": sum(r.get("risk_plan", {}).get("status") == "ready" for r in reviews),
                            "demo": bool(obj.get("demo_model") or
                                         "SYNTHETIC" in obj.get("snapshot", {}).get("source", ""))
                        })
        return super().reply_json(code, obj)

    def trusted(self):
        if not super().trusted():
            return False
        # Loopback is shared across Android apps; require our WebView's random session cookie.
        try:
            cookies = SimpleCookie(self.headers.get("Cookie", ""))
            received = cookies.get("committee_session")
            return received is not None and hmac.compare_digest(
                received.value, self.server.session_secret
            )
        except (CookieError, TypeError):
            return False

def start(data_dir, session_secret):
    """Bind random loopback port and return it only after successful bind."""
    global _httpd
    data_dir = Path(str(data_dir))
    if not re.fullmatch(r"[a-f0-9]{64}", str(session_secret)):
        raise ValueError("Invalid app session")
    with _LOCK:
        if _httpd is not None:
            _httpd.session_secret = str(session_secret)
            return _httpd.server_port
        data_dir.mkdir(parents=True, exist_ok=True)
        server.JOURNAL = Journal(data_dir / "decisions.sqlite3")
        server.model_from_env = _current_model
        if not server.HTML.is_file():
            raise RuntimeError("Bundled UI missing")
        if not server.HTML.with_name("sw.js").is_file():
            raise RuntimeError("Bundled notification script missing")
        _httpd = ThreadingHTTPServer(("127.0.0.1", 0), EmbeddedHandler)
        _httpd.session_secret = str(session_secret)
        threading.Thread(target=_httpd.serve_forever,
                         name="committee-loopback", daemon=True).start()
        return _httpd.server_port

def _stop_for_tests():
    global _httpd, _model
    with _LOCK:
        if _httpd is not None:
            _httpd.shutdown()
            _httpd.server_close()
            _httpd = None
        _model = None
