"""Public CBR evidence, on demand. No user data or credentials leave this module."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
import math
import re
from urllib.request import Request, build_opener, HTTPRedirectHandler
import xml.etree.ElementTree as ET

PRESS = "https://www.cbr.ru/press/keypr/"
CURVE = "https://www.cbr.ru/hd_base/zcyc_params/"
FX = "https://www.cbr.ru/scripts/XML_daily.asp"
RSS = "https://www.cbr.ru/rss/RssPress"
SURVEY = "https://www.cbr.ru/statistics/ddkp/mo_br"
EXPECTATIONS = "https://www.cbr.ru/analytics/dkp/inflationary_expectations/"
MANUAL_SOURCES = {
    "forecast": ["Прогноз ЦБ и опрос аналитиков (раздельно): ставка, инфляция, ВВП", "https://www.cbr.ru/statistics/ddkp/mo_br"],
    "budget": ["Федеральный бюджет: дефицит, доходы/расходы, план заимствований, бюджетное правило", "https://minfin.gov.ru/"],
    "inflation": ["Фактическая инфляция, ВВП, розница и промышленность", "https://rosstat.gov.ru/"],
    "sentiment": ["Ожидания населения и предприятий; отдельно рыночный сентимент", "https://www.cbr.ru/analytics/dkp/inflationary_expectations/"],
    "credit": ["Доходности/спреды A и выше и ВДО (по сопоставимой дюрации), рейтинги, ликвидность", "https://www.moex.com/en/datapolicy/"],
    "external": ["Нефть, золото, курс, геополитические факторы; дата и источник", "https://www.cbr.ru/"],
}

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def download(url):
    if url not in (PRESS,CURVE,FX,RSS,SURVEY,EXPECTATIONS) and not re.fullmatch(re.escape(EXPECTATIONS)+r"Infl_exp_\d{2}-(?:0[1-9]|1[0-2])/",url):
        raise ValueError("unapproved source")
    with build_opener(NoRedirect()).open(Request(url, headers={"User-Agent":"MOEX-Invest-Committee/0.1"}),timeout=10) as r:
        raw = r.read(2_000_001)
    if len(raw) > 2_000_000:
        raise ValueError("oversized source")
    return raw

def clean(value):
    return " ".join(value.split())

class Extract(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.h1=[]; self.h2=[]; self.paragraphs=[]; self.rows=[]; self.links=[]
        self.tag=None; self.buf=[]; self.row=None
    def handle_starttag(self,tag,attrs):
        if tag=="a": self.links.append(dict(attrs).get("href",""))
        if tag=="tr":
            self.row=[]
        if tag in ("h1","h2","p","td","th"):
            self.tag=tag;self.buf=[]
    def handle_data(self,data):
        if self.tag:
            self.buf.append(data)
    def handle_endtag(self,tag):
        if self.tag==tag:
            value=clean("".join(self.buf))
            if value:
                if tag=="h1": self.h1.append(value)
                if tag=="h2": self.h2.append(value)
                if tag=="p": self.paragraphs.append(value)
                if tag in ("td","th") and self.row is not None: self.row.append(value)
            self.tag=None;self.buf=[]
        if tag=="tr" and self.row is not None:
            if self.row: self.rows.append(self.row)
            self.row=None

def html_parse(raw):
    parser=Extract();parser.feed(raw.decode("utf-8-sig",errors="strict"));return parser

def number(s):
    v=float(s.replace(" ","").replace(",","."))
    if not math.isfinite(v): raise ValueError("nonfinite")
    return v

def parse_press(raw):
    p=html_parse(raw)
    match=next((x for x in p.paragraphs + p.h1 if re.search(r"Совет директоров Банка России.*?принял решение",x,re.I)),None)
    if not match:
        match=next((x for x in p.h1 if "ключев" in x.casefold() and "ставк" in x.casefold()),None)
    if not match:
        raise ValueError("decision not found")
    rate=re.search(r"(сохранить|снизить|повысить).*?(?:на уровне|до)\s+(\d+(?:[,.]\d+)?)\s*%",match,re.I)
    date=re.search(r"\b\d{1,2}\s+[а-яё]+\s+20\d{2}\s+года?",match,re.I)
    if not rate or not date:
        # Without a meeting date, don't label a previous decision as current.
        raise ValueError("decision date or rate missing")
    v=number(rate.group(2))
    if not 0<=v<=100: raise ValueError("invalid rate")
    next_meeting=None
    signal=[]
    for paragraph in p.paragraphs:
        if "Следующее заседание Совета директоров" in paragraph:
            next_meeting=paragraph[:300]
        elif any(t in paragraph.casefold() for t in ("на ближайших заседаниях","банк россии будет","дальнейшие решения по ключевой ставке","по прогнозу банка россии","инфляционные ожидания")):
            if len(signal)<3:signal.append(paragraph[:380])
    return {"meeting_date_text":date.group(0),"key_rate_pct":v,"decision":rate.group(1).lower(),
            "signal_excerpts":signal,"next_meeting_text":next_meeting,
            "note":"Текст официального решения, а не алгоритмическая оценка сентимента."}

def parse_curve(raw):
    p=html_parse(raw);candidates=[]
    for row in p.rows:
        if len(row)!=13 or not re.fullmatch(r"\d{2}\.\d{2}\.\d{4}",row[0]):continue
        try:
            date=datetime.strptime(row[0],"%d.%m.%Y").date()
            values=[number(s) for s in row[1:]]
        except ValueError:continue
        if not all(-20<=v<=100 for v in values):continue
        candidates.append((date,values))
    if not candidates:raise ValueError("curve not found")
    date,values=max(candidates,key=lambda pair:pair[0])
    tenors=(.25,.5,.75,1,2,3,5,7,10,15,20,30)
    series=dict(zip(tenors,values))
    return {"date":date.isoformat(),"yield_pct":{"1Y":series[1],"2Y":series[2],"5Y":series[5],"10Y":series[10]},"slope_10Y_minus_1Y_pp":round(series[10]-series[1],2),"note":"Безкупонная кривая, не котировки отдельных ОФЗ."}

def parse_fx(raw):
    root=ET.fromstring(raw); date=root.attrib.get("Date")
    if not date:raise ValueError("date missing")
    date=datetime.strptime(date,"%d.%m.%Y").date().isoformat()
    result={}
    for v in root.findall("Valute"):
        code=v.findtext("CharCode")
        if code in ("USD","CNY","EUR"):
            nominal=number(v.findtext("Nominal","0"));value=number(v.findtext("Value","0"))
            if nominal<=0 or value<=0:raise ValueError("bad FX rate")
            result[code]=round(value/nominal,6)
    if not result:raise ValueError("currency missing")
    return {"date":date,"rub_per_unit":result,"note":"Официальные курсы ЦБ, не цены исполнения сделки."}

def parse_rss(raw):
    root=ET.fromstring(raw);events=[]
    for item in root.findall("./channel/item"):
        title=clean(item.findtext("title",""))
        if not any(w in title.casefold() for w in ("ключев","инфляц","макроэконом","денежно-кредит","бюджет","кредитован")):continue
        link=item.findtext("link","")
        if not link.startswith(("https://www.cbr.ru/","https://cbr.ru/","http://www.cbr.ru/")):continue
        try: date=parsedate_to_datetime(item.findtext("pubDate",""))
        except (ValueError,TypeError):continue
        if not date.tzinfo:date=date.replace(tzinfo=timezone.utc)
        events.append({"title":title[:240],"date":date.isoformat(),"url":link.replace("http://","https://",1)})
    events.sort(key=lambda i:i["date"],reverse=True)
    return {"headlines":events[:5],"note":"Заголовки, не доказательства численных прогнозов или готовых сигналов."}

def parse_survey(raw):
    p=html_parse(raw)
    period=next((x for x in p.h1+p.h2+p.paragraphs if "результаты опроса" in x.casefold() and re.search(r"20\d{2}",x)),None)
    if period is None: raise ValueError("survey period unavailable")
    headers=None;result={}
    specs=(("ИПЦ (в % дек. к дек.", "inflation_dec_dec_pct"),("Ключевая ставка (", "avg_key_rate_pct"),
           ("ВВП (%, г/г)", "gdp_growth_pct"),("Баланс консолидированного бюджета", "consolidated_budget_balance_pct_gdp"),
           ("Курс USD/RUB", "usd_rub_avg"),("Цена нефти для налогобложения", "oil_tax_price_usd_avg"))
    for row in p.rows:
        if len(row)>=2 and all(re.fullmatch(r"20\d{2}(?: \(факт\))?",x) for x in row):
            headers=row;continue
        if not headers or len(row)!=len(headers)+1:continue
        key=next((k for label,k in specs if row[0].startswith(label)),None)
        if not key:continue
        values={}
        for year,val in zip(headers,row[1:]):
            if not re.fullmatch(r"20\d{2}",year):continue
            m=re.fullmatch(r"(-?\d+(?:[,.]\d+)?)(?:\s*\((-?\d+(?:[,.]\d+)?)\))?",val)
            if not m:continue
            values[year]={"current":number(m[1]),"previous":number(m[2]) if m[2] else None}
        if values:result[key]=values
    if len(result)<3:raise ValueError("survey table not found")
    return {"period":period[:140],"forecasts":result,"note":"Медианы опрошенных аналитиков, не базовый прогноз самого ЦБ. Бюджет консолидированный, не фактический федеральный дефицит."}

def parse_expectations(raw):
    p=html_parse(raw)
    paths=[]
    for link in p.links:
        m=re.fullmatch(r"/analytics/dkp/inflationary_expectations/(Infl_exp_(\d{2})-(0[1-9]|1[0-2]))/",link)
        if m:paths.append((m[2],m[3],m[1]))
    if not paths:raise ValueError("expectation archive empty")
    year,month,slug=max(paths)
    url=EXPECTATIONS+slug+"/"
    report=html_parse(download(url))
    title=next((x for x in report.h2 if "ожидани" in x.casefold()),None)
    extracts=[x[:420] for x in report.paragraphs if "ожидани" in x.casefold() and any(k in x.casefold() for k in ("населен","граждан","предприяти","ипн"))][:3]
    if not extracts:raise ValueError("expectations evidence missing")
    return {"period":f"20{year}-{month}","report_url":url,"heading":title,"excerpts":extracts,
            "note":"Опросные инфляционные ожидания, не индекс настроений на бирже."}

def collect_macro():
    jobs={"cbr_decision":(PRESS,parse_press),"ofz_curve":(CURVE,parse_curve),"official_fx":(FX,parse_fx),"cbr_news":(RSS,parse_rss),"analyst_survey":(SURVEY,parse_survey),"inflation_expectations":(EXPECTATIONS,parse_expectations)}
    def fetch(item):
        key,(url,parser)=item
        try:
            data=parser(download(url))
            return key, {"status":"ok","source":url,"data":data}
        except Exception:
            return key, {"status":"unavailable","source":url,"reason":"source or format unavailable"}
    with ThreadPoolExecutor(max_workers=6) as pool:
        results=dict(pool.map(fetch,jobs.items()))
    return {"retrieved_at":datetime.now(timezone.utc).isoformat(),"observations":results,
            "note":"Даты наблюдений важнее времени получения; отсутствующие данные не заменяются выдуманными."}

def manual_macro(notes):
    if notes is None: notes={}
    if not isinstance(notes,dict) or set(notes)-set(MANUAL_SOURCES):
        raise ValueError("Некорректные поля макроконтекста")
    result={}
    for key,(label,source) in MANUAL_SOURCES.items():
        text=notes.get(key,"")
        if not isinstance(text,str) or len(text)>800:raise ValueError("Макрополе не должно превышать 800 символов")
        result[key]={"label":label,"source_to_check":source,"status":"user_supplied_unverified" if text.strip() else "missing"}
        if text.strip():result[key]["note"]=text.strip()
    return result
