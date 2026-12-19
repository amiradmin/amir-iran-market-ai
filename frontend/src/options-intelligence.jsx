import {formatPersianTehranTimestamp,formatReportedExpiry} from './dates';
import React, { useEffect, useState } from 'react';
import { usePreference } from './preferences';
import './options-intelligence.css';
import './compact-market.css';
import { alerts, evaluate, keyFor, observe, usable } from './timing.mjs';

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

function Monitor({data,row,now}) {
  const id = keyFor(row);
  const [state,setState] = usePreference('timing-history:'+id,{});
  const [levels,setLevels] = usePreference('timing-alerts:'+id,{});
  const valid = usable(data,row,now);
  useEffect(()=>{
    if (valid) setState(prev=>observe(prev,data,row,Date.now()));
  },[data,row,valid]);
  const invalid = +levels.stop>0 && +levels.target>0 && +levels.stop>=+levels.target;
  const hits = valid && !invalid ? alerts(row,levels) : [];
  const headline = hits.join(' · ');
  useEffect(()=>{
    if (!headline) return;
    const original = document.title;
    document.title = row.symbol+' · '+headline;
    return ()=>{document.title=original};
  },[headline,row.symbol]);
  const metrics = evaluate(state);
  const pending = state.pending;
  const current = valid && metrics.show && pending && now<pending.due &&
    state.last?.id===data.snapshot_id;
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
      <h2>پیش‌بینی ۱۵ دقیقه‌ای تقاضا</h2>
      {current ? <p>تغییر آزمایشی نسبت به تقاضای {fmt(pending.origin.bid)} تا <bdi>{formatPersianTehranTimestamp(new Date(pending.due).toISOString())}</bdi> برابر <bdi>{percent(pending.change)}</bdi> است.</p> :
        <p>{!metrics.enough ? 'برای ارزیابی حداقل ۳۰ نمونه در ۵ روز با داده کافی لازم است.' : !metrics.show ? 'خطای مدل از فرض قیمت ثابت کمتر نشده است.' : 'در انتظار نمونه معتبر بعدی'}</p>}
      <details><summary>{fmt(metrics.n)} نتیجه در {fmt(metrics.days)} روز · روش ارزیابی</summary>
        <p>نصف تغییر نسبی تقاضا در ۵ تا ۷ دقیقه گذشته برای ۱۵ دقیقه بعد ثبت می‌شود. خطای مطلق میانگین مدل {percent(metrics.error)} و مبنای قیمت ثابت {percent(metrics.baseline)} است.</p>
        <p>نمونه‌ها فقط هنگام باز بودن این صفحه برای همین قرارداد در مرورگر ذخیره می‌شوند. تعداد نتایج از دست‌رفته {fmt(state.missed||0)} است. اگر این تعداد از یک پنجم نتایج ثبت‌شده بیشتر شود، پیش‌بینی نمایش داده نمی‌شود.</p>
        <p>این آزمون بر اساس زمان دریافت است. قیمت قابل اجرا، هزینه‌ها و سود را پیش‌بینی نمی‌کند.</p>
      </details>
    </section>
    <h2>هشدارهای من</h2>
    <div className="timing-grid">{[['entry','سقف خرید'],['target','هدف فروش'],['stop','حد ضرر']].map(([key,title])=>
      <label key={key}>{title}<input type="number" min="0" step="any" placeholder="اختیاری" value={levels[key]??''}
        onChange={e=>setLevels({...levels,[key]:e.target.value})}/></label>)}</div>
    <small>{invalid?'حد ضرر باید پایین‌تر از هدف باشد.': 'هشدار فقط در همین صفحه و عنوان برگه و بر اساس سطح‌های انتخابی شماست. سفارش خودکار ثبت نمی‌شود.'}</small>
  </>;
}

export function OptionsIntelligence() {
  const [universe, setUniverse] = useState([]);
  const [selected, setSelected] = usePreference('timing-underlying', null);
  const legacy = ['توان'];
  const [kind, setKind] = usePreference('timing-type', 'both');
  const interval = 30;
  const [query, setQuery] = useState('');
  const [contract,setContract] = usePreference('timing-contract','');
  const [result, setResult] = useState(null);
  const [revision, setRevision] = useState(0);
  const ids = Array.isArray(selected) ? selected.slice(0,1) : [];
  const key = ids.join('|');
  useEffect(() => {
    const controller = new AbortController();
    let busy = false;
    async function update() {
      if (busy) return;
      busy = true;
      const params = new URLSearchParams({type: kind,view:'timing'});
      if (key) key.split('|').forEach(id => params.append('underlying', id));
      try {
        const response = await fetch('/api/options/scan?' + params, {signal: AbortSignal.any([controller.signal, AbortSignal.timeout(25000)]), cache: 'no-store'});
        const data = await response.json();
        if (controller.signal.aborted) return;
        if (!response.ok && !data.collector) throw Error('scan');
        if (Array.isArray(data.universe) && ['OBSERVED','STALE'].includes(data.status)) {
          setUniverse(data.universe);
          if (selected === null && data.universe.length) setSelected(data.universe.filter(s => legacy.includes(s.symbol)).map(s => s.code).slice(0,1));
        }
        setResult({key, kind, data});
      } catch {
        if (!controller.signal.aborted) setResult({key, kind, data: {status:'UNAVAILABLE', rows:[]}});
      } finally { busy = false; }
    }
    update();
    const timer = setInterval(update, ([30,60,300].includes(interval) ? interval : 60) * 1000);
    return () => { clearInterval(timer); controller.abort(); };
  }, [key, kind, interval, revision, selected === null]);
  const data = result?.key === key && result?.kind === kind ? result.data : null;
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
    !row ? 'برای بررسی زمان ورود و خروج، قرارداد را انتخاب کن.' : '';
  const normalize = s => s.replace(/ي/g,'ی').replace(/ك/g,'ک').replace(/[\s\u200c]/g,'');
  const choices = rows.filter(r=>normalize(r.symbol).includes(normalize(query)));
  return <section className="options-panel compact-chain timing" dir="rtl">
    <header className="chain-bar"><h1>زمان خرید و فروش اختیار</h1>
      <button onClick={()=>{setResult(null);setRevision(v=>v+1)}}>تازه‌سازی</button></header>
    <div className="timing-grid">
      <label>دارایی پایه<select value={ids[0]||''} onChange={e=>{setSelected(e.target.value?[e.target.value]:[]);setContract('');setQuery('')}}>
        <option value="">انتخاب دارایی</option>{universe.map(s=><option value={s.code} key={s.code}>{s.symbol}</option>)}</select></label>
      <label>نوع اختیار<select value={kind} onChange={e=>{setKind(e.target.value);setContract('');setQuery('')}}>
        <option value="both">همه</option><option value="call">خرید</option><option value="put">فروش</option></select></label>
      <label>قرارداد<select value={row?.ins_code||''} onChange={e=>setContract(e.target.value)}>
        <option value="">انتخاب قرارداد</option>{choices.map(r=><option key={r.ins_code} value={r.ins_code}>{r.symbol} · {formatReportedExpiry(r.expiry_raw)}</option>)}</select></label>
    </div>
    {rows.length>25 && <input type="search" aria-label="فیلتر قرارداد" placeholder="فیلتر فهرست قراردادها" value={query} onChange={e=>{setQuery(e.target.value);setContract('')}}/>}
    <small>{stamp && <>آخرین دریافت <bdi>{formatPersianTehranTimestamp(stamp)}</bdi> · </>}بررسی هر ۳۰ ثانیه</small>
    {message ? <div className="timing-message" role="status"><strong>تصمیم در دسترس نیست</strong><p>{message}</p></div> :
      <Monitor key={keyFor(row)} data={data} row={row} now={now}/>}
  </section>;
}
