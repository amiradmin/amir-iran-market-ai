import React, { useEffect, useState } from 'react';
import { formatPersianDate, formatPersianUtcTimestamp } from './dates';
import { entryIndicator, evidenceIndicator } from './entry-indicators';
import { PersistentDetails } from './preferences';
import { ScannerChart } from './scanner-chart';

const counts = new Intl.NumberFormat('fa-IR');
const statuses = {
  '': 'همهٔ نمادهای واجد شرایط', WATCH: 'زیر نظر', WAIT: 'در انتظار تأیید',
  INSUFFICIENT_DATA: 'دادهٔ ناکافی', BUY: 'آمادهٔ ورود', AVOID: 'ورود نامناسب',
};
const reasons = {
  daily_history: 'سابقهٔ معتبر دست‌کم ۶ جلسه برای مقایسهٔ حجم',
  latest_session: 'رکورد معتبر از آخرین جلسهٔ مشاهده‌شده',
  previous_close: 'تطبیق قیمت مرجع برای محاسبهٔ تغییر پایانی',
  trend_history: 'سابقهٔ معتبر دست‌کم ۲۱ جلسه برای بررسی روند',
  trend_continuity: 'تطبیق پیوستهٔ قیمت مرجع در ۲۱ جلسهٔ آخر',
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

const strategyNames = {
  trend_pullback: 'بازگشت پس از اصلاح روند', breakout_confirmation: 'تأیید شکست مقاومت',
  mean_reversion: 'بازگشت به میانگین', gold_fund_valuation: 'ارزش‌گذاری صندوق طلا',
  volume_confirmation: 'تأیید حجم',
};
const conditionNames = {
  rising_trend: 'میانگین ۵ جلسهٔ قبل بالاتر از میانگین ۲۰ جلسهٔ قبل',
  pullback_below_average: 'قیمت پایانی زیر میانگین ۲۰ جلسهٔ قبل',
  positive_close_change: 'افزایش قیمت پایانی نسبت به جلسهٔ قبلی',
  above_resistance: 'بسته‌شدن قیمت بالاتر از بیشینهٔ ۲۰ جلسهٔ قبل',
  above_average_volume: 'حجم بالاتر از میانگین ۵ جلسهٔ قبل',
  pullback_beyond_volatility: 'افت زیر میانگین بیش از نوسان تاریخی',
  nav_discount: 'قیمت بازار پایین‌تر از ارزش خالص دارایی',
  gold_fx_alignment: 'هم‌سویی شواهد طلا و ارز',
};
const conditionLabels = { MET: 'برقرار', NOT_MET: 'برقرار نیست', INSUFFICIENT_DATA: 'دادهٔ کافی نیست' };
const pct = new Intl.NumberFormat('fa-IR', { style: 'percent', maximumFractionDigits: 2 });

const technicalLabels = {
  ema20_distance: 'فاصله از EMA 20', rsi14: 'RSI 14', macd_histogram_fraction: 'هیستوگرام MACD نسبت به قیمت',
  adx14: 'ADX 14', atr14_fraction: 'ATR نسبت به قیمت', bollinger20_position: 'موقعیت در باند بولینگر',
  prior20_support_distance: 'فاصله از کف ۲۰ جلسه قبل', prior20_resistance_distance: 'فاصله از سقف ۲۰ جلسه قبل',
  median_trade_count20: 'میانه تعداد معاملات ۲۰ جلسه',
};
const technicalNumber = new Intl.NumberFormat('fa-IR', { maximumFractionDigits: 2 });
const fractionKeys = new Set(['ema20_distance','macd_histogram_fraction','atr14_fraction','bollinger20_position','prior20_support_distance','prior20_resistance_distance']);

function TechnicalPanel({ row }) {
  if (!row.technical) return null;
  const items = Object.entries(technicalLabels);
  return <section className="market-technical" aria-label="تحلیل تکنیکال روزانه">
    <h3>تحلیل تکنیکال روزانه</h3>
    <dl className="market-technical-grid">{items.map(([key, label]) => {
      const value = row.technical[key];
      return <div key={key}><dt>{label}</dt><dd><bdi>{Number.isFinite(value) ? (fractionKeys.has(key) ? pct.format(value) : technicalNumber.format(value)) : 'داده ناکافی'}</bdi></dd></div>;
    })}
    <div><dt>حجم نسبی</dt><dd><bdi>{Number.isFinite(row.features?.relative_volume) ? technicalNumber.format(row.features.relative_volume) : 'داده ناکافی'}</bdi></dd></div>
    </dl>
    <p className="analysis-note">کف و سقف تاریخی فقط مرجع پژوهشی هستند؛ تعداد معاملات نیز نقدشوندگی قابل اجرا را تأیید نمی‌کند. تقویم و تعدیلات شرکتی تأیید نشده‌اند.</p>
  </section>;
}

function TechnicalCoverageOverview({ report }) {
  if (!report.technical_coverage) return null;
  return <PersistentDetails preference="market-technical-coverage" className="market-technical">
    <summary>پوشش تحلیل تکنیکال کل بازار</summary>
    <dl className="market-technical-grid">{Object.entries(technicalLabels).map(([key,label]) =>
      <div key={key}><dt>{label}</dt><dd>{counts.format(report.technical_coverage[key] ?? 0)} / {counts.format(report.eligible_instruments)}</dd></div>
    )}</dl>
    <p className="analysis-note">تعداد نمادهای دارای مقدار محاسبه‌شده؛ نه تعداد سیگنال‌های معتبر خرید.</p>
  </PersistentDetails>;
}

function ResearchShortlist({ report, onSelect }) {
  const screen = report.research_screening;
  if (!screen) return null;
  return <section id="market-research-shortlist" className="market-technical" aria-labelledby="market-research-title">
    <h3 id="market-research-title">فرصت‌های پژوهشی منتخب کل بازار</h3>
    <p className="analysis-note">غربال آزمایشی سهام: {counts.format(screen.passed)} نماد از {counts.format(report.eligible_instruments)} نماد واجد شرایط. امتیاز ۰ تا ۱۰۰ فقط اولویت بررسی است، نه احتمال سود یا سیگنال خرید.</p>
    <div className="coverage-scroll"><table className="cockpit-table"><thead><tr>{['نماد','امتیاز پژوهشی','RSI','ATR','حجم نسبی','وضعیت'].map(label => <th key={label} scope="col">{label}</th>)}</tr></thead>
    <tbody>{screen.top_candidates.map(row => <tr key={row.ins_code}><th scope="row"><button type="button" className="cockpit-symbol" onClick={() => onSelect(row.symbol)}>{row.symbol}</button></th><td>{technicalNumber.format(row.research_screen.score)}</td><td>{technicalNumber.format(row.technical.rsi14)}</td><td>{pct.format(row.technical.atr14_fraction)}</td><td>{technicalNumber.format(row.features.relative_volume)}</td><td>نیازمند تأیید</td></tr>)}</tbody></table></div>
    {!screen.top_candidates.length && <p>هیچ نمادی از همه فیلترهای پژوهشی عبور نکرده است.</p>}
    <p className="analysis-note">شرایط اولیه: ۳۴ جلسه پیوسته، RSI بین ۳۵ و ۷۵، ATR بین ۱ و ۶ درصد، ADX حداقل ۲۰، حجم نسبی حداقل ۱٫۲، فاصله بالای EMA20 حداکثر ۸ درصد و فعالیت معاملاتی در نیمه بالای سهام. نقدشوندگی اجرایی و سودآوری تأیید نشده است.</p>
  </section>;
}

function CoverageOverview({ report }) {
  const sessions = report.session_coverage;
  const labels = sessions.map((item) => formatPersianDate(item.date));
  return (
    <div className="scanner-overview">
      <figure className="scanner-coverage">
        <figcaption>پوشش روزانهٔ نمادهای واجد شرایط</figcaption>
        <ScannerChart points={sessions.map((item) => item.instruments)} minimum={0}
          maximum={report.eligible_instruments || 1} label="تعداد نمادهای دارای داده در جلسه‌های اخیر، به ترتیب زمان" />
        {labels.length > 0 && <div className="scanner-chart-axis"><bdi>{labels[0]}</bdi><bdi>{labels.at(-1)}</bdi></div>}
        {sessions.length > 0 && <small>آخرین جلسه: {counts.format(sessions.at(-1).instruments)} نماد دارای داده</small>}
      </figure>
      <dl className="scanner-history-totals">
        <div><dt>حداقل ۲۱ جلسهٔ معتبر</dt><dd>{counts.format(report.history_coverage.valid_window)}</dd></div>
        <div><dt>پنجرهٔ پیوسته برای محاسبهٔ روند</dt><dd>{counts.format(report.history_coverage.continuous_window)}</dd></div>
      </dl>
    </div>
  );
}

function EntryChecks({ row }) {
  return (
    <>
      {row.trend_points.length > 0 && (
        <figure className="scanner-trend">
          <figcaption>تغییر قیمت پایانی نسبت به آغاز پنجرهٔ ۲۱ جلسه‌ای</figcaption>
          <ScannerChart points={row.trend_points} tone="#dcefa2" label="تغییر نسبی قیمت پایانی در ۲۱ جلسه، از قدیمی به جدید" />
          <small>تغییر تا آخرین جلسه: <bdi>{pct.format(row.trend_points.at(-1))}</bdi></small>
        </figure>
      )}
      <h3>شرط‌های راهبرد و وضعیت هر کدام</h3>
      <p>برقرار بودن شرط پژوهشی به‌تنهایی آمادگی ورود را تأیید نمی‌کند.</p>
      <div className="scanner-checks">
        {row.entry_diagnostics.map((item) => (
          <section key={item.strategy} aria-label={strategyNames[item.strategy]}>
            <h4>{strategyNames[item.strategy]}</h4>
            <dl>{item.conditions.map(({ condition, status }) => (
              <div key={condition}><dt>{conditionNames[condition]}</dt><dd className={`scanner-check--${status.toLowerCase()}`}>{conditionLabels[status]}</dd></div>
            ))}</dl>
          </section>
        ))}
      </div>
    </>
  );
}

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
          <CoverageOverview report={result} />
          <TechnicalCoverageOverview report={result} />
          <ResearchShortlist report={result} onSelect={symbol => { setResult(undefined); setPage(1); setStatus(''); setQuery(symbol); }} />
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
            const unmet = row.entry_diagnostics
              .filter((item) => item.strategy !== 'volume_confirmation')
              .flatMap((item) => item.conditions.map((condition) => ({ ...condition, strategy: item.strategy })))
              .find((condition) => condition.status === 'NOT_MET');

            return (
              <PersistentDetails preference={`scanner:${row.ins_code}`} key={row.ins_code} className={`evidence-card decision-card decision-card--${entryTone}`}>
                <summary>
                  <strong>{row.symbol}</strong> <span>{classes[row.classification]}</span>
                  <span className="decision-indicators">
                    <span className={`decision-badge decision-badge--${evidenceTone}`}>{evidenceLabel}</span>
                    <span className={`decision-badge decision-badge--${entryTone}`}>{entryLabel}</span>
                  </span>
                  <span className="scanner-first-gap">
                    {unmet ? `${strategyNames[unmet.strategy]}: ${conditionNames[unmet.condition]} برقرار نیست`
                      : reasons[row.missing_confirmations[0]]}
                    {' · '}{counts.format(row.trend_continuous_sessions)} جلسهٔ پیوسته برای روند
                  </span>
                </summary>
                <div className="evidence-body">
                  <p>{row.name} · {counts.format(row.accepted_sessions)} جلسهٔ معتبر
                    {row.observation_session && <> · آخرین مشاهده: <bdi>{formatPersianDate(row.observation_session)}</bdi></>}
                    {row.history_retrieved_at_utc && <> · دریافت: <bdi>{formatPersianUtcTimestamp(row.history_retrieved_at_utc)}</bdi> <bdi dir="ltr">UTC</bdi></>}
                  </p>
                  <TechnicalPanel row={row} />
                  <EntryChecks row={row} />
                  <h3>تأییدهای مورد نیاز برای ورود</h3>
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
