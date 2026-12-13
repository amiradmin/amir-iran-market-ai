import React, { useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import '@fontsource-variable/vazirmatn';
import { Intelligence, PriceHistory } from './intelligence';
import { formatPersianDate, formatPersianUtcTimestamp } from './dates';
import { TradingDashboard } from './trading';
import { usePreference } from './preferences';
import { MarketWatch } from './market-watch';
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

function InstrumentDetail({ row, finding }) {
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
              <div><dt>تاریخ جلسه (شمسی)</dt><dd><time dateTime={row.session_date} dir="ltr">{formatPersianDate(row.session_date)}</time></dd></div>
              <div><dt>ساعت ثبت‌شده در منبع</dt><dd>{row.source_time ? <bdi dir="ltr">{row.source_time}</bdi> : 'نامشخص'}</dd></div>
              <div><dt>زمان دریافت (<bdi dir="ltr">UTC</bdi>)</dt><dd><time dateTime={row.retrieved_at_utc} dir="ltr">{formatPersianUtcTimestamp(row.retrieved_at_utc)}</time></dd></div>
              <div><dt>منبع داده</dt><dd><a href={row.source_url}><bdi dir="ltr">TSETMC ↗</bdi></a></dd></div>
            </dl>
          ) : <p className="empty-detail">{row.status === 'unmapped' ? 'شناسهٔ تأییدشده برای این نماد در دسترس نیست.' : 'دادهٔ معتبر از منبع دریافت نشد.'}</p>}
          {row.status === 'ok' && <p className="source-note">منطقهٔ زمانی ساعت ثبت‌شده در منبع تأیید نشده است.</p>}
          <PriceHistory key={row.symbol} finding={finding} />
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
  const [report, setReport] = useState(undefined);
  const [showMarket, setShowMarket] = usePreference('market-data-open', window.location.hash === '#market-data');
  const [refresh, setRefresh] = useState(0);
  const [selectedSymbol, setSelectedSymbol] = usePreference('selected-market-symbol', null);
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
    readJson('/api/intelligence', signal).then(
      (data) => { if (!controller.signal.aborted) setReport(data); },
      () => { if (!controller.signal.aborted) setReport(null); },
    );
    return () => controller.abort();
  }, [refresh]);

  useEffect(() => {
    if (!showMarket) return undefined;
    const controller = new AbortController();
    const signal = AbortSignal.any([controller.signal, AbortSignal.timeout(12000)]);
    readJson('/api/watchlist/market-data', signal).then(
      (rows) => { if (!controller.signal.aborted) setMarketRows(rows); },
      () => { if (!controller.signal.aborted) setMarketRows(null); },
    );
    return () => controller.abort();
  }, [refresh, showMarket]);

  const available = marketRows?.filter((row) => row.status === 'ok') ?? [];

  const selected = marketRows?.find((row) => row.symbol === selectedSymbol) ?? available[0] ?? marketRows?.[0];
  const findings = report?.symbols ?? [];
  const latestSession = findings.reduce((latest, row) => row.session_date > latest ? row.session_date : latest, '');
  const investigations = findings.filter((row) => row.investigate_activity).length;
  const observed = findings.filter((row) => row.session_date).length;

  const selectInstrument = (symbol) => {
    setSelectedSymbol(symbol);
    if (window.matchMedia('(max-width: 1150px)').matches) {
      document.getElementById('instrument-detail').focus();
    }
  };

  const refreshMarket = () => {
    setReport(undefined);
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
            <a href="#trading-recommendations"><span aria-hidden="true">◉</span> پیشنهادهای معاملاتی</a>
            <a href="?trading_mode=SWING#market-scanner"><span aria-hidden="true">⌕</span> اسکن فرصت‌ها</a>
            <a href="#intelligence"><span aria-hidden="true">◇</span> شواهد بازار</a>
            <a href="#market-data" onClick={() => setShowMarket(true)}><span aria-hidden="true">▦</span> داده‌های بازار</a>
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
              <h1>مرکز معاملات کوتاه‌مدت</h1>
              <p>بررسی فرصت‌ها، زمان ورود و خروج، و ریسک پیش از معاملهٔ دستی</p>
            </div>
            <button className="refresh-button" onClick={refreshMarket} disabled={report === undefined}>
              <span aria-hidden="true">↻</span> به‌روزرسانی
            </button>
          </header>

          <TradingDashboard refresh={refresh} />

          <dl className="summary-grid trading-summary">
            <div className="summary-card summary-card--accent">
              <dt>نمادهای شایستهٔ بررسی حجم</dt>
              <dd>{observed ? quantity.format(investigations) : '—'}</dd>
            </div>
            <div className="summary-card">
              <dt>نمادهای دارای تاریخچهٔ ذخیره‌شده</dt>
              <dd>{report ? <>{quantity.format(observed)} <small>از {quantity.format(findings.length)} نماد</small></> : '—'}</dd>
            </div>
            <div className="summary-card">
              <dt>تازه‌ترین تاریخ جلسه (شمسی)</dt>
              <dd>{latestSession ? <time dateTime={latestSession} dir="ltr">{formatPersianDate(latestSession)}</time> : '—'}</dd>
            </div>
          </dl>

          <Intelligence report={report} />

          <details id="market-data" className="market-disclosure" open={showMarket} onToggle={(event) => {
            if (event.currentTarget.open !== showMarket) setShowMarket(event.currentTarget.open);
          }}>
            <summary>داده‌های بازار <bdi dir="ltr">TSETMC</bdi></summary>
            {showMarket && <MarketWatch />}
            <div className="market-grid">
              <section id="watchlist" className="panel watchlist-panel" aria-labelledby="market-heading" aria-busy={showMarket && marketRows === undefined}>
                <div className="panel-heading"><h2 id="market-heading">فعالیت معاملات</h2></div>
                <MarketTable rows={marketRows} selectedSymbol={selected?.symbol} onSelect={selectInstrument} sortOrder={sortOrder} onSort={setSortOrder} />
              </section>
              <InstrumentDetail row={selected} finding={findings.find((finding) => finding.symbol === selected?.symbol)} />
            </div>
          </details>
        </main>
      </div>
    </>
  );
}

createRoot(document.getElementById('root')).render(<Dashboard />);
