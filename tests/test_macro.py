import json
import unittest
from unittest.mock import patch
from macro import collect_macro, parse_press, parse_curve, parse_fx, parse_rss, parse_survey, manual_macro, PRESS, CURVE, FX, RSS, SURVEY
from committee import ASSETS, evaluate

PRESS_HTML = """<html><h1>Решение ЦБ</h1><p>Совет директоров Банка России 5 июня 2025 года принял решение сохранить ключевую ставку на уровне 20,00% годовых.</p><p>Банк России будет оценивать риски.</p><p>Следующее заседание Совета директоров — 1 июля 2025 года.</p></html>""".encode()
CURVE_HTML = ("<table><tr><td>01.06.2025</td>"+"".join("<td>15,61</td>" for _ in range(12))+"</tr><tr><td>02.06.2025</td>"+"".join("<td>16,10</td>" for _ in range(12))+"</tr></table>").encode()
FX_XML = b'<ValCurs Date="02.06.2025"><Valute><CharCode>CNY</CharCode><Nominal>10</Nominal><Value>120,0</Value></Valute></ValCurs>'
RSS_XML = '<rss><channel><item><title>Решение по ключевой ставке</title><link>https://www.cbr.ru/test</link><pubDate>Mon, 02 Jun 2025 13:30:00 +0300</pubDate></item></channel></rss>'.encode()

class MacroTests(unittest.TestCase):
    def test_press(self):
        data=parse_press(PRESS_HTML)
        self.assertEqual(data["key_rate_pct"],20)
        self.assertEqual(data["decision"],"сохранить")
        self.assertTrue(data["next_meeting_text"])
        with self.assertRaises(ValueError):parse_press(b"<p>Unavailable</p>")
    def test_curve_latest(self):
        self.assertEqual(parse_curve(CURVE_HTML)["date"],"2025-06-02")
        self.assertEqual(parse_curve(CURVE_HTML)["yield_pct"]["10Y"],16.1)
    def test_fx_nominal(self):
        self.assertEqual(parse_fx(FX_XML)["rub_per_unit"]["CNY"],12)
    def test_rss(self):
        self.assertEqual(len(parse_rss(RSS_XML)["headlines"]),1)
    def test_survey(self):
        html=("<h2>Результаты опроса: январь 2027 года</h2><table><tr><th>2026 (факт)</th><th>2027</th></tr>"
              "<tr><td>ИПЦ (в % дек. к дек. пред. года)</td><td>6,0</td><td>5,2(5,0)</td></tr>"
              "<tr><td>Ключевая ставка (в % годовых)</td><td>15,0</td><td>13,5(12,8)</td></tr>"
              "<tr><td>ВВП (%, г/г)</td><td>1,0</td><td>1,1(1,2)</td></tr></table>").encode()
        r=parse_survey(html)
        self.assertEqual(r["forecasts"]["avg_key_rate_pct"]["2027"],{"current":13.5,"previous":12.8})
        self.assertNotIn("2026",r["forecasts"]["avg_key_rate_pct"])
        self.assertIn("не базовый прогноз",r["note"])
    def test_partial_sources(self):
        def fake(url):
            if url==FX: raise OSError()
            return {PRESS:PRESS_HTML,CURVE:CURVE_HTML,RSS:RSS_XML}[url]
        with patch("macro.download",side_effect=fake):
            r=collect_macro()["observations"]
        self.assertEqual(r["official_fx"]["status"],"unavailable")
        self.assertEqual(r["cbr_decision"]["status"],"ok")
    def test_manual_is_unverified(self):
        r=manual_macro({"budget":"test user information"})
        self.assertEqual(r["forecast"]["status"],"missing")
        self.assertEqual(r["budget"]["status"],"user_supplied_unverified")
    def test_consent_and_evidence(self):
        payload={"mode":"portfolio","question":"risk","weights":{ASSETS[0]:100}}
        with patch("committee.collect_macro",return_value={"observations":{"example":"data"}}) as collector:
            evaluate(payload)
            collector.assert_not_called()
            result=evaluate(dict(payload,fetch_macro=True,macro_notes={"forecast":"demo"}))
            collector.assert_called_once()
        self.assertEqual(result["snapshot"]["macro_public"]["observations"]["example"],"data")
        self.assertEqual(result["snapshot"]["macro_manual"]["forecast"]["note"],"demo")
if __name__=="__main__":unittest.main()
