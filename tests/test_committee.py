import json
import threading
import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from decisions import Journal
from unittest.mock import patch
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from committee import ASSETS, evaluate, swing_snapshot, portfolio_snapshot, LocalModel
from server import Handler

class FakeModel:
    def __init__(self): self.calls = []
    def ask(self, system, prompt):
        self.calls.append((system, prompt))
        return f"Report {len(self.calls)}"

class CommitteeTests(unittest.TestCase):
    def test_portfolio(self):
        snap = portfolio_snapshot({ASSETS[0]:60, "Золото":40})
        self.assertEqual(snap["largest_class_pct"],60)
        self.assertEqual(snap["concentration_hhi"],.52)
    def test_bond_rating_buckets(self):
        weights = {"Корпоративные A и выше, фиксированный купон": 40, "ВДО, плавающий купон": 10, "Золото": 50}
        self.assertEqual(portfolio_snapshot(weights)["weights_pct"], weights)
        self.assertIn("ВДО", portfolio_snapshot(weights)["limitations"])
        self.assertIn("Корпоративные A и выше, плавающий купон", ASSETS)
        self.assertIn("ВДО, фиксированный купон", ASSETS)
    def test_bad_weights(self):
        for weights in ({ASSETS[0]:99}, {ASSETS[0]:float("nan")}, {"bad":100}, {ASSETS[0]:True}):
            with self.subTest(weights=weights), self.assertRaises(ValueError):
                portfolio_snapshot(weights)
    def test_independent_and_judge(self):
        model=FakeModel()
        result=evaluate({"mode":"portfolio","question":"risk","weights":{ASSETS[0]:100}},model)
        self.assertEqual([x["role"] for x in result["reports"]],["Graham","Buffett","Dalio","Marks","Templeton","Keynes","Raschke"])
        self.assertEqual(len(model.calls),8)
        self.assertEqual(model.calls[0][1],model.calls[1][1])
        self.assertIn("Report 3",model.calls[-1][1])
    def test_swing_demo(self):
        result=evaluate({"mode":"swing","ticker":"SBER","question":"trend"})
        self.assertTrue(result["demo_model"])
        self.assertIn("SYNTHETIC",result["snapshot"]["source"])
        self.assertEqual([x["role"] for x in result["signal_reviews"][0]["reports"]],["Livermore","Wyckoff","Soros","Darvas","Raschke","ONeil","Seykota"])
    def test_iss_requires_permission(self):
        with patch("committee.request_json") as net, self.assertRaises(ValueError):
            swing_snapshot("SBER","iss","secret",False)
        net.assert_not_called()
    def test_iss_secret_never_reaches_llm(self):
        rows={"candles":{"columns":["begin","open","high","low","close","volume"],"data":[["2026-01-01",10,10,10,10,100],["2026-01-02",11,11,11,11,200]]}}
        model=FakeModel()
        with patch("committee.request_json",return_value=rows) as net:
            result=evaluate({"mode":"swing","ticker":"SBER","question":"trend","source":"iss","certificate":"secret-test","permitted":True},model)
        self.assertIn("https://iss.moex.com/",net.call_args.args[0])
        self.assertEqual(net.call_args.kwargs["headers"]["Cookie"],"MicexPassportCert=secret-test")
        self.assertNotIn("secret-test",json.dumps(result))
        self.assertNotIn("secret-test",json.dumps(model.calls))
        self.assertEqual(result["snapshot"]["volume_ratio"],2)
    def test_openai_protocol(self):
        requests = []
        class Stub(BaseHTTPRequestHandler):
            def log_message(self, *_): pass
            def do_POST(self):
                payload=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                requests.append((self.path, self.headers.get("Authorization"), payload))
                body=json.dumps({"choices":[{"message":{"content":"stub answer"}}]}).encode()
                self.send_response(200); self.send_header("Content-Length",str(len(body))); self.end_headers(); self.wfile.write(body)
        with ThreadingHTTPServer(("127.0.0.1",0),Stub) as srv:
            t=threading.Thread(target=srv.serve_forever,daemon=True);t.start()
            try:
                local=LocalModel(f"http://127.0.0.1:{srv.server_port}/v1","test","test-api-key")
                result=evaluate({"mode":"swing","ticker":"SBER","question":"trend"},local)
                self.assertEqual(len(requests),8)
                self.assertTrue(all(path=="/v1/chat/completions" and auth=="Bearer test-api-key" for path,auth,_ in requests))
                self.assertNotIn("test-api-key",json.dumps(result))
            finally:
                srv.shutdown();t.join()
    def test_invalid_ticker(self):
        with self.assertRaises(ValueError): swing_snapshot("../bad","demo")

class WebTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True);cls.thread.start()
        cls.base=f"http://127.0.0.1:{cls.server.server_port}"
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown();cls.server.server_close();cls.thread.join()
    def test_ui(self):
        with urlopen(self.base+"/") as response:
            self.assertIn("MOEX Invest Committee",response.read().decode())
            self.assertEqual(response.headers["Cache-Control"],"no-store")
    def test_notification_worker_served(self):
        with urlopen(self.base+"/sw.js") as response:
            self.assertIn("javascript",response.headers["Content-Type"])
            self.assertIn("notificationclick",response.read().decode())
    def test_api(self):
        data=json.dumps({"mode":"swing","ticker":"SBER","question":"trend"}).encode()
        with patch("server.model_from_env",return_value=None):
            with urlopen(Request(self.base+"/api/evaluate",data=data,headers={"Content-Type":"application/json"})) as response:
                self.assertEqual(len(json.load(response)["signal_reviews"][0]["reports"]),7)
    def test_decision_endpoint_no_order(self):
        def post(path,payload):
            data=json.dumps(payload).encode()
            with urlopen(Request(self.base+path,data=data,headers={"Content-Type":"application/json"})) as response:
                return json.load(response)
        with TemporaryDirectory() as d, patch("server.JOURNAL",Journal(Path(d)/"journal.sqlite3")), patch("server.model_from_env",return_value=None):
            data=post("/api/evaluate",{"mode":"swing","ticker":"SBER","question":"demo",
                "risk":{"capital_rub":100000,"cash_limit_rub":20000}})
            p=data["signal_reviews"][0]
            self.assertEqual(p["risk_plan"]["status"],"ready")
            result=post("/api/decision",{"proposal_id":p["proposal_id"],"decision":"accept"})
            self.assertTrue(result["saved"])
            self.assertEqual(result["decision"],"accept")
            with patch("server.accounts",return_value={"accounts":[{"id":"demo"}]}) as fn:
                account_result=post("/api/broker/accounts",{"mode":"sandbox","token":"dummy"})
                self.assertEqual(account_result["accounts"][0]["id"],"demo")
                fn.assert_called_once_with("sandbox","dummy")
    def test_reject_cross_origin(self):
        with self.assertRaises(HTTPError) as result:
            urlopen(Request(self.base+"/api/evaluate",data=b"{}",headers={"Origin":"https://evil.example","Content-Type":"application/json"}))
        self.assertEqual(result.exception.code,403)
if __name__=="__main__":unittest.main()
