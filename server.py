"""Loopback-only local web app. Run: python server.py"""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from committee import ASSETS, evaluate, model_from_env
from macro import MANUAL_SOURCES, collect_macro
from broker import accounts, portfolio, find_instruments, UNIVERSES
from decisions import Journal
JOURNAL = Journal()

PORT = 8765
HTML = Path(__file__).with_name("index.html")

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        # No request logs: inputs may contain private financial information.
        pass
    def respond(self, code, body, content_type="application/json; charset=utf-8"):
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; worker-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(body)
    def reply_json(self, code, obj):
        self.respond(code, json.dumps(obj, ensure_ascii=False).encode())
    def trusted(self):
        port = self.server.server_port
        permitted = {f"127.0.0.1:{port}", f"localhost:{port}"}
        return self.headers.get("Host") in permitted and self.headers.get("Origin") in ({None} | {"http://" + h for h in permitted})
    def do_GET(self):
        if not self.trusted():
            return self.reply_json(403, {"error":"Forbidden"})
        if self.path == "/":
            return self.respond(200, HTML.read_bytes(), "text/html; charset=utf-8")
        if self.path == "/sw.js":
            return self.respond(200, HTML.with_name("sw.js").read_bytes(), "text/javascript; charset=utf-8")
        if self.path == "/api/config":
            return self.reply_json(200, {"assets":ASSETS,"macro_sources":MANUAL_SOURCES,"universes":UNIVERSES})
        if self.path == "/api/macro":
            return self.reply_json(200, collect_macro())
        return self.reply_json(404, {"error":"Not found"})
    def do_POST(self):
        if not self.trusted():
            return self.reply_json(403, {"error":"Forbidden"})
        if self.path not in ("/api/evaluate","/api/broker/accounts","/api/broker/portfolio","/api/broker/find","/api/decision"):
            return self.reply_json(404, {"error":"Not found"})
        if self.headers.get_content_type() != "application/json":
            return self.reply_json(415, {"error":"JSON required"})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 1 <= length <= 32000:
                raise ValueError("Недопустимый размер запроса")
            payload = json.loads(self.rfile.read(length))
            if not isinstance(payload,dict):raise ValueError("JSON object required")
            if self.path=="/api/broker/find":
                return self.reply_json(200,find_instruments(payload.get("mode"),payload.get("token"),payload.get("query")))
            if self.path=="/api/broker/accounts":
                return self.reply_json(200,accounts(payload.get("mode"),payload.get("token")))
            if self.path=="/api/broker/portfolio":
                return self.reply_json(200,portfolio(payload.get("mode"),payload.get("token"),payload.get("account_id")))
            if self.path=="/api/decision":
                return self.reply_json(200,JOURNAL.decide(payload.get("proposal_id"),payload.get("decision")))
            result=evaluate(payload,model_from_env())
            for review in result["signal_reviews"]:
                review["proposal_id"]=JOURNAL.register(review,result["snapshot"].get("ticker"))
            return self.reply_json(200,result)
        except (ValueError, UnicodeError) as exc:
            # JSON parsing exceptions can include input text; never echo it.
            message = "Некорректный JSON" if isinstance(exc, (json.JSONDecodeError, UnicodeError)) else str(exc)
            return self.reply_json(400, {"error":message})
        except Exception:
            return self.reply_json(500, {"error":"Ошибка обработки; данные не сохранены"})

if __name__ == "__main__":
    print(f"MOEX Invest Committee: http://127.0.0.1:{PORT}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
