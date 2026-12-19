import {formatPersianTehranTimestamp,formatReportedExpiry} from './dates';
import React, { useEffect, useState, useRef } from 'react';
import { usePreference } from './preferences';
import './options-intelligence.css';
import './compact-market.css';
import { alerts, keyFor, usable } from './timing.mjs';

const blockers = {
  QUOTE: 'مظنه دوطرفه نامعتبر یا ناقص',
  SIZE: 'حجم خرید یا فروش نامعتبر',
  BASE: 'قیمت پایه موجود نیست یا زمان دریافت آن فاصله دارد',
  EXPIRY: 'سررسید گذشته یا نامشخص',
};

const fmt = v => v == null ? '—' : Number(v).toLocaleString('fa-IR',{maximumFractionDigits:2});
const percent = v => v == null ? '—' : fmt(v*100)+'٪';
const reasons = {
  NO_SNAPSHOTS:'جمع‌آورنده هنوز داده‌ای ذخیره نکرده است.',
  DATABASE_ERROR:'خواندن داده‌های ذخیره‌شده ممکن نیست.',
};

function MarketScreen({data,now,choose,contract}) {
  const screen = data?.screen;
  if (!screen || data.collector) return null;
  const age = now-Date.parse(data.retrieved_at_utc);
  const recent = age>=0 && age<=120000 && data.status==='OBSERVED';
  const reasons = {NO_HISTORY:'سابقه حدود پنج دقیقه قبل موجود نیست.', REPEATED:'پاسخ منبع تکراری است.',
    DATABASE_ERROR:'تاریخچه در دسترس نیست.', STALE:'زمان داده معتبر نیست.'};
  return <section className="market-screen">
    <strong>پایش کل بازار</strong>
    {!recent || screen.reason ? <p>{!recent?'داده به‌روز نیست.':reasons[screen.reason]}</p> :
      <><span> · {fmt(screen.liquid)} از {fmt(screen.total)} قرارداد با مظنه دوطرفه و معاملات تازه</span>
      <div className="screen-items">{screen.items.map(item=>
        <button key={item.ins_code} aria-pressed={contract===item.ins_code} onClick={()=>choose(item)}>
          <b>{item.symbol} · {item.underlying}</b>
          <small>شکاف {percent(item.spread)} · {fmt(item.trades)} معامله جدید</small>
        </button>)}</div>
      <small>{screen.liquid?'به ترتیب کمترین شکاف قیمت، فقط برای بررسی.':'در حدود پنج دقیقه گذشته قراردادی با شرایط کافی پیدا نشد.'} سیگنال تأییدشده‌ای وجود ندارد.</small></>}
  </section>;
}

function Monitor({data,row,now}) {
  const id = keyFor(row);
  const [levels,setLevels] = usePreference('timing-alerts:'+id,{});
  const valid = usable(data,row,now);

  const invalid = +levels.stop>0 && +levels.target>0 && +levels.stop>=+levels.target;
  const hits = valid && !invalid ? alerts(row,levels) : [];
  const headline = hits.join(' · ');
  useEffect(()=>{
    if (!headline) return;
    const original = document.title;
    document.title = row.symbol+' · '+headline;
    return ()=>{document.title=original};
  },[headline,row.symbol]);
  const problem = blockers[row.coverage_issue] || (row.days_remaining_raw<=0 ? 'سررسید امروز یا نامعتبر است' :
    row.quality?.spread_fraction>.05 ? 'شکاف قیمت بیش از ۵٪ است' :
    !row.quality?.last_trade_price ? 'معامله تأییدشده‌ای گزارش نشده' : 'زمان یا کیفیت داده کافی نیست');
  return <>
    <div className="timing-message" role="status">
      <strong>{!valid ? 'پایش متوقف است' : hits.length ? hits.join(' · ') : 'در انتظار شواهد بیشتر'}</strong>
      <p>{!valid ? problem : 'تازگی سفارش‌ها و امکان اجرا تأیید نشده است. سیگنال خرید یا فروش فعال نیست.'}</p>
    </div>
    <div className="timing-grid">
      <div>عرضه برای خرید<b className="oi-ask">{+row.ask>0?fmt(row.ask):'—'}</b></div>
      <div>تقاضا برای فروش<b className="oi-bid">{+row.bid>0?fmt(row.bid):'—'}</b></div>
      <div>شکاف قیمت<b>{percent(row.quality?.spread_fraction)}</b></div>
    </div>
    <p>اعمال {fmt(row.strike_price)} · سررسید <bdi>{formatReportedExpiry(row.expiry_raw)}</bdi> · قیمت‌ها در واحد خام منبع</p>
    {valid && <p>برای جبران فاصله خرید و فروش، تقاضا باید {percent(+row.ask/+row.bid-1)} رشد کند. کارمزد و لغزش قیمت در این عدد لحاظ نشده‌اند.</p>}
    <section className="timing-model">
      <h2>ارزیابی پیش‌بینی تقاضا</h2>
      {!row.trial ? <p>گزارش سرور در دسترس نیست.</p> : <>
        <div className="timing-grid">{row.trial.horizons.map(h=>{
          const f = h.research;
          return <div key={h.minutes}>{fmt(h.minutes)} دقیقه
            <b>{valid && f && now<Date.parse(f.due) ? <bdi>{percent(f.change)}</bdi> : fmt(h.n)+' نتیجه'}</b>
            <small>{valid && f && now<Date.parse(f.due) ? <>از {fmt(f.bid)} تا {formatPersianTehranTimestamp(f.due)}</> :
              h.pending ? 'در حال آزمون' : 'منتظر داده کافی'}</small>
          </div>
        })}</div>
        <details><summary>خطای مدل و بازده فرضی پس از هزینه</summary>
          {row.trial.horizons.map(h=><p key={h.minutes}><strong>{fmt(h.minutes)} دقیقه</strong> · {fmt(h.n)} نتیجه در {fmt(h.days)} روز · بدون نتیجه {fmt(h.missed)}<br/>
            میانگین خطای مطلق {percent(h.error)} · فرض قیمت ثابت {percent(h.baseline)}<br/>
            میانگین بازده فرضی <bdi>{percent(h.mean_net)}</bdi> · {fmt(h.paired)} جفت قیمت کامل · {fmt(h.incomplete)} ناقص</p>)}
          <h3>مقایسه روی نمونه‌های یکسان</h3>
          {row.trial.horizons.map(({comparison:c,minutes})=>c && <p key={minutes}>
            {fmt(minutes)} دقیقه · {fmt(c.n)} آزمون پس از آموزش
            {c.n>0 && <><br/>خطای رگرسیون ریج {percent(c.ridge)} · مدل روند {percent(c.drift)} · قیمت ثابت {percent(c.flat)}
            <br/>بازده فرضی ریج <bdi>{percent(c.mean_net)}</bdi> · {fmt(c.paired)} کامل · {fmt(c.missing)} ناقص</>}
          </p>)}
          <small>برای هر افق، ریج با حداقل ۲۰ نتیجه ثبت‌شده پیش از هر پیش‌بینی آموزش می‌بیند. بازده‌ها فقط بر مبنای جفت قیمت‌های موجود در بازپخش تاریخی‌اند.</small>
          <p>مدل نصف تغییر نسبی تقاضا در حدود ۵ دقیقهٔ گذشته را برای هر افق آزمایش می‌کند. نمایش تغییر پیش‌بینی‌شده به حداقل ۳۰ نتیجه در ۵ روز، خطای کمتر از مبنا و حداکثر یک نتیجهٔ مفقود به ازای پنج نتیجهٔ کامل نیاز دارد.</p>
          <p>اگر برآورد اولیه هزینه را پوشش دهد، ورود با عرضهٔ دریافت بعد و خروج با تقاضای سررسید پیش‌بینی شبیه‌سازی می‌شود. هزینهٔ فرضی هر طرف {percent(row.trial.cost)} است. موارد ناقص در میانگین نیستند و ممکن است بازده را خوش‌بینانه کنند. اجرای واقعی و سودآوری تأیید نشده است.</p>
        </details>
      </>}
    </section>
    {valid && row.trial?.scenario && <details>
      <summary>سناریوی آزمایشی ۱۵ دقیقه‌ای</summary>
      <p>ورود فرضی {fmt(row.trial.scenario.entry)} · هدف {fmt(row.trial.scenario.target)} · حد ضرر فرضی {fmt(row.trial.scenario.stop)}</p>
      <small>ورود بر اساس عرضه فعلی است. هدف و حد ضرر از چارک‌های تغییر تقاضا در پایان {fmt(row.trial.scenario.n)} بازه به دست آمده‌اند. مسیر قیمت درون بازه و امکان اجرای این سطح‌ها بررسی نشده است.</small>
    </details>}
    <h2>هشدارهای من</h2>
    <div className="timing-grid">{[['entry','سقف خرید'],['target','هدف فروش'],['stop','حد ضرر']].map(([key,title])=>
      <label key={key}>{title}<input type="number" min="0" step="any" placeholder="اختیاری" value={levels[key]??''}
        onChange={e=>setLevels({...levels,[key]:e.target.value})}/></label>)}</div>
    <small>{invalid?'حد ضرر باید پایین‌تر از هدف باشد.': 'هشدار فقط در همین صفحه و عنوان برگه و بر اساس سطح‌های انتخابی شماست. سفارش خودکار ثبت نمی‌شود.'}</small>
  </>;
}

export function OptionsIntelligence() {
  const auto = useRef(true);
  const [universe, setUniverse] = useState([]);
  const [selected, setSelected] = usePreference('timing-underlying', null);
  const legacy = ['توان'];
  const [kind, setKind] = usePreference('timing-type', 'both');
  const interval = 30;
  const [query, setQuery] = useState('');
  const [contract,setContract] = usePreference('timing-contract','');
  const [result, setResult] = useState(null);
  const [revision, setRevision] = useState(0);
  const choose = item => {
    auto.current=false;
    setSelected([item.underlying_code]);setKind(item.option_type);
    setContract(item.ins_code);setQuery('');
  };
  const ids = Array.isArray(selected) ? selected.slice(0,1) : [];
  const key = ids.join('|');
  useEffect(() => {
    const controller = new AbortController();
    let busy = false;
    async function update() {
      if (busy) return;
      busy = true;
      const params = new URLSearchParams({type: kind,view:'timing',contract});
      if (key) key.split('|').forEach(id => params.append('underlying', id));
      try {
        const response = await fetch('/api/options/scan?' + params, {signal: AbortSignal.any([controller.signal, AbortSignal.timeout(25000)]), cache: 'no-store'});
        const data = await response.json();
        if (controller.signal.aborted) return;
        if (!response.ok && !data.collector) throw Error('scan');
        if (Array.isArray(data.universe) && ['OBSERVED','STALE'].includes(data.status)) {
          setUniverse(data.universe);
          if (auto.current && !contract && data.screen?.items?.length && data.status==='OBSERVED') {
            choose(data.screen.items[0]);
          } else if (selected === null && data.universe.length) setSelected(data.universe.filter(s => legacy.includes(s.symbol)).map(s => s.code).slice(0,1));
        }
        setResult({key, kind, contract, data});
      } catch {
        if (!controller.signal.aborted) setResult({key, kind, contract, data: {status:'UNAVAILABLE', rows:[]}});
      } finally { busy = false; }
    }
    update();
    const timer = setInterval(update, ([30,60,300].includes(interval) ? interval : 60) * 1000);
    return () => { clearInterval(timer); controller.abort(); };
  }, [key, kind, contract, interval, revision, selected === null]);
  const data = result?.key === key && result?.kind === kind && result.contract === contract ? result.data : null;
  const rows = data?.rows ?? [];
  const [now,setNow] = useState(Date.now);
  useEffect(()=>{const timer=setInterval(()=>setNow(Date.now()),1000);return ()=>clearInterval(timer)},[]);
  const row = rows.find(r=>r.ins_code===contract && r.underlying_code===ids[0]);
  const stamp = data?.retrieved_at_utc || data?.collector?.retrieved_at_utc;
  const message = !data ? 'در حال دریافت داده‌ها…' :
    data.collector ? reasons[data.collector.reason] || 'آخرین داده بیش از ۱۵ دقیقه قدمت دارد.' :
    !['OBSERVED','STALE'].includes(data.status) ? 'درخواست زنجیره اختیار ناموفق بود. اتصال به سرویس را بررسی کن.' :
    !ids.length ? 'دارایی پایه را انتخاب کن.' :
    !rows.length ? 'قراردادی پیدا نشد. دارایی یا نوع قرارداد را تغییر بده.' :
    !row ? 'برای دیدن ارزیابی، یک قرارداد انتخاب کن. جمع‌آورنده همه قراردادهای واجد شرایط را در پس‌زمینه بررسی می‌کند.' : '';
  const normalize = s => s.replace(/ي/g,'ی').replace(/ك/g,'ک').replace(/[\s\u200c]/g,'');
  const choices = rows.filter(r=>normalize(r.symbol).includes(normalize(query)));
  return <section className="options-panel compact-chain timing" dir="rtl">
    <header className="chain-bar"><h1>زمان خرید و فروش اختیار</h1>
      <button onClick={()=>{setResult(null);setRevision(v=>v+1)}}>تازه‌سازی</button></header>
    <MarketScreen data={data} now={now} contract={contract} choose={choose}/>
    <div className="timing-grid" onChangeCapture={()=>{auto.current=false}}>
      <label>دارایی پایه<select value={ids[0]||''} onChange={e=>{setSelected(e.target.value?[e.target.value]:[]);setContract('');setQuery('')}}>
        <option value="">انتخاب دارایی</option>{universe.map(s=><option value={s.code} key={s.code}>{s.symbol}</option>)}</select></label>
      <label>نوع اختیار<select value={kind} onChange={e=>{setKind(e.target.value);setContract('');setQuery('')}}>
        <option value="both">همه</option><option value="call">خرید</option><option value="put">فروش</option></select></label>
      <label>قرارداد<select value={row?.ins_code||''} onChange={e=>setContract(e.target.value)}>
        <option value="">انتخاب قرارداد</option>{choices.map(r=><option key={r.ins_code} value={r.ins_code}>{r.symbol} · {formatReportedExpiry(r.expiry_raw)}</option>)}</select></label>
    </div>
    {rows.length>25 && <input type="search" aria-label="فیلتر قرارداد" placeholder="فیلتر فهرست قراردادها" value={query} onChange={e=>{auto.current=false;setQuery(e.target.value);setContract('')}}/>}
    <small>{stamp && <>آخرین دریافت <bdi>{formatPersianTehranTimestamp(stamp)}</bdi> · </>}بررسی هر ۳۰ ثانیه</small>
    {message ? <div className="timing-message" role="status"><strong>تصمیم در دسترس نیست</strong><p>{message}</p></div> :
      <Monitor key={keyFor(row)} data={data} row={row} now={now}/>}
  </section>;
}
