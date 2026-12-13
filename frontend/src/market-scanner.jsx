import React, { useEffect, useState } from 'react';
import { formatPersianDate, formatPersianUtcTimestamp } from './dates';
import { entryIndicator, evidenceIndicator } from './entry-indicators';
import { PersistentDetails } from './preferences';

const counts = new Intl.NumberFormat('fa-IR');
const statuses = {
  '': 'همهٔ نمادهای واجد شرایط', WATCH: 'زیر نظر', WAIT: 'در انتظار تأیید',
  INSUFFICIENT_DATA: 'دادهٔ ناکافی', BUY: 'آمادهٔ ورود', AVOID: 'ورود نامناسب',
};
const reasons = {
  daily_history: 'سابقهٔ معتبر دست‌کم ۶ جلسه برای مقایسهٔ حجم',
  latest_session: 'رکورد معتبر از آخرین جلسهٔ مشاهده‌شده',
  previous_close: 'تطبیق قیمت مرجع برای محاسبهٔ تغییر پایانی',
  trend_window: 'پنجرهٔ پیوستهٔ ۲۱ جلسه‌ای برای بررسی روند',
  fund_context: 'داده‌های تکمیلی صندوق، مانند ارزش خالص دارایی',
  market_snapshot_stale: 'دریافت نسخهٔ تازه از دیده‌بان بازار',
  entry_confirmation: 'تأیید شرط ورود از یک راهبرد معتبر',
  strategy_validation: 'اعتبارسنجی تاریخی راهبرد خارج از نمونه',
  execution_freshness: 'تازگی و اعتبار قیمت قابل اجرا',
  execution_liquidity: 'نقدشوندگی، اختلاف خرید و فروش و امکان اجرا',
  market_restrictions: 'وضعیت جلسه، توقف نماد، صف و دامنهٔ قیمت',
  net_reward_risk: 'بازده خالص پس از هزینه‌ها و تناسب ریسک با سبد',
};
const classes = {
  equity: 'سهام', equity_fund: 'صندوق سهامی', gold_fund: 'صندوق طلا',
  fixed_income_fund: 'صندوق درآمد ثابت', leveraged_fund: 'صندوق اهرمی',
};

export function MarketScanner({ refresh }) {
  const [query, setQuery] = useState('');
  const [status, setStatus] = useState('');
  const [page, setPage] = useState(1);
  const [result, setResult] = useState(undefined);
  const [retry, setRetry] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    const params = new URLSearchParams({ q: query.trim(), status, page: String(page) });
    const timer = setTimeout(async () => {
      try {
        const signal = AbortSignal.any([controller.signal, AbortSignal.timeout(22000)]);
        const response = await fetch(`/api/trading/market-scanner?${params}`, { signal, cache: 'no-store' });
        if (!response.ok) throw new Error('Market scan unavailable');
        const report = await response.json();
        if (!controller.signal.aborted) setResult(report);
      } catch {
        if (!controller.signal.aborted) setResult(null);
      }
    }, 250);
    return () => { clearTimeout(timer); controller.abort(); };
  }, [page, query, refresh, retry, status]);

  const filterChanged = (setter) => (event) => {
    setResult(undefined);
    setPage(1);
    setter(event.target.value);
  };

  const goTo = (nextPage) => {
    setResult(undefined);
    setPage(nextPage);
  };

  return (
    <section className="panel scanner-panel" id="market-scanner" aria-labelledby="market-scanner-title">
      <header className="scanner-heading">
        <div>
          <h2 id="market-scanner-title">اسکن فرصت‌های بازار</h2>
          <p>شواهد روزانه برای بررسی فرصت‌ها و تأییدهایی که پیش از ورود لازم است</p>
        </div>
        <span className="scanner-horizon">نوسان‌گیری چندروزه</span>
      </header>
      <div className="scanner-body">
        {result && <>
          <dl className="scanner-stats">
            <div><dt>نمادهای واجد شرایط</dt><dd>{counts.format(result.eligible_instruments)}</dd></div>
            <div><dt>زیر نظر</dt><dd>{counts.format(result.status_counts.WATCH ?? 0)}</dd></div>
            <div><dt>دادهٔ ناکافی</dt><dd>{counts.format(result.status_counts.INSUFFICIENT_DATA ?? 0)}</dd></div>
            <div><dt>آمادهٔ ورود</dt><dd>{counts.format(result.ready_entries)}</dd></div>
          </dl>
          <p className="analysis-note">
            {counts.format(result.unclassified_or_excluded)} از {counts.format(result.market_instruments)} نماد دریافتی خارج از دامنه یا نیازمند تأیید نوع ابزارند.
            {result.latest_observed_session && <> آخرین جلسهٔ دارای داده: <bdi>{formatPersianDate(result.latest_observed_session)}</bdi>.</>}
          </p>
          {result.market_status === 'STALE' && <p className="readiness-code">نسخهٔ ذخیره‌شدهٔ دیده‌بان در حال نمایش است.</p>}
        </>}
        <div className="full-market-filters scanner-filters">
          <label>جست‌وجوی نماد یا نام<input type="search" maxLength={100} value={query} onChange={filterChanged(setQuery)} /></label>
          <label>وضعیت<select value={status} onChange={filterChanged(setStatus)}>
            {Object.entries(statuses).map(([key, label]) => <option value={key} key={key}>{label}</option>)}
          </select></label>
        </div>
        <p className="decision-color-guide"><span className="decision-badge decision-badge--aligned">آبی: شواهد هم‌سو</span><span className="decision-badge decision-badge--pending">کهربایی: ورود تأیید نشده</span><span className="decision-badge decision-badge--ready">سبز: ورود تأییدشده</span></p>
        <div aria-live="polite">
          {result === undefined && <p className="analysis-note">در حال بررسی نمادها…</p>}
          {result === null && <p>دیده‌بان بازار در دسترس نیست. <button className="decision-filter" onClick={() => { setResult(undefined); setRetry(retry + 1); }}>تلاش دوباره</button></p>}
          {result && !result.rows.length && <p className="analysis-note">نمادی با این فیلترها یافت نشد.</p>}
          {result?.rows.map((row) => {
            const [entryTone, entryLabel] = entryIndicator(row);
            const [evidenceTone, evidenceLabel] = evidenceIndicator(row.features);
            return (
              <PersistentDetails preference={`scanner:${row.ins_code}`} key={row.ins_code} className={`evidence-card decision-card decision-card--${entryTone}`}>
                <summary>
                  <strong>{row.symbol}</strong> <span>{classes[row.classification]}</span>
                  <span className="decision-indicators">
                    <span className={`decision-badge decision-badge--${evidenceTone}`}>{evidenceLabel}</span>
                    <span className={`decision-badge decision-badge--${entryTone}`}>{entryLabel}</span>
                  </span>
                  <span className="scanner-first-gap">{reasons[row.missing_confirmations[0]]}</span>
                </summary>
                <div className="evidence-body">
                  <p>{row.name} · {counts.format(row.accepted_sessions)} جلسهٔ معتبر
                    {row.observation_session && <> · آخرین مشاهده: <bdi>{formatPersianDate(row.observation_session)}</bdi></>}
                    {row.history_retrieved_at_utc && <> · دریافت: <bdi>{formatPersianUtcTimestamp(row.history_retrieved_at_utc)}</bdi> <bdi dir="ltr">UTC</bdi></>}
                  </p>
                  <h3>تأییدهای مورد نیاز</h3>
                  <ul>{row.missing_confirmations.map((key) => <li key={key}>{reasons[key]}</li>)}</ul>
                </div>
              </PersistentDetails>
            );
          })}
        </div>
        {result && <nav className="full-market-pagination" aria-label="صفحه‌های اسکن فرصت‌ها">
          <button type="button" disabled={result.page === 1} onClick={() => goTo(result.page - 1)}>قبلی</button>
          <span>صفحهٔ {counts.format(result.page)} از {counts.format(result.pages)} · {counts.format(result.matched)} نتیجه</span>
          <button type="button" disabled={result.page === result.pages} onClick={() => goTo(result.page + 1)}>بعدی</button>
        </nav>}
      </div>
    </section>
  );
}
