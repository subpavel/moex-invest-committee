"""Illustrative long-only screens on completed DAILY candles, no order execution."""
from datetime import datetime
import math
from statistics import mean

STRATEGIES = {
    "breakout20": "20-day Donchian breakout with volume confirmation",
    "trend_pullback": "SMA20 re-cross in a 20/50-day uptrend",
    "rsi_recovery": "RSI14 recovers above 30 from oversold",
}

def rsi14(closes):
    if len(closes)<15:return None
    changes=[b-a for a,b in zip(closes,closes[1:])]
    gain=mean(max(x,0) for x in changes[:14])
    loss=mean(max(-x,0) for x in changes[:14])
    for change in changes[14:]:
        gain=(gain*13+max(change,0))/14
        loss=(loss*13+max(-change,0))/14
    return 100 if loss==0 and gain>0 else 50 if loss==0 else 100-100/(1+gain/loss)

def analyze_daily(bars, *, synthetic=False):
    """Last row is the signal day's completed candle; all reference levels use earlier data."""
    checks={key:{"strategy":label,"status":"insufficient_history"} for key,label in STRATEGIES.items()}
    if not bars:return {"timeframe":"1D","checks":checks,"candidates":[]}
    try:
        dates=[datetime.fromisoformat(b["begin"].replace("Z","+00:00")).date() for b in bars]
        c=[float(b["close"]) for b in bars];h=[float(b["high"]) for b in bars];l=[float(b["low"]) for b in bars];v=[float(b["volume"]) for b in bars]
        if dates!=sorted(set(dates)) or any(not math.isfinite(x) or x<=0 for x in c+h+l) or any(not math.isfinite(x) or x<0 for x in v) or any(not a<=b<=z for a,b,z in zip(l,c,h)):
            raise ValueError()
    except (ValueError,TypeError,KeyError,AttributeError):
        return {"timeframe":"1D","checks":{k:dict(x,status="invalid_data") for k,x in checks.items()},"candidates":[]}
    candidates=[]
    day=dates[-1].isoformat()
    def register(key,qualifies,indicators,condition,risk_level):
        checks[key].update(status="candidate" if qualifies else "no_signal",indicators=indicators)
        if qualifies:
            candidates.append({"strategy_id":key,"strategy":STRATEGIES[key],"signal_date":day,
               "status":"research_candidate","direction":"long_only","synthetic":synthetic,
               "reference_close":c[-1],"next_session_condition":condition,"invalidation_reference":round(risk_level,6),
               "indicators":indicators,"note":"Иллюстративный технический кандидат, не рекомендация или выставленная заявка. Не исполнять по цене прошедшего закрытия."})
    if len(bars)>=21:
        resistance=max(h[-21:-1]);baseline=mean(v[-21:-1]);ratio=v[-1]/baseline if baseline>0 else 0
        register("breakout20",c[-1]>resistance and ratio>=1.2,
            {"prior_20d_high":resistance,"volume_ratio":round(ratio,3)},
            "Рассматривать только если цена следующей сессии удержит пробитый диапазон; перепроверить гэп и ликвидность.",resistance)
    if len(bars)>=51:
        fast=mean(c[-20:]);slow=mean(c[-50:]);previous_fast=mean(c[-21:-1])
        register("trend_pullback",fast>slow and c[-2]<=previous_fast and c[-1]>fast,
            {"sma20":round(fast,4),"sma50":round(slow,4),"previous_sma20":round(previous_fast,4)},
            "Проверить удержание уровня SMA20 в следующую сессию; не преследовать гэп.",min(l[-5:]))
    if len(bars)>=16:
        before=rsi14(c[:-1]);now=rsi14(c)
        register("rsi_recovery",before<30<=now,{"rsi14":round(now,2),"previous_rsi14":round(before,2)},
            "Проверить подтверждение разворота в следующую сессию; контртрендовая гипотеза.",min(l[-5:]))
    return {"timeframe":"1D","signal_day":day,"checks":checks,"candidates":candidates}


def synthetic_bars():
    # Deliberately artificial series with a 20-day breakout on the last row.
    from datetime import date,timedelta
    result=[]
    start=date(2000,1,1)
    for i in range(60):
        close=round(100+i*.04,2) if i<59 else 104
        result.append({"begin":(start+timedelta(days=i)).isoformat(),"open":close-.1,"high":close+.2,
                       "low":close-.2,"close":close,"volume":2000 if i==59 else 1000})
    return result
