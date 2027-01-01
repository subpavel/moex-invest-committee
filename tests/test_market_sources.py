import json
from datetime import datetime, timedelta, timezone
import unittest
from unittest.mock import patch
from broker import find_instruments, market_snapshot
from committee import evaluate
from risk import futures_risk_plan
from strategies import synthetic_bars


def q(x):
    n=int(round(x*1e9));return {'units':str(n//1000000000),'nano':n%1000000000}


def fixture_bars():
    day=datetime.now(timezone.utc)-timedelta(days=70)
    rows=[{'time':(day+timedelta(days=i)).isoformat(),'isComplete':True,'volume':b['volume'],
           **{k:q(b[k]) for k in ('open','high','low','close')}} for i,b in enumerate(synthetic_bars())]
    rows.append({**rows[-1],'time':datetime.now(timezone.utc).isoformat(),'isComplete':True,'close':q(9999)})
    rows.append({**rows[-1],'time':(day+timedelta(days=61)).isoformat(),'isComplete':False})
    return rows

class MarketTests(unittest.TestCase):
    def test_find_allowlist(self):
        with patch('broker.request_json',return_value={'instruments':[{'uid':'1','ticker':'X','name':'Example','secret':'never'}]}) as request:
            data=find_instruments('real','private-token','X')
        self.assertNotIn('secret',json.dumps(data));self.assertNotIn('private-token',json.dumps(data))
        self.assertTrue(request.call_args.args[0].endswith('InstrumentsService/FindInstrument'))
    def test_candles_complete_only_and_token_not_in_output(self):
        meta={'instrument':{'instrumentType':'share','ticker':'X','currency':'rub','lot':10,'exchange':'MOEX'}}
        with patch('broker.request_json',side_effect=[meta,{'candles':fixture_bars()}]) as request:
            s=market_snapshot('real','private-token','uid1','illiquid')
        self.assertEqual(s['last_close'],104);self.assertEqual(s['currency'],'RUB');self.assertTrue(s['higher_risk'])
        self.assertEqual(len(s['strategy_scan']['candidates']),1)
        self.assertNotIn('private-token',json.dumps(s))
        self.assertEqual(request.call_args.kwargs['payload']['interval'],'CANDLE_INTERVAL_DAY')
        self.assertEqual(request.call_args.kwargs['payload']['candleSourceType'],'CANDLE_SOURCE_EXCHANGE')
    def test_group_type_mismatch(self):
        with patch('broker.request_json',return_value={'instrument':{'instrumentType':'share'}}) as request:
            with self.assertRaises(ValueError):market_snapshot('real','token','uid1','quarterly')
            self.assertEqual(request.call_count,1)
    def test_evaluate_futures_no_stock_risk(self):
        meta={'instrument':{'instrumentType':'futures','ticker':'X','currency':'rub','lot':1}}
        margin={'minPriceIncrement':q(1),'minPriceIncrementAmount':q(10),'initialMarginOnBuy':{'currency':'rub',**q(1000)}}
        with patch('broker.request_json',side_effect=[meta,{'candles':fixture_bars()},margin]):
            result=evaluate({'mode':'swing','source':'tbank','question':'test','broker_mode':'real','broker_token':'secret-token','instrument_uid':'uid1','universe':'quarterly','risk':{'capital_rub':100000,'cash_limit_rub':50000}})
        self.assertEqual(result['signal_reviews'][0]['risk_plan']['status'],'unavailable')
        self.assertEqual(len(result['signal_reviews'][0]['reports']),7)
        self.assertNotIn('secret-token',json.dumps(result))
    def test_futures_sizing(self):
        candidate={'reference_close':100,'invalidation_reference':95}
        cfg={'confirm_contract':True,'capital_rub':100000,'cash_limit_rub':50000,'buffer_bps':0}
        contract={'tick_size':1,'tick_value':10,'initial_margin_buy_rub':1000,'currency':'RUB'}
        result=futures_risk_plan(candidate,cfg,contract,'quarterly')
        self.assertEqual(result['contracts'],10);self.assertEqual(result['estimated_loss_with_buffer_rub'],500)
        self.assertEqual(futures_risk_plan(candidate,cfg,contract,'neo')['status'],'unavailable')
        self.assertEqual(futures_risk_plan(candidate,cfg,{},'quarterly')['status'],'unavailable')

if __name__=='__main__': unittest.main()
