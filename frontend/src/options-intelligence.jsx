import React, { useEffect, useState } from 'react';
import { usePreference } from './preferences';
import './options-intelligence.css';

export function OptionsIntelligence() {
  const [universe, setUniverse] = useState([]);
  const [selected, setSelected] = usePreference('options-underlying-ids', null);
  const [legacy] = usePreference('options-symbols', ['توان','عیار','اطلس']);
  const [kind, setKind] = usePreference('options-type', 'both');
  const [interval, setIntervalSeconds] = usePreference('options-interval', 60);
  const [query, setQuery] = useState('');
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
  return <section id="options-intelligence" className="panel options-panel" dir="rtl">
    <div className="panel-heading"><h2>مرکز نوسان‌گیری اختیار معامله</h2><span>نسخه پژوهشی</span></div>
    <p>نمادهای پایه از زنجیره اختیار معامله کل بازار دریافت می‌شوند؛ هیچ سفارش خودکاری ثبت نمی‌شود.</p>
    <div className="options-controls">
      <input aria-label="جستجوی نماد" placeholder="جستجوی نماد..." value={query} onChange={e => setQuery(e.target.value)}/>
      <button onClick={() => setSelected([...new Set([...ids,...universe.map(s => s.code)])])}>انتخاب همه</button>
      <button onClick={() => setSelected([])}>حذف انتخاب‌ها</button>
      <span>{active.length} انتخاب از {universe.length} نماد مشاهده‌شده</span>
      <span>کل قراردادها: {data?.contract_count ?? '—'}</span>
    </div>
    {ids.length > active.length && <p>برخی انتخاب‌های ذخیره‌شده در فهرست فعلی نیستند و حفظ شده‌اند.</p>}
    <div className="options-symbols">{universe.filter(s => normalize(s.symbol).includes(normalize(query))).map(s =>
      <label key={s.code}><input type="checkbox" checked={ids.includes(s.code)} onChange={e => setSelected(e.target.checked ? [...ids,s.code] : ids.filter(x => x !== s.code))}/>{s.symbol} ({s.count})</label>
    )}</div>
    <div className="options-controls">
      <label>نوع قرارداد <select value={kind} onChange={e => setKind(e.target.value)}><option value="both">هر دو</option><option value="call">اختیار خرید</option><option value="put">اختیار فروش</option></select></label>
      <label>فاصله اسکن <select value={interval} onChange={e => setIntervalSeconds(Number(e.target.value))}><option value={30}>۳۰ ثانیه</option><option value={60}>۱ دقیقه</option><option value={300}>۵ دقیقه</option></select></label>
      <button onClick={() => setRevision(v => v+1)}>اسکن مجدد</button>
    </div>
    <p role="status">{!data ? 'در حال دریافت داده' : data.status === 'OBSERVED' ? 'داده منبع دریافت شد؛ تازگی معاملات تأیید نشده (داده ذخیره‌شده)' : data.status === 'STALE' ? 'داده ذخیره‌شده قدیمی است' : 'منبع اختیار معامله در دسترس نیست'} — تصمیم معاملاتی: <bdi>NOT_READY</bdi></p>
    {data?.retrieved_at_utc && <p>زمان دریافت: <bdi>{data.retrieved_at_utc}</bdi> | رکوردهای ردشده: {data.rejected}</p>}
    <div className="options-controls">
      <p>قراردادهای منطبق: {rows.length} | قیمت‌ها در واحد خام منبع هستند.</p>
      <label>تعداد در هر صفحه <select value={pageSize} onChange={e => setPageSize(Number(e.target.value))}><option value={25}>۲۵</option><option value={50}>۵۰</option><option value={100}>۱۰۰</option></select></label>
    </div>
    <div className="options-table"><table><thead><tr>{['نماد پایه','قرارداد','نوع','اعمال','سررسید خام','روز باقی‌مانده','آخرین قیمت','خرید','فروش','معاملات','وضعیت سررسید','اسپرد','کیفیت داده'].map(t => <th key={t}>{t}</th>)}</tr></thead>
      <tbody>{pageRows.map(r => <tr key={r.ins_code}><td>{r.underlying}</td><td>{r.symbol}</td><td>{r.option_type === 'call' ? 'خرید' : 'فروش'}</td>{[r.strike_price,r.expiry_raw,r.days_remaining_raw,r.quality?.last_trade_price,r.bid,r.ask,r.trade_count].map((v,i)=><td key={i}>{v ?? '—'}</td>)}<td>{r.expiry_status === 'REPORTED_EXPIRED' ? 'منقضی طبق منبع' : r.expiry_status === 'REPORTED_UNEXPIRED' ? 'منقضی نشده طبق منبع' : 'نامشخص'}</td><td>{r.quality?.spread_fraction == null ? '—' : (100*r.quality.spread_fraction).toFixed(2)+'%'}</td><td><bdi>{r.quality?.flags?.join(', ') || '—'}</bdi></td></tr>)}</tbody></table></div>
    {rows.length > 0 && <nav className="options-pagination" aria-label="صفحه‌های قراردادهای اختیار معامله">
      <button type="button" disabled={currentPage === 1} onClick={() => setPage(1)}>اول</button>
      <button type="button" disabled={currentPage === 1} onClick={() => setPage(currentPage - 1)}>قبلی</button>
      <span aria-live="polite">صفحه {currentPage} از {pageCount} | نمایش {offset + 1} تا {Math.min(offset + pageSize, rows.length)} از {rows.length}</span>
      <button type="button" disabled={currentPage === pageCount} onClick={() => setPage(currentPage + 1)}>بعدی</button>
      <button type="button" disabled={currentPage === pageCount} onClick={() => setPage(pageCount)}>آخر</button>
    </nav>}
    {data && !rows.length && <p>{!ids.length ? 'نمادهای موردنظر را انتخاب کنید.' : 'قراردادی در داده موجود با این فیلتر یافت نشد.'}</p>}
    <p>قیمت آخر بدون معامله گزارش‌شده نمایش داده نمی‌شود. اسپرد فقط از دو مظنه معتبر محاسبه می‌شود؛ تازگی مظنه‌ها تأیید نشده است. عدم انقضا به معنای قابل معامله بودن نیست. رتبه‌بندی و سیگنال تا تأیید داده و ارزیابی تاریخی غیرفعال هستند.</p>
  </section>;
}
