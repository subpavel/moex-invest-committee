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

# Catalog labels are user-selected research groups, not broker classifications.
UNIVERSES = {
    'tier1': ('Акции первого эшелона', 'share'),
    'tier2': ('Акции второго эшелона', 'share'),
    'illiquid': ('Неликвидные акции', 'share'),
    'quarterly': ('Ближайшие квартальные фьючерсы', 'futures'),
    'perpetual': ('Вечные фьючерсы', 'futures'),
    'neo': ('Неоактивы', 'futures'),
    'etf': ('Биржевые фонды', 'etf'),
}
for methods in METHODS.values():
    methods.update(find='InstrumentsService/FindInstrument', instrument='InstrumentsService/GetInstrumentBy',
                   candles='MarketDataService/GetCandles', margin='InstrumentsService/GetFuturesMargin')

def find_instruments(mode, token, query):
    if not isinstance(query,str) or not 1<=len(query.strip())<=100:raise ValueError('Укажи название или тикер инструмента')
    rows=get(mode,'find',token,{'query':query.strip()}).get('instruments',[])
    if not isinstance(rows,list):raise ValueError('Неожиданный ответ справочника')
    keys=('uid','ticker','name','classCode','instrumentType','instrumentKind','lot','apiTradeAvailableFlag','forQualInvestorFlag')
    return {'instruments':[{k:r.get(k) for k in keys} for r in rows[:100] if isinstance(r,dict) and isinstance(r.get('uid'),str)]}

def market_snapshot(mode,token,uid,universe):
    from datetime import timedelta
    from strategies import analyze_daily
    if not isinstance(uid,str) or not re.fullmatch(r'[A-Za-z0-9._-]{1,128}',uid):raise ValueError('Выбери инструмент из справочника Т-Банка')
    if universe not in UNIVERSES:raise ValueError('Выбери группу инструментов')
    label,kind=UNIVERSES[universe]
    instrument=get(mode,'instrument',token,{'idType':'INSTRUMENT_ID_TYPE_UID','id':uid}).get('instrument',{})
    actual=str(instrument.get('instrumentType','')).lower()
    if actual=='future':actual='futures'
    if actual!=kind:raise ValueError('Тип выбранного инструмента не соответствует группе')
    now=datetime.now(timezone.utc);msk=timezone(timedelta(hours=3));cutoff=now.astimezone(msk).date()
    raw=get(mode,'candles',token,{'instrumentId':uid,'from':(now-timedelta(days=160)).isoformat(),'to':now.isoformat(),'interval':'CANDLE_INTERVAL_DAY','candleSourceType':'CANDLE_SOURCE_EXCHANGE'})
    by_date={}
    for row in raw.get('candles',[]):
        if row.get('isComplete') is not True:continue
        try:
            day=datetime.fromisoformat(row['time'].replace('Z','+00:00')).astimezone(msk).date()
            if day>=cutoff:continue
            b={'begin':day.isoformat(),**{k:amount(row[k]) for k in ('open','high','low','close')},'volume':int(row['volume'])}
            if any(b[k] is None or b[k]<=0 for k in ('open','high','low','close')) or b['volume']<0:continue
        except (ValueError,TypeError,KeyError,AttributeError):continue
        by_date[day]=b
    bars=[by_date[d] for d in sorted(by_date)][-80:]
    if len(bars)<2:raise ValueError('Т-Банк не вернул достаточной истории завершённых дневных свечей')
    avg=sum(b['volume'] for b in bars[:-1])/(len(bars)-1)
    snapshot={'source':'Т-Банк Invest API · D1, биржевые свечи','broker_mode':mode,'ticker':instrument.get('ticker',''),
        'exchange':instrument.get('exchange') or instrument.get('classCode'),'instrument_type':kind,'universe':label,'universe_key':universe,
        'api_trade_available':instrument.get('apiTradeAvailableFlag'),'qualified_only':instrument.get('forQualInvestorFlag'),
        'higher_risk':universe in ('illiquid','quarterly','perpetual','neo'),'retrieved_at':now.isoformat(),'last_bar':bars[-1]['begin'],
        'last_close':bars[-1]['close'],'return_sample_pct':round((bars[-1]['close']/bars[0]['close']-1)*100,2),
        'volume_ratio':round(bars[-1]['volume']/avg,2) if avg else None,'bars':bars[-10:],
        'currency':str(instrument.get('currency','')).upper() or None,'lot_size':instrument.get('lot'), 'strategy_scan':analyze_daily(bars),
        'limitations':'Группа выбрана пользователем: эшелон, ликвидность, ближайший контракт и тип фьючерса не подтверждены автоматически. Без текущей дневной свечи; проверь свежесть, гэпы, спред и торговые ограничения.'}
    if kind=='futures':
        try:
            margin=get(mode,'margin',token,{'instrumentId':uid})
            snapshot['contract']={'tick_size':amount(margin.get('minPriceIncrement')),'tick_value':amount(margin.get('minPriceIncrementAmount')),
                'initial_margin_buy_rub':amount(margin.get('initialMarginOnBuy'),'RUB'),'currency':snapshot['currency']}
        except ValueError:
            snapshot['contract']={}
        snapshot['limitations']+=' Фьючерсы: плечо, вариационная маржа, экспирация/ролловер, финансирование. Не рассчитывать их как акции.'
    return snapshot
