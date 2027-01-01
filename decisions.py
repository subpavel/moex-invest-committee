"""Local idea-decision journal, no orders or broker credentials."""
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
import threading
import time
import uuid

class Journal:
    def __init__(self,path=None):
        self.path=Path(path or Path(__file__).with_name("data")/"decisions.sqlite3")
        self.pending={};self.lock=threading.Lock()
    def register(self,review,ticker):
        proposal_id=str(uuid.uuid4())
        c=review["candidate"]
        plan=review.get("risk_plan",{})
        record={"ticker":ticker,"strategy_id":c.get("strategy_id"),"signal_date":c.get("signal_date"),
                "synthetic":c.get("synthetic"),"risk_plan":plan}
        with self.lock:
            now=time.monotonic()
            self.pending={k:v for k,v in self.pending.items() if now-v[0]<3600}
            if len(self.pending)>=100: self.pending.pop(next(iter(self.pending)))
            self.pending[proposal_id]=(now,record)
        return proposal_id
    def decide(self,proposal_id,decision):
        if decision not in ("accept","reject") or not isinstance(proposal_id,str):raise ValueError("Некорректное решение")
        with self.lock:
            if proposal_id not in self.pending:raise ValueError("Идея устарела, обнови оценку.")
            created,record=self.pending[proposal_id]
            if time.monotonic()-created>=3600:
                self.pending.pop(proposal_id,None)
                raise ValueError("Идея устарела, обнови оценку.")
            if decision=="accept" and record["risk_plan"].get("status")!="ready":raise ValueError("Сначала рассчитай допустимый размер позиции.")
            self.path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
            with sqlite3.connect(self.path) as con:
                con.execute("CREATE TABLE IF NOT EXISTS decisions (id TEXT PRIMARY KEY, decided_at TEXT, decision TEXT, record TEXT)")
                existing=con.execute("SELECT decision FROM decisions WHERE id=?",(proposal_id,)).fetchone()
                if existing and existing[0]!=decision:raise ValueError("Решение уже зафиксировано")
                if not existing:
                    con.execute("INSERT INTO decisions VALUES (?,?,?,?)",(proposal_id,datetime.now(timezone.utc).isoformat(),decision,json.dumps(record,ensure_ascii=False)))
            self.path.chmod(0o600)
        return {"decision":decision,"saved":True,"note":"Локальное решение по идее. Торговая заявка не отправлена."}
