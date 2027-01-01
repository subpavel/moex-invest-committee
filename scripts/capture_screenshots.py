"""Optional developer utility; run with playwright and Chromium installed."""
import os
from pathlib import Path
import subprocess
from urllib.request import urlopen
import time

from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
env = {k:v for k,v in os.environ.items() if not k.startswith("LLM_")}
with subprocess.Popen(["python", "server.py"], cwd=root, env=env) as server:
    try:
        for _ in range(30):
            try:
                with urlopen("http://127.0.0.1:8765/api/config", timeout=1):
                    break
            except OSError:
                time.sleep(.2)
        else:
            raise RuntimeError("Demo server did not start")
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page(viewport={"width": 1050, "height": 1000}, device_scale_factor=1)
            page.goto("http://127.0.0.1:8765")
            page.locator("#w0").wait_for()
            for index, weight in [(0, 30),(1,20),(3,10),(4,10),(5,5),(6,5),(7,10),(8,5),(9,5)]:
                page.locator(f"#w{index}").fill(str(weight))
            page.locator("#fetch_macro").uncheck()
            page.locator("#question").fill("Как портфель поведёт себя при изменении ставки?")
            page.locator("#context").fill("Учебный сценарий: концентрация, ликвидность и чувствительность фиксированных купонов.")
            page.locator("#go").click()
            page.get_by_role("heading", name="Арбитр").wait_for()
            page.screenshot(path=root/"docs/portfolio-demo.png", full_page=True)
            page.locator("#mode").select_option("swing")
            page.locator("#source").select_option("demo")
            page.locator("#capital_rub").fill("100000")
            page.locator("#cash_limit_rub").fill("20000")
            page.locator("#question").fill("Есть ли подтверждение тренда ценой и объёмом?")
            page.locator("#context").fill("Синтетическое демо. Не для реальных сделок.")
            page.locator("#go").click()
            page.get_by_role("heading", name="Арбитр · 20-day Donchian breakout with volume confirmation").wait_for()
            page.screenshot(path=root/"docs/swing-demo.png", full_page=True)
            browser.close()
    finally:
        server.terminate()
