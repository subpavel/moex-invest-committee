"""Strict allowlist of T-Invest read methods. No trade methods, token persistence, or order access."""
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import re
from committee import request_json

HOSTS={"sandbox":"https://sandbox-invest-public-api.tbank.ru/rest/","real":"https://invest-public-api.tbank.ru/rest/"}
SERVICE="tinkoff.public.invest.api.contract.v1."
METHODS={"sandbox":{"accounts":"SandboxService/GetSandboxAccounts","portfolio":"SandboxService/GetSandboxPortfolio"},
         "real":{"accounts":"UsersService/GetAccounts","portfolio":"OperationsService/GetPortfolio"}}

def get(mode,method,token,payload):
    if mode not in HOSTS or method not in METHODS[mode]:raise ValueError("Неизвестный режим брокера")
    if not isinstance(token,str) or not re.fullmatch(r"[!-~]{1,2048}",token):raise ValueError("Некорректный токен")
    return request_json(HOSTS[mode]+SERVICE+METHODS[mode][method],payload=payload,
                        headers={"Authorization":"Bearer "+token},timeout=15)

def accounts(mode,token):
    raw=get(mode,"accounts",token,{"status":"ACCOUNT_STATUS_OPEN"})
    rows=raw.get("accounts",[])
    if not isinstance(rows,list):raise ValueError("Неожиданный формат счетов")
    return {"mode":mode,"accounts":[{"id":a.get("id"),"name":a.get("name",""),"type":a.get("type",""),"status":a.get("status","")}
                                    for a in rows if isinstance(a,dict) and isinstance(a.get("id"),str)]}

def amount(q,expected_currency=None):
    if not isinstance(q,dict):return None
    if expected_currency and str(q.get("currency","")).upper()!=expected_currency:return None
    try:
        value=Decimal(str(q.get("units","0")))+Decimal(str(q.get("nano",0)))/Decimal(1_000_000_000)
        if not value.is_finite() or abs(value)>Decimal("1e15"):return None
        return float(value)
    except (InvalidOperation,ValueError,TypeError):return None

def portfolio(mode,token,account):
    if not isinstance(account,str) or not re.fullmatch(r"[A-Za-z0-9._-]{1,128}",account):raise ValueError("Выбери счет")
    raw=get(mode,"portfolio",token,{"accountId":account,"currency":"RUB"})
    total=amount(raw.get("totalAmountPortfolio"),"RUB")
    if total is None:raise ValueError("API не вернул стоимость портфеля в RUB")
    positions=[]
    for p in raw.get("positions",[]):
        if not isinstance(p,dict):continue
        cur=p.get("currentPrice") or {}
        positions.append({"ticker":p.get("ticker"),"instrument_uid":p.get("instrumentUid"),"instrument_type":p.get("instrumentType"),
                          "quantity":amount(p.get("quantity")),"current_price":amount(cur),"price_currency":cur.get("currency") if isinstance(cur,dict) else None,"blocked":p.get("blocked")})
    return {"mode":mode,"retrieved_at":datetime.now(timezone.utc).isoformat(),"portfolio_value_rub":total,
            "positions":positions,"note":"Стоимость всего портфеля не равна свободным денежным средствам. Не включать токен или реальные позиции в запросы к LLM без отдельного выбора."}
