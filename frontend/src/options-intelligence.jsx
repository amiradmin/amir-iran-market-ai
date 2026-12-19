import {formatPersianDate,formatPersianTehranTimestamp,formatReportedExpiry} from './dates';
import React, { useEffect, useState } from 'react';
import { usePreference } from './preferences';
import './options-intelligence.css';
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
  const [legacy] = usePreference('options-symbols', ['توان','عیار','اطلس']);
  const [kind, setKind] = usePreference('options-type', 'both');
  const [interval, setIntervalSeconds] = usePreference('options-interval', 60);
  const [query, setQuery] = useState('');
  const [selectedOnly, setSelectedOnly] = useState(false);
  const [scenarioId, setScenarioId] = useState(null);
  const [symbolsOpen, setSymbolsOpen] = usePreference('options-symbol-picker-open', true);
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
  const scenarioRow = rows.find(r=>r.ins_code===scenarioId);
  const quoteCount = rows.filter(r => r.quality?.spread_fraction != null).length;
  return <section id="options-intelligence" className="panel options-panel" dir="rtl">
    <header className="oi-header">
      <div><span className="oi-eyebrow" dir="ltr">OPTIONS INTELLIGENCE / RESEARCH</span><h2>مرکز نوسان‌گیری اختیار معامله</h2><p>انتخاب دارایی پایه، بررسی قراردادها و ارزیابی کیفیت داده برای معامله دستی</p></div>
      <span className="oi-state" data-state={status || 'loading'} role="status"><i/>{!data ? 'در حال دریافت' : status === 'OBSERVED' ? 'داده دریافت شد' : status === 'STALE' ? 'داده قدیمی' : 'منبع در دسترس نیست'}</span>
    </header>
    <Coverage data={data} fmt={fmt} />
    <div className="oi-metrics">
      {[
        ['نمادهای بازار', data?.universe ? fmt(universe.length) : '—', 'دارایی پایه'],
        ['کل قراردادها', fmt(data?.contract_count), 'زنجیره اختیار معامله'],
        ['قراردادهای منطبق', data ? fmt(rows.length) : '—', fmt(active.length)+' نماد انتخاب‌شده'],
        ['مظنه دوطرفه', data ? fmt(quoteCount) : '—', 'بدون تأیید تازگی مظنه']
      ].map(([label,value,note]) => <div className="oi-metric" key={label}><span>{label}</span><strong>{value}</strong><small>{note}</small></div>)}
    </div>
    <section className="oi-block">
      <div className="oi-section-head"><div><span className="oi-eyebrow">۰۱ / دیده‌بان</span><h3>دارایی‌های پایه</h3></div><button type="button" className="oi-button" aria-expanded={symbolsOpen} aria-controls="oi-symbol-picker" onClick={()=>setSymbolsOpen(v=>!v)}>{symbolsOpen ? 'جمع کردن −' : 'انتخاب نمادها +'}</button></div>
      <div className="oi-selected" aria-label="نمادهای انتخاب‌شده">{active.length ? active.map(s=><button type="button" className="oi-chip" key={s.code} aria-label={'حذف '+s.symbol} onClick={()=>setSelected(ids.filter(x=>x!==s.code))}>{s.symbol}<span aria-hidden="true">×</span></button>) : <span>هنوز نمادی انتخاب نشده است.</span>}</div>
      {ids.length > active.length && <p className="oi-muted">برخی انتخاب‌های ذخیره‌شده در فهرست فعلی نیستند و حفظ شده‌اند.</p>}
      {symbolsOpen && <div id="oi-symbol-picker">
        <div className="options-controls">
          <input type="search" aria-label="جستجوی نماد" placeholder="جستجوی نماد..." value={query} onChange={e=>setQuery(e.target.value)}/>
          <button type="button" className="oi-button" onClick={()=>setSelected([...new Set([...ids,...universe.map(s=>s.code)])])}>انتخاب همه</button>
          <button type="button" className="oi-button" onClick={()=>setSelected([])}>پاک کردن</button>
          <label className="oi-check"><input type="checkbox" checked={selectedOnly} onChange={e=>setSelectedOnly(e.target.checked)}/> فقط انتخاب‌شده‌ها</label>
        </div>
        <div className="options-symbols">{visibleSymbols.map(s=><label key={s.code} className={ids.includes(s.code)?'is-selected':''}><input type="checkbox" checked={ids.includes(s.code)} onChange={e=>setSelected(e.target.checked?[...ids,s.code]:ids.filter(x=>x!==s.code))}/><strong>{s.symbol}</strong><small>{fmt(s.count)}</small></label>)}</div>
        {!visibleSymbols.length && <p className="oi-muted">نمادی برای نمایش وجود ندارد.</p>}
      </div>}
    </section>
    <OptionsKalman symbols={data?.universe?.filter(s=>ids.includes(s.code))??[]}/>
    <details className="oi-block oi-explainer"><summary>نوسان تاریخی دارایی‌های منتخب · HV / EWMA</summary>
      <p>برآورد پژوهشی سالانه بر اساس ۲۵۲ جلسه فرضی؛ تقویم و تازگی تاریخچه تأیید نشده است.</p>
      <div className="options-table"><table><thead><tr>{['نماد','جلسات پیوسته','آخرین جلسه','HV10','HV20','HV60','EWMA'].map(t=><th key={t} scope="col">{t}</th>)}</tr></thead><tbody>
      {active.map(s=>{const v=s.volatility;return <tr key={s.code}><th scope="row">{s.symbol}</th><td>{fmt(v?.continuous_sessions)}</td><td>{formatPersianDate(v?.last_session)}</td>{['hv10','hv20','hv60','ewma'].map(k=><td key={k}>{v?.[k]==null?'—':fmt((v[k]*100).toFixed(2))+'٪'}</td>)}</tr>})}
      </tbody></table></div>
    </details>
    <section className="oi-block">
      <div className="oi-section-head"><div><span className="oi-eyebrow">۰۲ / زنجیره اختیار</span><h3>قراردادهای منتخب</h3></div><button type="button" className="oi-button oi-primary" onClick={()=>setRevision(v=>v+1)}>↻ به‌روزرسانی</button></div>
      <div className="options-controls oi-toolbar">
        <div className="oi-segment" role="group" aria-label="نوع قرارداد">{[['both','همه'],['call','اختیار خرید'],['put','اختیار فروش']].map(([value,label])=><button type="button" key={value} aria-pressed={kind===value} onClick={()=>setKind(value)}>{label}</button>)}</div>
        <label>به‌روزرسانی نمایش <select value={interval} onChange={e=>setIntervalSeconds(Number(e.target.value))}><option value={30}>۳۰ ثانیه</option><option value={60}>۱ دقیقه</option><option value={300}>۵ دقیقه</option></select></label>
        <label>تعداد در صفحه <select value={pageSize} onChange={e=>setPageSize(Number(e.target.value))}>{[25,50,100].map(n=><option key={n} value={n}>{fmt(n)}</option>)}</select></label>
      </div>
      <div className="oi-notice"><strong>تصمیم معاملاتی: <bdi>NOT_READY</bdi></strong><span>تازگی مظنه‌ها و شرایط اجرای معامله تأیید نشده‌اند. قیمت‌ها در واحد خام منبع هستند.</span>{data?.retrieved_at_utc && <small>دریافت: <bdi>{formatPersianTehranTimestamp(data.retrieved_at_utc)}</bdi> (تهران) · رکوردهای ردشده: {fmt(data.rejected)}</small>}</div>
      <div className="options-table" tabIndex={0} role="region" aria-label="جدول قراردادهای اختیار معامله"><table><thead><tr>{['نماد پایه','قرارداد','نوع','اعمال','سررسید شمسی (فرضی)','روز باقی‌مانده','آخرین معامله','تقاضا','عرضه','معاملات','سررسید','اسپرد','کیفیت داده','تحلیل'].map(t=><th scope="col" key={t}>{t}</th>)}</tr></thead>
      <tbody>{pageRows.map(r=><tr key={r.ins_code}><td>{r.underlying}</td><th scope="row">{r.symbol}</th><td><span className={'oi-type '+r.option_type}>{r.option_type==='call'?'خرید':'فروش'}</span></td><td>{fmt(r.strike_price)}</td><td><bdi title={'مقدار خام منبع: '+(r.expiry_raw??'—')}>{formatReportedExpiry(r.expiry_raw)}</bdi></td><td>{fmt(r.days_remaining_raw)}</td><td>{fmt(r.quality?.last_trade_price)}</td><td className="oi-bid">{fmt(r.bid)}</td><td className="oi-ask">{fmt(r.ask)}</td><td>{fmt(r.trade_count)}</td><td>{r.expiry_status==='REPORTED_EXPIRED'?'منقضی طبق منبع':r.expiry_status==='REPORTED_UNEXPIRED'?'منقضی نشده طبق منبع':'نامشخص'}</td><td>{r.quality?.spread_fraction==null?'—':fmt((100*r.quality.spread_fraction).toFixed(2))+'٪'}</td><td>{r.quality?.flags?.length ? <details className="oi-flags"><summary>{fmt(r.quality.flags.length + (r.coverage_issue ? 1 : 0))} هشدار</summary><ul>{r.coverage_issue && <li>{blockers[r.coverage_issue]}</li>}{r.quality.flags.map(f=><li key={f}><bdi>{f}</bdi></li>)}</ul></details> : '—'}</td><td><button type="button" onClick={()=>setScenarioId(r.ins_code)}>جزئیات</button></td></tr>)}</tbody></table></div>
      {rows.length>0 && <nav className="options-pagination" aria-label="صفحه‌های قراردادهای اختیار معامله"><button type="button" disabled={currentPage===1} onClick={()=>setPage(1)}>اول</button><button type="button" disabled={currentPage===1} onClick={()=>setPage(currentPage-1)}>قبلی</button><span aria-live="polite">صفحه {fmt(currentPage)} از {fmt(pageCount)} · {fmt(offset+1)} تا {fmt(Math.min(offset+pageSize,rows.length))} از {fmt(rows.length)}</span><button type="button" disabled={currentPage===pageCount} onClick={()=>setPage(currentPage+1)}>بعدی</button><button type="button" disabled={currentPage===pageCount} onClick={()=>setPage(pageCount)}>آخر</button></nav>}
      {!rows.length && <p className="oi-empty">{!data?'در حال دریافت قراردادها…':!ids.length?'نمادهای موردنظر را انتخاب کنید.':'قراردادی در داده موجود با این فیلتر یافت نشد.'}</p>}
      {scenarioRow && <OptionsScenario row={scenarioRow} onClose={()=>setScenarioId(null)}/>}
      <details className="oi-explainer"><summary>راهنمای کیفیت داده و محدودیت‌ها</summary><p>قیمت آخر بدون معامله گزارش‌شده نمایش داده نمی‌شود. اسپرد از دو مظنه معتبر محاسبه می‌شود؛ عدم انقضا به معنای قابل معامله بودن نیست. رتبه‌بندی و سیگنال تا تأیید داده و ارزیابی تاریخی غیرفعال هستند. هیچ سفارش خودکاری ثبت نمی‌شود.</p></details>
    </section>
  </section>;
}
