import React, { useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import '@fontsource-variable/vazirmatn';
import './style.css';

const healthLabels = {
  checking: 'در حال بررسی…',
  healthy: 'سالم',
  unavailable: 'در دسترس نیست',
};
const quantity = new Intl.NumberFormat('fa-IR');
const volumeLabels = { shares: 'سهم', fund_units: 'واحد صندوق' };

async function readJson(path, signal) {
  const response = await fetch(path, { signal, cache: 'no-store' });
  if (!response.ok) throw new Error('Request failed');
  return response.json();
}

function HealthStatus({ label, status }) {
  return (
    <div className="health-item">
      <dt>{label}</dt>
      <dd className={`status status--${status}`}>{healthLabels[status]}</dd>
    </div>
  );
}

function InstrumentDetail({ row }) {
  return (
    <aside id="instrument-detail" className="panel detail-panel" tabIndex={-1} aria-label="جزئیات نماد انتخاب‌شده">
      <div className="panel-heading">
        <h2>جزئیات نماد</h2>
      </div>
      {row ? (
        <>
          <div className="instrument-heading">
            <span className="instrument-mark" aria-hidden="true">{row.symbol[0]}</span>
            <div><h3>{row.symbol}</h3>{row.status === 'ok' && <p>{volumeLabels[row.volume_unit]}</p>}</div>
          </div>
          {row.status === 'ok' ? (
            <dl className="source-list">
              <div><dt>تاریخ جلسه (میلادی)</dt><dd><bdi dir="ltr">{row.session_date}</bdi></dd></div>
              <div><dt>ساعت ثبت‌شده در منبع</dt><dd>{row.source_time ? <bdi dir="ltr">{row.source_time}</bdi> : 'نامشخص'}</dd></div>
              <div><dt>زمان دریافت (<bdi dir="ltr">UTC</bdi>)</dt><dd><bdi dir="ltr">{row.retrieved_at_utc.replace('T', ' ').replace('+00:00', '')}</bdi></dd></div>
              <div><dt>منبع داده</dt><dd><a href={row.source_url}><bdi dir="ltr">TSETMC ↗</bdi></a></dd></div>
            </dl>
          ) : <p className="empty-detail">{row.status === 'unmapped' ? 'شناسهٔ تأییدشده برای این نماد در دسترس نیست.' : 'دادهٔ معتبر از منبع دریافت نشد.'}</p>}
          {row.status === 'ok' && <p className="source-note">منطقهٔ زمانی ساعت ثبت‌شده در منبع تأیید نشده است.</p>}
        </>
      ) : <p className="empty-detail">پس از دریافت داده‌ها، جزئیات نماد در این بخش نمایش داده می‌شود.</p>}
    </aside>
  );
}

function MarketTable({ rows, selectedSymbol, onSelect, sortOrder, onSort }) {
  if (rows === undefined) return <p className="empty-state" role="status">در حال دریافت داده‌ها از تی‌اس‌ای‌تی‌ام‌سی…</p>;
  if (rows === null) return <p className="empty-state" role="status">داده‌های دیده‌بان در دسترس نیست. دوباره به‌روزرسانی کنید.</p>;
  if (rows.length === 0) return <p className="empty-state">فهرست دیده‌بان خالی است.</p>;

  const tradingRows = sortOrder === 'trades'
    ? [...rows].sort((a, b) => (b.trade_count ?? -1) - (a.trade_count ?? -1))
    : rows;
  const maxTrades = Math.max(1, ...rows.map((row) => row.trade_count ?? 0));

  return (
    <>
      <div className="table-controls">
        <label htmlFor="market-sort">مرتب‌سازی</label>
        <select id="market-sort" value={sortOrder} onChange={(event) => onSort(event.target.value)}>
          <option value="watchlist">ترتیب دیده‌بان</option>
          <option value="trades">بیشترین تعداد معاملات</option>
        </select>
      </div>
      <table className="market-table" aria-labelledby="market-heading">
        <thead><tr><th scope="col">نماد</th><th scope="col">حجم معاملات</th><th scope="col">تعداد معاملات</th></tr></thead>
        <tbody>
          {tradingRows.map((row) => (
            <tr key={row.symbol} className={row.symbol === selectedSymbol ? 'is-selected' : undefined}>
              <th scope="row">
                <button className="symbol-button" onClick={() => onSelect(row.symbol)} aria-pressed={row.symbol === selectedSymbol} aria-controls="instrument-detail">
                  <span className="symbol-mark" aria-hidden="true">{row.symbol[0]}</span>
                  <span>{row.symbol}</span>
                </button>
              </th>
              {row.status === 'ok' ? (
                <>
                  <td><bdi>{quantity.format(row.volume)}</bdi><small>{volumeLabels[row.volume_unit]}</small></td>
                  <td>
                    <bdi>{quantity.format(row.trade_count)}</bdi>
                    <span className="trade-bar" aria-hidden="true"><span style={{ inlineSize: `${100 * row.trade_count / maxTrades}%` }} /></span>
                  </td>
                </>
              ) : <td colSpan="2" className="missing-data">داده در دسترس نیست</td>}
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}

function Dashboard() {
  const [api, setApi] = useState('checking');
  const [database, setDatabase] = useState('checking');
  const [marketRows, setMarketRows] = useState(undefined);
  const [refresh, setRefresh] = useState(0);
  const [selectedSymbol, setSelectedSymbol] = useState(null);
  const [sortOrder, setSortOrder] = useState('watchlist');

  useEffect(() => {
    const controller = new AbortController();
    const update = () => {
      const signal = AbortSignal.any([controller.signal, AbortSignal.timeout(8000)]);
      for (const [path, setStatus] of [
        ['/api/health', setApi],
        ['/api/health/db', setDatabase],
      ]) {
        readJson(path, signal).then(
          (body) => setStatus(body.status === 'ok' ? 'healthy' : 'unavailable'),
          () => { if (!controller.signal.aborted) setStatus('unavailable'); },
        );
      }
    };
    update();
    const timer = setInterval(update, 15000);
    return () => {
      clearInterval(timer);
      controller.abort();
    };
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    const signal = AbortSignal.any([controller.signal, AbortSignal.timeout(12000)]);
    readJson('/api/watchlist/market-data', signal).then(
      (rows) => { if (!controller.signal.aborted) setMarketRows(rows); },
      () => { if (!controller.signal.aborted) setMarketRows(null); },
    );
    return () => controller.abort();
  }, [refresh]);

  const available = marketRows?.filter((row) => row.status === 'ok') ?? [];
  const selected = marketRows?.find((row) => row.symbol === selectedSymbol) ?? available[0] ?? marketRows?.[0];
  const latestSession = available.reduce((latest, row) => row.session_date > latest ? row.session_date : latest, '');
  const trades = available.reduce((total, row) => total + row.trade_count, 0);

  const selectInstrument = (symbol) => {
    setSelectedSymbol(symbol);
    if (window.matchMedia('(max-width: 1150px)').matches) {
      document.getElementById('instrument-detail').focus();
    }
  };

  const refreshMarket = () => {
    setMarketRows(undefined);
    setRefresh((previous) => previous + 1);
  };

  return (
    <>
      <a className="skip-link" href="#dashboard">رفتن به محتوای اصلی</a>
      <div className="workspace">
        <aside className="sidebar">
          <div className="brand">
            <span className="brand-mark" aria-hidden="true">ا</span>
            <div><strong>امیر</strong><span>هوش مصنوعی بازار ایران</span></div>
          </div>
          <nav aria-label="بخش‌های داشبورد">
            <a href="#watchlist"><span aria-hidden="true">▦</span> دیده‌بان بازار</a>
            <a href="#system"><span aria-hidden="true">◉</span> وضعیت سامانه</a>
          </nav>
          <section id="system" className="system-panel" aria-labelledby="system-heading">
            <h2 id="system-heading">وضعیت سامانه</h2>
            <dl aria-live="polite">
              <HealthStatus label={<bdi dir="ltr">API</bdi>} status={api} />
              <HealthStatus label={<bdi dir="ltr">TimescaleDB</bdi>} status={database} />
            </dl>
          </section>
        </aside>

        <main id="dashboard">
          <header className="page-heading">
            <div>
              <h1>دیده‌بان بازار</h1>
              <p>فعالیت معاملاتی نمادهای منتخب در آخرین جلسهٔ ثبت‌شده پیش از امروز</p>
            </div>
            <button className="refresh-button" onClick={refreshMarket} disabled={marketRows === undefined}>
              <span aria-hidden="true">↻</span> به‌روزرسانی
            </button>
          </header>

          <dl className="summary-grid">
            <div className="summary-card summary-card--accent">
              <dt>نمادهای دارای داده</dt>
              <dd>{Array.isArray(marketRows) ? <>{quantity.format(available.length)} <small>از {quantity.format(marketRows.length)} نماد</small></> : '—'}</dd>
            </div>
            <div className="summary-card">
              <dt>تعداد معاملات نمایش‌داده‌شده</dt>
              <dd>{available.length ? quantity.format(trades) : '—'}</dd>
            </div>
            <div className="summary-card">
              <dt>تازه‌ترین تاریخ جلسه (میلادی)</dt>
              <dd><bdi dir="ltr">{latestSession || '—'}</bdi></dd>
            </div>
          </dl>

          <div className="market-grid">
            <section id="watchlist" className="panel watchlist-panel" aria-labelledby="market-heading" aria-busy={marketRows === undefined}>
              <div className="panel-heading"><h2 id="market-heading">فعالیت معاملات</h2><span className="source-label"><bdi dir="ltr">TSETMC</bdi></span></div>
              <MarketTable rows={marketRows} selectedSymbol={selected?.symbol} onSelect={selectInstrument} sortOrder={sortOrder} onSort={setSortOrder} />
            </section>
            <InstrumentDetail row={selected} />
          </div>
        </main>
      </div>
    </>
  );
}

createRoot(document.getElementById('root')).render(<Dashboard />);
