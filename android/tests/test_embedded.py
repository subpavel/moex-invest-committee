"""Desktop smoke tests exercising the exact embedded entry point via HTTP."""
import json
from pathlib import Path
import tempfile
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen
import embedded
import server

class EmbeddedTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.original_model = server.model_from_env
        self.original_journal = server.JOURNAL
        self.secret = "a" * 64
        self.port = embedded.start(self.temp.name, self.secret)
        self.root = f"http://127.0.0.1:{self.port}"

    def tearDown(self):
        embedded.set_notifications(False)
        embedded._stop_for_tests()
        server.JOURNAL = self.original_journal
        server.model_from_env = self.original_model
        self.temp.cleanup()

    def request(self, path, body=None, cookie=True, origin=None):
        headers = {}
        if cookie:
            headers["Cookie"] = "committee_session=" + self.secret
        if origin:
            headers["Origin"] = origin
        data = None
        if body is not None:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        with urlopen(Request(self.root + path, data=data, headers=headers), timeout=5) as response:
            raw = response.read()
            return json.loads(raw) if response.headers.get_content_type() == "application/json" else raw

    def test_ui_auth_demo_and_private_journal(self):
        self.assertIn(b"MOEX Invest Committee", self.request("/"))
        self.assertGreater(len(self.request("/api/config")["assets"]), 5)
        for kwargs in ({"cookie": False}, {"origin": "http://evil.example"}):
            with self.assertRaises(HTTPError) as err:
                self.request("/api/config", **kwargs)
            self.assertEqual(err.exception.code, 403)
        embedded.set_notifications(True)
        out = self.request("/api/evaluate", {
            "mode": "swing", "source": "demo", "ticker": "SBER",
            "question": "Проверка", "risk": {"capital_rub": 100000, "cash_limit_rub": 20000}
        })
        self.assertTrue(out["demo_model"])
        self.assertTrue(out["signal_reviews"])
        notice = json.loads(embedded.take_notification())
        self.assertEqual(set(notice), {"count", "ready", "demo"})
        self.assertTrue(notice["demo"])
        self.assertEqual(embedded.take_notification(), "")
        idea = out["signal_reviews"][0]
        self.assertTrue(self.request("/api/decision", {"proposal_id": idea["proposal_id"], "decision": "accept"})["saved"])
        self.assertTrue((Path(self.temp.name) / "decisions.sqlite3").is_file())
        self.assertNotIn(self.secret, json.dumps(out))

    def test_model_endpoint_scope(self):
        embedded.configure_model("http://192.168.1.5:8080/v1", "model", "secret")
        self.assertEqual(embedded._current_model().base, "http://192.168.1.5:8080/v1")
        for host in ("https://example.com/v1", "http://8.8.8.8/v1", "http://192.168.1.5@evil.example/v1"):
            with self.assertRaises(ValueError):
                embedded.configure_model(host, "model", "secret")
        embedded.configure_model("", "", "")
        self.assertIsNone(embedded._current_model())

if __name__ == "__main__":
    unittest.main()
