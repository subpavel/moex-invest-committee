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
