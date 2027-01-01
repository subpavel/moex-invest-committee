"""Deterministic, hypothetical position sizing; no order placement."""
from decimal import Decimal, InvalidOperation, ROUND_FLOOR

def decimal(value, name):
    if isinstance(value,bool):raise ValueError(f"{name}: число требуется")
    try:
        v=Decimal(str(value))
        if not v.is_finite():raise InvalidOperation()
    except (InvalidOperation,TypeError,ValueError):
        raise ValueError(f"{name}: число требуется") from None
    return v

def risk_plan(candidate, config, lot_size=None, currency="RUB"):
    if not isinstance(config,dict): raise ValueError("Некорректные параметры риска")
    risk=decimal(config.get("risk_pct","0.5"),"Риск")
    if not Decimal("0.01")<=risk<=5:raise ValueError("Риск должен быть от 0,01% до 5%")
    if currency not in ("RUB","SUR"):return {"status":"unavailable","reason":"Размер позиции рассчитан только для рублёвых акций."}
    capital=config.get("capital_rub");cash=config.get("cash_limit_rub")
    if capital in (None,"") or cash in (None,""):return {"status":"unavailable","risk_pct":float(risk),"reason":"Укажи капитал и лимит свободных денежных средств."}
    capital=decimal(capital,"Капитал");cash=decimal(cash,"Доступные средства")
    if not 0<capital<=Decimal("1000000000000") or not 0<cash<=capital:raise ValueError("Проверь капитал и денежный лимит.")
    raw_lot=lot_size if lot_size is not None else config.get("lot_size")
    if raw_lot in (None,""):return {"status":"unavailable","risk_pct":float(risk),"reason":"Нет подтверждённого размера лота."}
    lot=decimal(raw_lot,"Размер лота")
    if lot!=lot.to_integral_value() or not 1<=lot<=1_000_000:raise ValueError("Некорректный размер лота")
    entry=decimal(candidate["reference_close"],"Цена входа");stop=decimal(candidate["invalidation_reference"],"Стоп")
    if not 0<stop<entry:return {"status":"unavailable","risk_pct":float(risk),"reason":"Стоп должен быть строго ниже цены входа."}
    # Hypothetical buffer per share for fees and slippage, not a fill guarantee.
    buffer_bps=decimal(config.get("buffer_bps","20"),"Буфер")
    if not 0<=buffer_bps<=1000:raise ValueError("Буфер должен быть от 0 до 1000 б.п.")
    buffer=entry*buffer_bps/10000
    loss_per_share=entry-stop+buffer
    risk_budget=capital*risk/100
    lots=int(min(risk_budget/(loss_per_share*lot),cash/((entry+buffer)*lot)).to_integral_value(rounding=ROUND_FLOOR))
    shares=lots*int(lot)
    money=lambda x:float(x.quantize(Decimal("0.01")))
    return {"status":"ready" if lots>0 else "no_size","risk_pct":float(risk),
        "risk_budget_rub":money(risk_budget),"reference_entry":float(entry),"stop_reference":float(stop),
        "scenario_target_2r":float(entry+2*(entry-stop)),"lot_size":int(lot),"lots":lots,"shares":shares,
        "estimated_position_rub":money(entry*shares),"estimated_loss_with_buffer_rub":money(loss_per_share*shares),
        "buffer_bps":float(buffer_bps),"note":"Расчёт на условное исполнение по цене закрытия, не ордер. Пересчитать перед ручной сделкой по фактической цене, комиссиям, свободным средствам и размеру лота; гэп может увеличить потери."}


def futures_risk_plan(candidate, config, contract, universe):
    """Point-to-RUB sizing; only conditional, confirmed monetary tick and initial margin."""
    from decimal import ROUND_CEILING
    if config.get('confirm_contract') is not True:return {'status':'unavailable','reason':'Подтверди рублёвые параметры конкретного контракта перед расчётом.'}
    if universe=='neo':return {'status':'unavailable','reason':'Неоактивы: не подтверждены правила расчёта стоимости шага и финансирования.'}
    if contract.get('currency') not in ('RUB','SUR') or not all(contract.get(k) for k in ('tick_size','tick_value','initial_margin_buy_rub')):
        return {'status':'unavailable','reason':'Нет подтверждённых рублёвых параметров контракта (шаг, цена шага, ГО).'}
    risk=decimal(config.get('risk_pct','0.5'),'Риск')
    if not Decimal('0.01')<=risk<=5:raise ValueError('Риск должен быть от 0,01% до 5%')
    if config.get('capital_rub') in (None,'') or config.get('cash_limit_rub') in (None,''):
        return {'status':'unavailable','risk_pct':float(risk),'reason':'Укажи капитал и лимит свободных денежных средств.'}
    capital=decimal(config['capital_rub'],'Капитал');cash=decimal(config['cash_limit_rub'],'Доступные средства')
    if not 0<capital<=Decimal('1e12') or not 0<cash<=capital:raise ValueError('Проверь капитал и денежный лимит.')
    entry=decimal(candidate['reference_close'],'Цена входа');stop=decimal(candidate['invalidation_reference'],'Стоп')
    tick=decimal(contract['tick_size'],'Шаг');value=decimal(contract['tick_value'],'Стоимость шага');margin=decimal(contract['initial_margin_buy_rub'],'ГО')
    if not 0<stop<entry or min(tick,value,margin)<=0:return {'status':'unavailable','reason':'Некорректные уровни или параметры контракта.'}
    bps=decimal(config.get('buffer_bps','20'),'Буфер')
    if not 0<=bps<=1000:raise ValueError('Буфер должен быть от 0 до 1000 б.п.')
    ticks=((entry-stop+entry*bps/10000)/tick).to_integral_value(rounding=ROUND_CEILING)
    loss=ticks*value;budget=capital*risk/100;reserve=margin*Decimal('1.5')
    contracts=int(min(budget/loss,cash/(reserve+loss)).to_integral_value(rounding=ROUND_FLOOR))
    return {'status':'ready' if contracts>0 else 'no_size','risk_pct':float(risk),'reference_entry':float(entry),'stop_reference':float(stop),
        'scenario_target_2r':float(entry+2*(entry-stop)),'contracts':contracts,'risk_budget_rub':float(budget),
        'estimated_loss_with_buffer_rub':float(loss*contracts),'margin_reserve_rub':float(reserve*contracts),
        'note':'Условный расчёт: консервативный буфер ГО 50%, без гарантии исполнения, точности комиссии и финансирования. Пересчитать перед ручной сделкой.'}
