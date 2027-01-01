import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from broker import accounts, portfolio
from risk import risk_plan
from decisions import Journal

CANDIDATE={"reference_close":100,"invalidation_reference":95,"strategy_id":"breakout20","signal_date":"2000-01-01","synthetic":True}
class RiskTests(unittest.TestCase):
    def test_default_risk_and_rounding(self):
        plan=risk_plan(CANDIDATE,{"capital_rub":100000,"cash_limit_rub":50000,"buffer_bps":0},10)
        self.assertEqual(plan["risk_pct"],.5)
        self.assertEqual(plan["risk_budget_rub"],500)
        self.assertEqual(plan["lots"],10)
        self.assertEqual(plan["shares"],100)
        self.assertEqual(plan["estimated_loss_with_buffer_rub"],500)
    def test_cash_limit_and_stop(self):
        self.assertEqual(risk_plan(CANDIDATE,{"capital_rub":100000,"cash_limit_rub":1500},10)["lots"],1)
        self.assertEqual(risk_plan({**CANDIDATE,"invalidation_reference":100},{"capital_rub":100000,"cash_limit_rub":1500},10)["status"],"unavailable")
    def test_no_size_and_currency(self):
        self.assertEqual(risk_plan(CANDIDATE,{"capital_rub":100000,"cash_limit_rub":50},10)["status"],"no_size")
        self.assertEqual(risk_plan(CANDIDATE,{},10,"USD")["status"],"unavailable")
    def test_validation(self):
        with self.assertRaises(ValueError):risk_plan(CANDIDATE,{"risk_pct":float("nan")})
        with self.assertRaises(ValueError):risk_plan(CANDIDATE,{"capital_rub":100,"cash_limit_rub":200},1)
class BrokerTests(unittest.TestCase):
    def test_read_only_sandbox_calls(self):
        with patch("broker.request_json",side_effect=[{"accounts":[{"id":"test1","name":"Demo"}]}, {"totalAmountPortfolio":{"currency":"rub","units":"10000","nano":100000000},"positions":[]}]) as call:
            result=accounts("sandbox","test-token")
            out=portfolio("sandbox","test-token",result["accounts"][0]["id"])
        self.assertEqual(out["portfolio_value_rub"],10000.1)
        self.assertNotIn("test-token",json.dumps(out))
        urls=[c.args[0] for c in call.call_args_list]
        self.assertTrue(all(u.startswith("https://sandbox-invest-public-api.tbank.ru/rest/") for u in urls))
        self.assertTrue(urls[0].endswith("SandboxService/GetSandboxAccounts"))
        self.assertTrue(urls[1].endswith("SandboxService/GetSandboxPortfolio"))
    def test_real_read_methods(self):
        with patch("broker.request_json",return_value={"accounts":[]}) as call:
            accounts("real","read-only")
        self.assertTrue(call.call_args.args[0].endswith("UsersService/GetAccounts"))
        with patch("broker.request_json",return_value={"totalAmountPortfolio":{"currency":"RUB","units":"12"},"positions":[]}) as call:
            portfolio("real","read-only","abc")
        self.assertTrue(call.call_args.args[0].endswith("OperationsService/GetPortfolio"))
    def test_reject_bad_mode_and_token(self):
        with patch("broker.request_json") as net:
            with self.assertRaises(ValueError):accounts("https://evil.example","secret")
            with self.assertRaises(ValueError):accounts("sandbox","secret\nattack")
        net.assert_not_called()
class JournalTests(unittest.TestCase):
    def test_idea_only_accept_once(self):
        with TemporaryDirectory() as d:
            journal=Journal(Path(d)/"decision.sqlite3")
            review={"candidate":CANDIDATE,"risk_plan":{"status":"ready","risk_pct":.5}}
            pid=journal.register(review,"SBER")
            self.assertTrue(journal.decide(pid,"accept")["saved"])
            self.assertTrue(journal.decide(pid,"accept")["saved"])
            with self.assertRaises(ValueError):journal.decide(pid,"reject")
    def test_reject_without_risk_allowed(self):
        with TemporaryDirectory() as d:
            journal=Journal(Path(d)/"decision.sqlite3")
            pid=journal.register({"candidate":CANDIDATE,"risk_plan":{"status":"unavailable"}},"SBER")
            with self.assertRaises(ValueError):journal.decide(pid,"accept")
            self.assertTrue(journal.decide(pid,"reject")["saved"])
if __name__=="__main__":unittest.main()
