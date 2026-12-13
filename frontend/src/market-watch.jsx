import React, { useEffect, useState } from 'react';
import { formatPersianDate, formatPersianUtcTimestamp } from './dates';

const counts = new Intl.NumberFormat('fa-IR');
const prices = new Intl.NumberFormat('fa-IR', { maximumFractionDigits: 2 });
const changes = new Intl.NumberFormat('fa-IR', {
  style: 'percent', signDisplay: 'exceptZero', maximumFractionDigits: 2,
});
const flowLabels = { 1: 'بورس تهران', 2: 'فرابورس' };

function display(value, formatter = counts) {
  return value == null ? '—' : formatter.format(value);
}

export function MarketWatch() {
  const [query, setQuery] = useState('');
  const [flow, setFlow] = useState('');
  const [sort, setSort] = useState('trades');
  const [page, setPage] = useState(1);
  const [filters, setFilters] = useState([]);
  const [result, setResult] = useState(undefined);
  const [requestNumber, setRequestNumber] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    const params = new URLSearchParams({ q: query.trim(), sort, page: String(page) });
    if (flow) params.set('flow', flow);

    const update = async () => {
      try {
        const signal = AbortSignal.any([controller.signal, AbortSignal.timeout(22000)]);
        const response = await fetch(`/api/market/watch?${params}`, { signal, cache: 'no-store' });
        if (!response.ok) throw new Error('Market snapshot unavailable');
        const data = await response.json();
        if (!controller.signal.aborted) {
          setResult(data);
          setFilters(data.flows);
        }
      } catch {
        if (!controller.signal.aborted) setResult(null);
      }
    };
    const pending = setTimeout(update, 250);
    const interval = setInterval(update, 60000);
    return () => {
      clearTimeout(pending);
      clearInterval(interval);
      controller.abort();
    };
  }, [flow, page, query, requestNumber, sort]);

  const changeFilter = (setter) => (event) => {
    setResult(undefined);
    setPage(1);
    setter(event.target.value);
  };

  const changePage = (nextPage) => {
    setResult(undefined);
    setPage(nextPage);
  };

  return (
    <section className="panel full-market" aria-labelledby="market-wide-title">
      <div className="panel-heading">
        <h2 id="market-wide-title">دیده‌بان سراسری بازار</h2>
        <a className="source-label" href={result?.source_url ?? 'https://cdn.tsetmc.com/api/ClosingPrice/GetMarketWatch'}><bdi dir="ltr">TSETMC ↗</bdi></a>
      </div>
      <div className="full-market-meta">
        <div aria-live="polite">
          {result && <>
            <strong>{counts.format(result.snapshot_instruments)} نماد دریافتی</strong>
            <span>دریافت: <time dateTime={result.retrieved_at_utc} dir="ltr">{formatPersianUtcTimestamp(result.retrieved_at_utc)}</time> <bdi dir="ltr">UTC</bdi></span>
          </>}
          {result?.status === 'STALE' && <p className="readiness-code">دادهٔ ذخیره‌شده · دریافت نسخهٔ تازه ناموفق بود</p>}
        </div>
        <button className="refresh-button" type="button" onClick={() => setRequestNumber((previous) => previous + 1)}>به‌روزرسانی</button>
      </div>
      <div className="full-market-filters">
        <label>جست‌وجوی نماد یا نام<input type="search" value={query} onChange={changeFilter(setQuery)} maxLength={100} /></label>
        <label>بازار<select value={flow} onChange={changeFilter(setFlow)}>
          <option value="">همهٔ گروه‌های دریافتی</option>
          {filters.map((code) => <option value={code} key={code}>{flowLabels[code] ?? `گروه ${counts.format(code)} منبع`}</option>)}
        </select></label>
        <label>مرتب‌سازی<select value={sort} onChange={changeFilter(setSort)}>
          <option value="trades">بیشترین تعداد معامله</option>
          <option value="symbol">نام نماد</option>
        </select></label>
      </div>
      <p className="full-market-note">زمان دریافت، تازگی معامله را تأیید نمی‌کند. قیمت‌ها در مقیاس خام منبع و حجم در تعداد واحد هر ابزار نمایش داده می‌شوند.</p>
      {result === undefined && <p className="empty-state" role="status">در حال دریافت دادهٔ بازار…</p>}
      {result === null && <p className="empty-state" role="status">دریافت دادهٔ بازار ناموفق بود. دوباره به‌روزرسانی کنید.</p>}
      {result && (result.rows.length ? (
        <div className="full-market-scroll" tabIndex={0} role="region" aria-label="جدول قابل پیمایش نمادهای بازار">
          <table className="history-table">
            <thead><tr>{['نماد', 'آخرین قیمت', 'قیمت پایانی', 'تغییر آخرین قیمت', 'حجم', 'تعداد معاملات', 'زمان منبع'].map((label) => <th key={label} scope="col">{label}</th>)}</tr></thead>
            <tbody>{result.rows.map((row) => (
              <tr key={row.ins_code}>
                <th scope="row">
                  <a href={`https://www.tsetmc.com/instInfo/${row.ins_code}`}>{row.symbol}</a>
                  <small>{row.name}</small>
                </th>
                <td>{display(row.last_price, prices)}</td>
                <td>{display(row.closing_price, prices)}</td>
                <td className={row.last_change > 0 ? 'market-up' : row.last_change < 0 ? 'market-down' : undefined}><bdi>{display(row.last_change, changes)}</bdi></td>
                <td>{display(row.volume)}</td>
                <td>{display(row.trade_count)}</td>
                <td>{row.source_date && <time dateTime={row.source_date} dir="ltr">{formatPersianDate(row.source_date)} </time>}<bdi dir="ltr">{row.source_time ?? '—'}</bdi></td>
              </tr>
            ))}</tbody>
          </table>
        </div>
      ) : <p className="empty-state" role="status">نمادی با این فیلترها پیدا نشد.</p>)}
      {result && <nav className="full-market-pagination" aria-label="صفحه‌های دیده‌بان">
        <button type="button" onClick={() => changePage(result.page - 1)} disabled={result.page === 1}>قبلی</button>
        <span>صفحهٔ {counts.format(result.page)} از {counts.format(result.pages)} · {counts.format(result.matched)} نتیجه</span>
        <button type="button" onClick={() => changePage(result.page + 1)} disabled={result.page === result.pages}>بعدی</button>
      </nav>}
    </section>
  );
}
