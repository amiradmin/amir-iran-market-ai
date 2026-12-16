import React, { useEffect, useState } from 'react';
import { usePreference } from './preferences';
import './options-intelligence.css';

export function OptionsIntelligence() {
  const [universe, setUniverse] = useState([]);
  const [selected, setSelected] = usePreference('options-symbols', ['توان', 'عیار', 'اطلس']);
  const [kind, setKind] = usePreference('options-type', 'both');
  const [interval, setIntervalSeconds] = usePreference('options-interval', 60);
  const [query, setQuery] = useState('');
  const [error, setError] = useState(false);
  const [result, setResult] = useState(null);
  const [revision, setRevision] = useState(0);
  const active = universe.filter(s => Array.isArray(selected) && selected.includes(s));
  const key = active.join('|');
  useEffect(() => {
    const controller = new AbortController();
    fetch('/api/watchlist', {signal: controller.signal, cache: 'no-store'})
      .then(r => { if (!r.ok) throw Error(); return r.json(); })
      .then(data => { if (!controller.signal.aborted) setUniverse(data); })
      .catch(() => { if (!controller.signal.aborted) setError(true); });
    return () => controller.abort();
  }, []);
  useEffect(() => {
    setResult(null);
    if (!key) return;
    const controller = new AbortController();
    let busy = false;
    async function update() {
      if (busy) return;
      busy = true;
      const params = new URLSearchParams({type: kind});
      key.split('|').forEach(s => params.append('symbol', s));
      try {
        const response = await fetch('/api/options/scan?' + params, {signal: AbortSignal.any([controller.signal, AbortSignal.timeout(25000)]), cache: 'no-store'});
        const data = await response.json();
        if (!controller.signal.aborted) setResult({key, kind, data});
      } catch {
        if (!controller.signal.aborted) setResult({key, kind, data: {status: 'UNAVAILABLE', rows: []}});
      } finally { busy = false; }
    }
    update();
    const timer = setInterval(update, ([30,60,300].includes(interval) ? interval : 60) * 1000);
    return () => { clearInterval(timer); controller.abort(); };
  }, [key, kind, interval, revision]);
  const data = result?.key === key && result?.kind === kind ? result.data : null;
  const rows = data?.rows ?? [];
  return <section id="options-intelligence" className="panel options-panel" dir="rtl">
    <div className="panel-heading"><h2>مرکز نوسان‌گیری اختیار معامله</h2><span>نسخه پژوهشی</span></div>
    <p>نمادهای پایه را انتخاب کنید. فقط قراردادهای احتمالی مرتبط بررسی می‌شوند؛ هیچ سفارش خودکاری ثبت نمی‌شود.</p>
    <div className="options-controls">
      <input aria-label="جستجوی نماد" placeholder="جستجوی نماد..." value={query} onChange={e => setQuery(e.target.value)} />
      <button onClick={() => setSelected(universe)}>انتخاب همه</button>
      <button onClick={() => setSelected([])}>حذف انتخاب‌ها</button>
      <span>{active.length} نماد انتخاب شده</span>
    </div>
    {error && <p role="alert">فهرست نمادها در دسترس نیست.</p>}
    <div className="options-symbols">{universe.filter(s => s.includes(query)).map(s =>
      <label key={s}><input type="checkbox" checked={active.includes(s)} onChange={e => setSelected(e.target.checked ? [...active,s] : active.filter(x => x !== s))}/>{s}</label>
    )}</div>
    <div className="options-controls">
      <label>نوع قرارداد <select value={kind} onChange={e => setKind(e.target.value)}><option value="both">هر دو</option><option value="call">اختیار خرید</option><option value="put">اختیار فروش</option></select></label>
      <label>فاصله اسکن <select value={interval} onChange={e => setIntervalSeconds(Number(e.target.value))}><option value={30}>۳۰ ثانیه</option><option value={60}>۱ دقیقه</option><option value={300}>۵ دقیقه</option></select></label>
      <button disabled={!active.length} onClick={() => setRevision(v => v+1)}>اسکن مجدد</button>
    </div>
    <p role="status">{!active.length ? 'نماد انتخاب کنید' : !data ? 'در حال دریافت داده' : data.status === 'OBSERVED' ? 'داده دریافت شد؛ هویت قرارداد تأیید نشده است' : data.status === 'STALE' ? 'داده قدیمی است' : 'داده در دسترس نیست'} — تصمیم معاملاتی: <bdi>NOT_READY</bdi></p>
    {data?.retrieved_at_utc && <p>زمان دریافت: <bdi>{data.retrieved_at_utc}</bdi></p>}
    <div className="options-table"><table><thead><tr>{['نماد پایه احتمالی','قرارداد احتمالی','نوع','آخرین قیمت (واحد تأیید نشده)','تعداد معاملات','وضعیت'].map(t => <th key={t}>{t}</th>)}</tr></thead>
      <tbody>{rows.map(r => <tr key={r.ins_code}><td>{r.underlying_candidate}</td><td>{r.symbol}</td><td>{r.option_type_candidate === 'call' ? 'خرید' : 'فروش'}</td><td>{r.last_price ?? '—'}</td><td>{r.trade_count ?? '—'}</td><td>تأیید نشده</td></tr>)}</tbody></table></div>
    {data && !rows.length && <p>قرارداد احتمالی یافت نشد؛ این به معنی نبود قرارداد فعال نیست.</p>}
    <p>رتبه‌بندی فرصت، قیمت اعمال، سررسید و سیگنال تا تأیید منبع اختصاصی آپشن و ارزیابی تاریخی غیرفعال هستند.</p>
  </section>;
}
