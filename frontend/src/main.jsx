import React, { useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import '@fontsource-variable/vazirmatn';
import { Intelligence, PriceHistory } from './intelligence';
import { formatPersianDate, formatPersianUtcTimestamp } from './dates';
import { TradingDashboard } from './trading';
import { usePreference } from './preferences';
import { MarketWatch } from './market-watch';
import { OptionsIntelligence } from './options-intelligence';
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


const architectureModules = [
  { title: 'داده‌های بازار', sub: 'مرحله ۱ · داده و اعتبار منبع', href: '#market-data', icon: 'data' },
  { title: 'اسکن فرصت‌ها', sub: 'مرحله ۲ · غربالگری نمادها', href: '?trading_mode=SWING#market-scanner', icon: 'scan' },
  { title: 'تحلیل شواهد بازار', sub: 'مرحله ۳ · روند، حجم و شواهد', href: '#intelligence', icon: 'chart' },
  { title: 'موتور تصمیم معاملاتی', sub: 'مرحله ۴ · بررسی ورود و خروج', href: '#trading-recommendations', icon: 'decision' },
  { title: 'ارزیابی و تاریخچه سیگنال', sub: 'پایش نتایج و اعتبار راهبرد', href: '#signal-history', icon: 'history' },
  { title: 'مدیریت سبد و ریسک', sub: 'تمرین معامله و ثبت اجرای دستی', href: '#paper-portfolio', icon: 'risk' },
];
const architectureIcons = {
  data: <><ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v7c0 4 16 4 16 0V5M4 12v7c0 4 16 4 16 0v-7"/></>,
  scan: <><circle cx="10" cy="10" r="6"/><path d="m15 15 6 6M7 10l2 2 4-5"/></>,
  chart: <><path d="M3 3v18h18M6 16l5-6 4 3 6-8M17 5h4v4"/></>,
  decision: <><path d="M12 2 3 8v8l9 6 9-6V8zM7 12l3 3 7-7"/></>,
  history: <><path d="M3 11a9 9 0 1 1 2 7M3 4v7h7M12 7v5l4 2"/></>,
  risk: <><path d="M12 2 3 6v6c0 5 5 9 9 10 4-1 9-5 9-10V6zM8 12h8M12 8v8"/></>,
};
function Architecture({ onOpenMarket }) {
  const [open, setOpen] = usePreference('architecture-options-layout-open', false);
  const stages = [['۱', 'اعتبار داده'], ['۲', 'غربالگری'], ['۳', 'تحلیل شواهد'], ['۴', 'کنترل ریسک']];
  const renderModule = (item) => (
    <a key={item.icon} className="architecture-module" href={item.href} onClick={(event) => {
      if (item.icon === 'data') onOpenMarket();
      if (item.icon === 'scan' && document.getElementById('market-scanner')) {
        event.preventDefault();
        window.location.hash = 'market-scanner';
      }
      const target = document.getElementById(item.href.slice(1));
      if (target?.tagName === 'DETAILS') target.open = true;
    }}>
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{architectureIcons[item.icon]}</svg>
      <span><strong>{item.title}</strong><small>{item.sub}</small></span>
    </a>
  );
  return (
    <details id="architecture" className="architecture" open={open} onToggle={(event) => {
      if (event.currentTarget.open !== open) setOpen(event.currentTarget.open);
    }}>
      <summary><h2>۶ ماژول یکپارچه هوش مصنوعی بازار ایران</h2><span className="architecture-toggle" aria-hidden="true">⌄</span></summary>
      <p className="architecture-description">از داده‌های خام بازار تا تصمیم معاملاتی مستند · مرکز پژوهش نوسان‌گیری</p>
      <div className="architecture-modules">{architectureModules.slice(0, 3).map(renderModule)}</div>
      <div className="architecture-flow" aria-label="مسیر مفهومی پردازش داده تا تصمیم">
        <div className="architecture-input">داده‌های خام بازار<br/><bdi>TSETMC</bdi></div>
        <div className="architecture-pipe">
          {Array.from({ length: 28 }, (_, i) => <span key={i} className="architecture-dot" aria-hidden="true" style={{ insetInlineStart: `${4 + (i * 37) % 92}%`, top: `${8 + (i * 23) % 58}%` }}/>)}
          {stages.map(([number, label]) => <div key={number} className="architecture-stage"><i aria-hidden="true"/><div><strong>مرحله {number}</strong><small>{label}</small></div></div>)}
        </div>
        <div className="architecture-output">تصمیم<br/>معاملاتی</div>
      </div>
      <div className="architecture-modules">{architectureModules.slice(3).map(renderModule)}</div>
      <p className="architecture-note">برای ورود به هر بخش، ماژول مربوط را انتخاب کنید. این نمودار مسیر مفهومی پژوهش است، نه وضعیت زنده پردازش یا تأیید آمادگی معامله.</p>
    </details>
  );
}

function Dashboard() {
  const [api, setApi] = useState('checking');
  const [database, setDatabase] = useState('checking');
  const [marketRows, setMarketRows] = useState(undefined);
  const [report, setReport] = useState(undefined);
  const [showMarket, setShowMarket] = usePreference('options-layout-market-open', window.location.hash === '#market-data');
  const [showLegacy, setShowLegacy] = usePreference('options-layout-legacy-visible', false);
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
    if (!showLegacy) return;
    const controller = new AbortController();
    const signal = AbortSignal.any([controller.signal, AbortSignal.timeout(12000)]);
    readJson('/api/intelligence', signal).then(
      (data) => { if (!controller.signal.aborted) setReport(data); },
      () => { if (!controller.signal.aborted) setReport(null); },
    );
    return () => controller.abort();
  }, [refresh, showLegacy]);

  useEffect(() => {
    if (!showLegacy || !showMarket) return undefined;
    const controller = new AbortController();
    const signal = AbortSignal.any([controller.signal, AbortSignal.timeout(12000)]);
    readJson('/api/watchlist/market-data', signal).then(
      (rows) => { if (!controller.signal.aborted) setMarketRows(rows); },
      () => { if (!controller.signal.aborted) setMarketRows(null); },
    );
    return () => controller.abort();
  }, [refresh, showMarket, showLegacy]);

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
            <span className="nav-group">مرکز تصمیم‌گیری</span>
            <a href="#options-intelligence"><span aria-hidden="true">⌕</span> نوسان‌گیری اختیار معامله</a>
            <button type="button" className="decision-filter" aria-expanded={showLegacy} aria-controls="legacy-navigation" onClick={() => setShowLegacy(v => !v)}>{showLegacy ? "پنهان کردن بخش‌های قبلی" : "نمایش بخش‌های قبلی"}</button>
            {showLegacy && <div id="legacy-navigation" className="legacy-navigation">
            <a href="#architecture"><span aria-hidden="true">▦</span> معماری سامانه</a>
            <span className="nav-group">تحلیل و غربالگری</span>
            <a href="#trading-recommendations"><span aria-hidden="true">◉</span> پیشنهادهای معاملاتی</a>
            <a href="?trading_mode=SWING#market-scanner"><span aria-hidden="true">⌕</span> اسکن فرصت‌ها</a>
            <a href="#intelligence"><span aria-hidden="true">◇</span> شواهد بازار</a>
            <a href="#market-data" onClick={() => setShowMarket(true)}><span aria-hidden="true">▦</span> داده‌های بازار</a>
            <span className="nav-group">ارزیابی و مدیریت ریسک</span>
            <a href="#signal-history" onClick={() => { const el = document.getElementById("signal-history"); if (el) el.open = true; }}><span aria-hidden="true">◷</span> تاریخچه سیگنال‌ها</a>
            <a href="#paper-portfolio" onClick={() => { const el = document.getElementById("paper-portfolio"); if (el) el.open = true; }}><span aria-hidden="true">◇</span> سبد آزمایشی</a>
            </div>}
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
              <h1>مرکز معاملات اختیار معامله</h1>
              <p>دیده‌بان تخصصی آپشن · پژوهش نوسان‌گیری و تصمیم‌گیری دستی</p>
            </div>
            <button className="refresh-button" onClick={refreshMarket} disabled={showLegacy && report === undefined}>
              <span aria-hidden="true">↻</span> به‌روزرسانی
            </button>
          </header>

          <OptionsIntelligence />
          <button type="button" className="decision-filter" aria-expanded={showLegacy} onClick={() => setShowLegacy(v => !v)}>{showLegacy ? "پنهان کردن امکانات قبلی بازار" : "نمایش امکانات قبلی بازار"}</button>
          {showLegacy && <>
          <Architecture onOpenMarket={() => setShowMarket(true)} />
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
          </>}
        </main>
      </div>
    </>
  );
}

createRoot(document.getElementById('root')).render(<Dashboard />);
