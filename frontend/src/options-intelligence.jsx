import {formatPersianTehranTimestamp,formatReportedExpiry} from './dates';
import React, { useEffect, useState } from 'react';
import { usePreference } from './preferences';
import './options-intelligence.css';
import './compact-market.css';
import { OptionsScenario } from './options-scenario';
import { OptionsKalman } from './options-kalman';

const blockers = {
  QUOTE: 'مظنه دوطرفه نامعتبر یا ناقص',
  SIZE: 'حجم خرید یا فروش نامعتبر',
  BASE: 'قیمت پایه موجود نیست یا زمان دریافت آن فاصله دارد',
  EXPIRY: 'سررسید گذشته یا نامشخص',
};

function Coverage({data, fmt}) {
  const report = data?.coverage;
  const total = data?.rows?.length;
  let message;
  if (!data) message = 'در حال بررسی داده‌ها…';
  else if (data.status !== 'OBSERVED' || report?.reason === 'CLOCK_OR_AGE')
    message = 'داده به‌روز در دسترس نیست.';
  else if (!total) message = 'یک دارایی پایه انتخاب کن یا فیلتر قراردادها را تغییر بده.';
  else if (!report || report.reason) message = 'بررسی تاریخچه در دسترس نیست.';
  return <section className="oi-block" aria-label="پوشش داده">
    <h3>پایش نوسان‌گیری · سیگنال غیرفعال</h3>
    {message ? <p>{message}</p> : <>
      <p>{fmt(report.usable)} از {fmt(total)} قرارداد، مظنه و حجم دوطرفه، سررسید گزارش‌شده و قیمت پایه نزدیک به زمان دریافت دارند.</p>
      {!!report.windows.length && <div className="oi-metrics">
        {report.windows.map(w => <div key={w.minutes} className="oi-metric">
          <span>{fmt(w.minutes)} دقیقه قبل</span>
          <strong>{w.snapshot_id == null ? 'بدون سابقه' : fmt(w.pairs)+' قرارداد مشترک'}</strong>
          <small>{w.repeated_payload ? 'پاسخ منبع تکراری است' : w.retrieved_at_utc ? formatPersianTehranTimestamp(w.retrieved_at_utc) : 'در بازه بررسی'}</small>
        </div>)}
      </div>}
      <details><summary>علت حذف و روش شمارش</summary>
        {Object.entries(report.counts).map(([key,count]) =>
          <p key={key}>{blockers[key]} · {fmt(count)}</p>)}
        <p>برای هر قرارداد فقط اولین علت ثبت می‌شود. آخرین دریافت در ۹۰ ثانیه منتهی به هر زمان هدف در همان روز تهران بررسی می‌شود. فاصله دریافت قیمت پایه و اختیار هم حداکثر ۹۰ ثانیه است.</p>
      </details>
    </>}
    <small>این شمارش فقط پوشش داده را نشان می‌دهد. زمان تغییر مظنه، امکان اجرای سفارش و دقت پیش‌بینی هنوز تأیید نشده‌اند.</small>
  </section>;
}

export function OptionsIntelligence() {
  const [universe, setUniverse] = useState([]);
  const [selected, setSelected] = usePreference('options-underlying-ids', null);
  const legacy = ['توان'];
  const [kind, setKind] = usePreference('options-type', 'both');
  const [interval, setIntervalSeconds] = usePreference('options-interval', 60);
  const [query, setQuery] = useState('');
  const [selectedOnly, setSelectedOnly] = useState(false);
  const [scenarioId, setScenarioId] = useState(null);
  const [symbolsOpen, setSymbolsOpen] = useState(false);
  const [result, setResult] = useState(null);
  const [revision, setRevision] = useState(0);
  const [page, setPage] = useState(1);
  const [savedPageSize, setPageSize] = usePreference('options-page-size', 25);
  const pageSize = [25,50,100].includes(savedPageSize) ? savedPageSize : 25;
  const ids = Array.isArray(selected) ? selected : [];
  const key = ids.join('|');
  useEffect(() => {
    const controller = new AbortController();
    let busy = false;
    async function update() {
      if (busy) return;
      busy = true;
      const params = new URLSearchParams({type: kind});
      if (key) key.split('|').forEach(id => params.append('underlying', id));
      try {
        const response = await fetch('/api/options/scan?' + params, {signal: AbortSignal.any([controller.signal, AbortSignal.timeout(25000)]), cache: 'no-store'});
        const data = await response.json();
        if (controller.signal.aborted) return;
        if (Array.isArray(data.universe) && ['OBSERVED','STALE'].includes(data.status)) {
          setUniverse(data.universe);
          if (selected === null && data.universe.length) setSelected(data.universe.filter(s => Array.isArray(legacy) && legacy.includes(s.symbol)).map(s => s.code));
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
  const pageCount = Math.max(1, Math.ceil(rows.length / pageSize));
  const currentPage = Math.min(page, pageCount);
  const offset = (currentPage - 1) * pageSize;
  const pageRows = rows.slice(offset, offset + pageSize);
  useEffect(() => { setPage(1); }, [key, kind, pageSize]);
  useEffect(() => { if (data && page > pageCount) setPage(pageCount); }, [data, page, pageCount]);
  const active = universe.filter(s => ids.includes(s.code));
  const normalize = s => s.replace(/ي/g,'ی').replace(/ك/g,'ک').replace(/[\s\u200c]/g,'');
  const number = new Intl.NumberFormat('fa-IR');
  const fmt = v => v == null ? '—' : number.format(v);
  const visibleSymbols = universe.filter(s => (!selectedOnly || ids.includes(s.code)) && normalize(s.symbol).includes(normalize(query)));
  const status = data?.status;
  const unavailable = data && !['OBSERVED','STALE'].includes(status);
  const old = status === 'STALE' || data?.coverage?.reason === 'CLOCK_OR_AGE';
  const empty = !data ? 'در حال دریافت داده‌ها…' : unavailable ? 'داده در دسترس نیست. دوباره تلاش کن.'
    : !active.length ? 'از فهرست دارایی‌ها یک نماد انتخاب کن.' : 'قراردادی با این فیلتر پیدا نشد.';
  const refresh = () => { setResult(null); setRevision(v=>v+1); };
  return <section id="options-intelligence" className="options-panel compact-chain" dir="rtl">
    <header className="chain-bar">
      <h1>دیده‌بان اختیار معامله</h1>
      <span role="status">{!data ? 'در حال دریافت…' : unavailable ? 'قطع ارتباط' : old ? 'داده قدیمی یا زمان نامعتبر' :
        'دریافت ' + formatPersianTehranTimestamp(data.retrieved_at_utc)}</span>
      <button onClick={refresh}>تازه‌سازی</button>
    </header>
    <div className="chain-bar">
      <button aria-expanded={symbolsOpen} onClick={()=>setSymbolsOpen(!symbolsOpen)}>
        {active.length ? active.slice(0,2).map(s=>s.symbol).join('، ') + (active.length>2 ? ' و '+fmt(active.length-2)+' دیگر' : '') : 'انتخاب دارایی'} ▾
      </button>
      <div className="chain-tabs" role="group" aria-label="نوع قرارداد">
        {[['both','همه'],['call','اختیار خرید'],['put','اختیار فروش']].map(([value,label])=>
          <button key={value} aria-pressed={kind===value} onClick={()=>setKind(value)}>{label}</button>)}
      </div>
      <span>{data && !unavailable && fmt(rows.length)+' قرارداد'}</span>
    </div>
    {symbolsOpen && <section className="chain-picker">
      <div className="chain-bar">
        <input type="search" aria-label="جستجوی دارایی" placeholder="جستجوی دارایی" value={query} onChange={e=>setQuery(e.target.value)}/>
        <label><input type="checkbox" checked={selectedOnly} onChange={e=>setSelectedOnly(e.target.checked)}/> فقط انتخاب‌شده‌ها</label>
        <button onClick={()=>setSelected([])}>پاک کردن</button>
        <button onClick={()=>setSymbolsOpen(false)}>بستن</button>
      </div>
      <div className="options-symbols">{visibleSymbols.map(s=>
        <label key={s.code}><input type="checkbox" checked={ids.includes(s.code)} disabled={ids.length>=500&&!ids.includes(s.code)}
          onChange={e=>setSelected(e.target.checked?[...ids,s.code]:ids.filter(id=>id!==s.code))}/> {s.symbol}</label>)}
        {!visibleSymbols.length && 'نمادی پیدا نشد.'}</div>
    </section>}
    <details className="chain-status">
      <summary>سیگنال غیرفعال · {old ? 'زمان داده معتبر نیست' : unavailable ? 'داده در دسترس نیست' : 'تازگی مظنه‌ها تأیید نشده'} · بررسی داده‌ها</summary>
      <Coverage data={data} fmt={fmt}/>
      <label>دریافت خودکار هر <select value={interval} onChange={e=>setIntervalSeconds(Number(e.target.value))}>
        {[30,60,300].map(n=><option key={n} value={n}>{fmt(n)} ثانیه</option>)}</select></label>
    </details>
    {!pageRows.length ? <p className="chain-empty" role="status">{empty}</p> : <>
      <div className="chain-scroll">
        <table aria-label="زنجیره اختیار معامله">
          <thead><tr>{['قرارداد','اعمال','سررسید','تقاضا','عرضه','شکاف','بررسی'].map(t=><th key={t}>{t}</th>)}</tr></thead>
          <tbody>{pageRows.map(r=><React.Fragment key={r.ins_code}>
            <tr className="chain-row">
              <th scope="row">{r.symbol}<small>{r.underlying} · {r.option_type==='call'?'خرید':'فروش'}</small></th>
              <td>{fmt(r.strike_price)}</td><td><bdi>{formatReportedExpiry(r.expiry_raw)}</bdi></td>
              <td className="oi-bid">{Number(r.bid)>0?fmt(r.bid):'—'}</td>
              <td className="oi-ask">{Number(r.ask)>0?fmt(r.ask):'—'}</td>
              <td>{r.quality?.spread_fraction==null?'—':fmt(Number((100*r.quality.spread_fraction).toFixed(2)))+'٪'}</td>
              <td><button aria-expanded={scenarioId===r.ins_code} onClick={()=>setScenarioId(scenarioId===r.ins_code?null:r.ins_code)}>
                {scenarioId===r.ins_code?'بستن':'جزئیات'}</button></td>
            </tr>
            {scenarioId===r.ins_code && <tr className="chain-detail"><td colSpan={7}>
              <p>{r.coverage_issue && blockers[r.coverage_issue]+" · "} آخرین معامله {fmt(r.quality?.last_trade_price)} · حجم تقاضا {fmt(r.bid_size)} · حجم عرضه {fmt(r.ask_size)} · تعداد معاملات {fmt(r.trade_count)}</p>
              <details><summary>هشدارهای منبع</summary>{r.quality?.flags?.map(f=><div key={f}><bdi>{f}</bdi></div>)}</details>
              <OptionsScenario row={r} onClose={()=>setScenarioId(null)}/>
            </td></tr>}
          </React.Fragment>)}</tbody>
        </table>
      </div>
      <footer className="chain-bar">
        <span>قیمت‌ها در واحد خام منبع</span>
        {pageCount>1 && <><button disabled={currentPage<=1} onClick={()=>setPage(currentPage-1)}>قبلی</button>
          {fmt(currentPage)} از {fmt(pageCount)}
          <button disabled={currentPage>=pageCount} onClick={()=>setPage(currentPage+1)}>بعدی</button></>}
        <select aria-label="تعداد در صفحه" value={pageSize} onChange={e=>setPageSize(Number(e.target.value))}>
          {[25,50,100].map(n=><option key={n} value={n}>{fmt(n)} ردیف</option>)}</select>
      </footer>
    </>}
    {!!active.length && !unavailable && <details><summary>نمودار دارایی پایه</summary>
      <OptionsKalman symbols={data?.universe?.filter(s=>ids.includes(s.code))??[]}/>
    </details>}
  </section>;
}
