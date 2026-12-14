import React, { useEffect, useState } from 'react';
import { formatPersianDate, formatPersianUtcTimestamp } from './dates';
import { PersistentDetails, usePreference } from './preferences';
import { entryIndicator, evidenceIndicator } from './entry-indicators';
import { MarketScanner } from './market-scanner';

const labels = {
  BUY: 'فرصت‌های خرید', HOLD: 'موقعیت‌های نگهداری', SELL: 'موقعیت‌های فروش',
  WATCH: 'فرصت‌های زیر نظر', WAIT: 'در انتظار تأیید', AVOID: 'نمادهای نامناسب',
  INSUFFICIENT_DATA: 'دادهٔ ناکافی',
};
const classifications = {
  equity: 'سهام', gold_fund: 'صندوق طلا', fixed_income_fund: 'صندوق درآمد ثابت',
  equity_fund: 'صندوق سهامی', leveraged_fund: 'صندوق اهرمی',
};
const strategies = {
  trend_pullback: 'بازگشت پس از اصلاح روند', breakout_confirmation: 'تأیید شکست مقاومت',
  mean_reversion: 'بازگشت به میانگین', gold_fund_valuation: 'ارزش‌گذاری صندوق طلا',
  volume_confirmation: 'تأیید حجم', risk_based_exit: 'خروج بر اساس ریسک',
  close_not_higher: 'قیمت پایانی افزایش نیافته است',
};
const strategyStates = {
  EXPERIMENTAL: 'آزمایشی', DISABLED_MISSING_INPUTS: 'غیرفعال به دلیل کمبود داده',
  DETECTED: 'شرط پژوهشی دیده شد', NOT_DETECTED: 'شرط پژوهشی دیده نشد',
  NOT_APPLICABLE: 'برای این نوع نماد کاربرد ندارد', INSUFFICIENT_DATA: 'دادهٔ ناکافی',
};
const lifecycle = {
  CREATED: 'ثبت‌شده', WAITING_CONFIRMATION: 'منتظر تأیید', ACTIVE: 'تمرین فعال',
  INVALIDATED: 'باطل‌شده', EXPIRED: 'منقضی‌شده', TARGET_REACHED: 'هدف ثبت شد',
  STOP_REACHED: 'حد زیان ثبت شد', CLOSED: 'تمرین بسته شد',
  FAILED: 'انجام‌نشده', FILLED: 'انجام کامل', PARTIAL: 'انجام جزئی',
};
const strategyRules = {
  trend_pullback: ['روند صعودی، اصلاح زیر میانگین و بازگشت مومنتوم', 'شکست روند یا خروج طبق برنامه', 'از دست رفتن روند'],
  breakout_confirmation: ['بسته‌شدن بالای مقاومت با حجم بیشتر از میانگین', 'شکست ناموفق یا خروج طبق برنامه', 'بازگشت زیر مقاومت'],
  mean_reversion: ['فاصله زیر میانگین بیش از نوسان تاریخی همراه با بازگشت مومنتوم', 'بازگشت به میانگین یا خروج طبق برنامه', 'شکست تازه به سمت پایین'],
  gold_fund_valuation: ['تخفیف نسبت به ارزش خالص دارایی همراه با تأیید طلا و ارز', 'از بین رفتن تخفیف یا خروج طبق برنامه', 'ارزش خالص دارایی کهنه یا رد تأیید طلا و ارز'],
  volume_confirmation: ['حجم بیشتر از میانگین پنج جلسهٔ قبل', 'نیازمند قاعدهٔ مستقل خروج', 'از بین رفتن تأیید حجم'],
  risk_based_exit: ['داشتن موقعیت ثبت‌شده', 'رسیدن قیمت خرید قابل‌اجرا به حد زیان', 'نامشخص بودن وضعیت موقعیت یا سفارش‌ها'],
};
const restrictions = {
  price_currency: 'واحد پول قیمت بازار', transaction_costs: 'کارمزد و مالیات', bid_ask_spread: 'اختلاف قیمت خرید و فروش',
  executable_liquidity: 'نقدشوندگی قابل اجرا', price_limits: 'دامنه نوسان', order_queues: 'صف خرید و فروش',
  suspensions: 'توقف نماد', market_session: 'وضعیت جلسهٔ معاملاتی', portfolio_exposure: 'سقف ریسک و وزن سبد',
  partial_fill_assumptions: 'انجام جزئی یا ناموفق سفارش',
};
const analyticalInputs = {
  buyer_seller_power: 'قدرت خریدار به فروشنده', individual_money_flow: 'ورود و خروج پول حقیقی',
  market_regime: 'وضعیت کلی بازار', nav_premium: 'ارزش خالص دارایی و حباب صندوق',
  global_gold: 'طلای جهانی', exchange_rates: 'نرخ ارز داخلی', news_sentiment: 'احساسات خبری', forecast: 'پیش‌بینی مدل',
  corporate_actions: 'رویدادها و تعدیل‌های شرکتی', equity_benchmark: 'شاخص مرجع سهام', leverage_terms: 'شرایط و ضریب اهرم',
  distributions: 'سودهای توزیع‌شده', yield_context: 'بازده و نرخ مرجع درآمد ثابت',
};
const featureLabels = {
  relative_volume: 'حجم نسبی', momentum: 'تغییر پایانی', trend: 'روند کوتاه نسبت به میانگین',
  pullback: 'فاصله از میانگین', volatility: 'نوسان تاریخی روزانه',
};
const numerical = new Intl.NumberFormat('fa-IR', { maximumFractionDigits: 2 });
const percent = new Intl.NumberFormat('fa-IR', { style: 'percent', maximumFractionDigits: 2 });
const unavailable = 'ناموجود';
const date = (value) => value ? formatPersianDate(value) : unavailable;
const utc = (value) => value ? formatPersianUtcTimestamp(value) : unavailable;

async function get(path, signal) {
  const response = await fetch(path, { signal, cache: 'no-store' });
  if (!response.ok) throw new Error('Request failed');
  return response.json();
}

const technical = {
  ema20_distance: ['فاصله از میانگین نمایی ۲۰ جلسه', 'فاصلهٔ قیمت پایانی از میانگین وزن‌دارِ قیمت‌های اخیر.', true],
  atr14_fraction: ['دامنهٔ واقعی میانگین (ATR)', 'اندازهٔ معمول حرکت روزانه با احتساب شکاف قیمت. به درصد قیمت پایانی نمایش داده می‌شود.', true],
  rsi14: ['قدرت نسبی (RSI)', 'نسبت حرکت‌های صعودی به مجموع حرکت‌های صعودی و نزولی در مقیاس صفر تا صد.', false],
  macd_histogram_fraction: ['هیستوگرام مکدی (MACD)', 'فاصلهٔ مکدی از خط سیگنال به نسبت قیمت پایانی. تغییر این فاصله نشانه‌ای از تغییر مومنتوم است.', true],
  adx14: ['قدرت روند (ADX)', 'قدرت روند در مقیاس صفر تا صد. این شاخص جهت روند را مشخص نمی‌کند.', false],
  bollinger20_position: ['موقعیت در باند بولینگر', 'صفر معادل باند پایین و یک معادل باند بالاست. مقدار می‌تواند خارج از این بازه باشد.', false],
};

function TechnicalCoverage({ coverage, symbol }) {
  if (!coverage) return null;
  return (
    <PersistentDetails preference={`technical:${symbol}`}>
      <summary>پوشش داده و شاخص‌های روزانه</summary>
      <p>{numerical.format(coverage.accepted_sessions)} جلسهٔ معتبر از {date(coverage.first_session)} تا {date(coverage.last_session)} · {numerical.format(coverage.reference_continuous_sessions)} جلسهٔ انتهایی با مرجع قیمت پیوسته</p>
      <p>تقویم کامل جلسات و تازگی داده برای اجرای معامله تأیید نشده است.</p>
      <dl className="plan-fields">
        {Object.entries(technical).map(([key, [title, description, isPercent]]) => {
          const value = coverage.features[key];
          return <div key={key}><dt>{title}</dt><dd>{value == null ? unavailable : (isPercent ? percent : numerical).format(value)}</dd><small>{description}</small></div>;
        })}
      </dl>
      {coverage.source_url && <a className="evidence-link" href={coverage.source_url}>منبع <bdi dir="ltr">TSETMC ↗</bdi></a>}
    </PersistentDetails>
  );
}

const fundProfiles = {gold:'طلا',equity:'سهامی',fixed_income:'درآمد ثابت',leveraged:'اهرمی',index:'شاخصی',sector:'بخشی'};
const fundInputs = {nav:'ارزش خالص دارایی (NAV)',domestic_gold:'طلای داخلی',exchange_rates:'نرخ ارز',equity_benchmark:'شاخص مرجع سهام',yield_context:'بازده و نرخ مرجع',distributions:'سود توزیعی',leverage_terms:'شرایط اهرم',benchmark:'شاخص مرجع',tracking_difference:'اختلاف بازده با شاخص',equal_weight_benchmark:'شاخص هم‌وزن مرجع',sector_benchmark:'شاخص صنعت',holdings:'ترکیب دارایی‌ها',instrument_identity:'هویت نماد',classification:'تأیید نوع صندوق',technical_history:'تاریخچه پیوسته کافی'};

function FundResearchPanel({ research }) {
  if (!research) return null;
  return <section className="market-technical" aria-label="تحلیل اختصاصی صندوق">
    <h3>تحلیل اختصاصی صندوق · {fundProfiles[research.profile]}</h3>
    <p className="analysis-note">{research.profile_status === 'VERIFIED_CLASSIFICATION' ? 'نوع کلی صندوق تأیید شده' : 'پروفایل پژوهشی؛ طبقه‌بندی هنوز تأیید نشده'} · {research.identity_status === 'MAPPED' ? 'نماد دارای شناسه' : 'شناسه نامشخص'}</p>
    <dl className="plan-fields">
      <div><dt>ارزش خالص دارایی تأییدشده</dt><dd>{research.nav == null ? unavailable : numerical.format(research.nav)}</dd></div>
      {research.provider_nav && <>
        <div><dt>ارزش ابطال گزارش‌شده</dt><dd>{numerical.format(Number(research.provider_nav.redemption))}</dd></div>
        <div><dt>ارزش صدور گزارش‌شده</dt><dd>{numerical.format(Number(research.provider_nav.subscription))}</dd></div>
        <div><dt>اختلاف صدور و ابطال</dt><dd>{percent.format(research.provider_nav.subscription_difference)}</dd></div>
        <div><dt>تاریخ ارزش‌گذاری منبع</dt><dd>{date(research.provider_nav.session_date)} · <bdi>{research.provider_nav.source_clock}</bdi></dd></div>
        <div><dt>زمان دریافت (UTC)</dt><dd>{utc(research.provider_nav.retrieved_at_utc)}</dd></div>
        <div><dt>وضعیت ارزش‌گذاری</dt><dd>مشاهده شده؛ واحد و تازگی تأیید نشده</dd><small><a href={research.provider_nav.source_url}>منبع TSETMC</a></small></div>
      </>}
      <div><dt>حباب نسبت به NAV</dt><dd>{research.nav_premium == null ? unavailable : percent.format(research.nav_premium)}</dd></div>
      <div><dt>بازده شاخص مرجع</dt><dd>{research.benchmark_return == null ? unavailable : percent.format(research.benchmark_return)}</dd></div>
      <div><dt>آمادگی تحلیل تکنیکال</dt><dd>{research.technical_status === 'AVAILABLE' ? 'پنجره پایه موجود' : 'داده ناکافی'}</dd></div>
      <div><dt>تاریخ مشاهده</dt><dd>{date(research.observation_session)}</dd></div>
      <div><dt>آمادگی ورود</dt><dd>تأیید نشده</dd></div>
    </dl>
    <p>داده‌های تکمیلی لازم: {research.missing_inputs.map(key => fundInputs[key] ?? key).join('، ')}.</p>
    <p className="analysis-note">حباب و ارزش‌گذاری از قیمت تاریخی به تنهایی قابل محاسبه نیستند. امتیاز سهام به صندوق‌ها تعمیم داده نمی‌شود.</p>
  </section>;
}

function DecisionPlan({ row }) {
  const plan = row.plan;
  const found = row.strategies.filter((item) => item.status === 'DETECTED');
  const [entryTone, entryLabel] = entryIndicator(row);
  const [evidenceTone, evidenceLabel] = evidenceIndicator(row.features);
  return (
    <PersistentDetails preference={`plan:${row.symbol}`} className={`evidence-card decision-card decision-card--${entryTone}`}>
      <summary>
        <strong>{row.symbol}</strong>
        <span>{classifications[row.classification?.type] ?? 'نوع دارایی نامشخص'}</span>
        <span>{row.paper_quantity ? `دارایی آزمایشی: ${numerical.format(row.paper_quantity)}` : 'بدون دارایی آزمایشی'}</span>
        <span className="decision-indicators">
          <span className={`decision-badge decision-badge--${evidenceTone}`}>{evidenceLabel}</span>
          <span className={`decision-badge decision-badge--${entryTone}`}>{entryLabel}</span>
        </span>
      </summary>
      <div className="evidence-body">
        <h3>طرح معامله و زمان‌بندی</h3>
        <p>شواهد فعلی تنها برای بررسی پژوهشی هستند. شرایط ورود یا خروج قابل‌اجرا هنوز احراز نشده‌اند.</p>
        <dl className="plan-fields">
          <div><dt>زمان ایجاد سیگنال (UTC)</dt><dd>{utc(plan.signal_created_at)}</dd></div>
          <div><dt>تاریخ جلسه</dt><dd>{date(plan.data_freshness.session_date)}</dd></div>
          <div><dt>زمان دریافت داده (UTC)</dt><dd>{utc(plan.data_freshness.retrieved_at_utc)}</dd></div>
          <div><dt>تازگی داده برای اجرا</dt><dd>تأیید نشده</dd></div>
          <div><dt>زمان سپری‌شده از دریافت</dt><dd>{plan.data_freshness.retrieval_age_seconds == null ? unavailable : `${numerical.format(Math.floor(plan.data_freshness.retrieval_age_seconds / 60))} دقیقه`}</dd></div>
          {[
            ['trading_horizon', 'افق معامله'], ['entry_price_zone', 'ناحیهٔ ورود'],
            ['stop_loss', 'حد زیان'], ['take_profit_targets', 'اهداف سود'], ['expected_holding_period', 'مدت نگهداری'],
            ['potential_reward', 'بازده بالقوه'], ['potential_risk', 'ریسک بالقوه'], ['reward_to_risk_ratio', 'نسبت بازده به ریسک'],
          ].map(([key, title]) => <div key={key}><dt>{title}</dt><dd>{plan[key] ?? unavailable}</dd></div>)}
          <div><dt>انقضای سیگنال (UTC)</dt><dd>{utc(plan.signal_expiration)}</dd></div>
        </dl>
        <h3>شواهد موافق و مخالف</h3>
        <p>{plan.supporting_evidence.map((key) => strategies[key]).join('، ') || 'شاهد کافی برای تأیید مشاهده نشد.'}</p>
        <p>{plan.contradicting_evidence.map((key) => strategies[key]).join('، ') || 'شاهد مخالفِ قابل اتکا در داده‌های فعلی ثبت نشده است.'}</p>
        <h3>تأیید ورود و ابطال</h3>
        {found.length ? <ul>{found.map((item) => <li key={item.strategy}>{strategies[item.strategy]}: {strategyRules[item.strategy][0]} ← ابطال: {strategyRules[item.strategy][2]}</li>)}</ul> : <p>{unavailable}</p>}
        {row.instrument_requirements.length > 0 && <p>دادهٔ تکمیلی لازم برای این نوع دارایی: {row.instrument_requirements.map((key) => analyticalInputs[key]).join('، ')}.</p>}
        <h3>محدودیت‌های اجرای بررسی‌نشده</h3>
        <p>{plan.execution_restrictions.map((key) => restrictions[key]).join('، ')}. اجرای حد زیان یا هدف تضمین نمی‌شود.</p>
        <FundResearchPanel research={row.fund_research} />
        <TechnicalCoverage coverage={row.coverage} symbol={row.symbol} />
        <PersistentDetails preference={`rules:${row.symbol}`}><summary>مشاهدات و وضعیت راهبردها</summary>
          <dl className="plan-fields">
            {Object.entries(featureLabels).map(([key, label]) => (
              <div key={key}><dt>{label}</dt><dd>{row.features[key] == null ? unavailable : key === 'relative_volume' ? `${numerical.format(row.features[key])} برابر` : percent.format(row.features[key])}</dd></div>
            ))}
          </dl>
          <p>حجم نسبی، حجم جلسه نسبت به میانگین پنج جلسهٔ قبلی است. نوسان تاریخی پراکندگی تغییرات روزانه را می‌سنجد و جهت آینده را نشان نمی‌دهد.</p>
          <ul>{row.strategies.map((item) => (
            <li key={item.strategy}>
              <strong>{strategies[item.strategy]}</strong> · {strategyStates[item.validation]} · {strategyStates[item.status]}
              {item.status !== 'NOT_APPLICABLE' && <p>ورود: {strategyRules[item.strategy][0]} · خروج: {strategyRules[item.strategy][1]} · ابطال: {strategyRules[item.strategy][2]}</p>}
            </li>
          ))}</ul>
          {row.classification && <a className="evidence-link" href={row.classification.source_url}>منبع تأیید نوع دارایی ↗</a>}
        </PersistentDetails>
      </div>
    </PersistentDetails>
  );
}

function PaperPortfolio({ portfolio, rows, signals, reload }) {
  const [symbol, setSymbol] = useState('');
  const [side, setSide] = useState('BUY');
  const [formStatus, setFormStatus] = useState('');
  const [busy, setBusy] = useState(false);
  const position = portfolio?.positions.find((item) => item.symbol === symbol);
  const requestId = React.useRef(null);

  const submit = async (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    const values = new FormData(form);
    const filled = Number(values.get('filled'));
    const link = position ? position.signal_id : Number(values.get('signal')) || null;
    const payload = {
      symbol, side, requested_quantity: Number(values.get('requested')), filled_quantity: filled,
      unit_price_irr: filled ? values.get('price') : null, fees_irr: values.get('fees'),
      signal_id: link,
    };
    const fingerprint = JSON.stringify(payload);
    if (requestId.current?.fingerprint !== fingerprint) {
      requestId.current = { fingerprint, value: crypto.randomUUID() };
    }
    const token = document.cookie.split('; ').find((part) => part.startsWith('csrftoken='))?.split('=')[1];
    setBusy(true);
    setFormStatus('');
    try {
      const response = await fetch('/api/trading/paper-portfolio', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': token ?? '' },
        body: JSON.stringify({ ...payload, request_id: requestId.current.value }),
      });
      if (!response.ok) throw new Error('Paper fill rejected');
      requestId.current = null;
      form.reset();
      setSymbol('');
      setSide('BUY');
      setFormStatus('اجرای آزمایشی ثبت شد.');
      reload();
    } catch {
      setFormStatus('ثبت انجام نشد. مقدار، قیمت، کارمزد و موجودی موقعیت را بررسی کنید.');
    } finally {
      setBusy(false);
    }
  };

  return (
    <PersistentDetails preference="paper-portfolio" className="market-disclosure" id="paper-portfolio">
      <summary>سبد معاملات آزمایشی</summary>
      <div className="panel trading-content">
        <p>ثبت دستیِ تمرین. قیمت و کارمزد را به ریال وارد کنید. وضعیت اجرای واقعی بازار از این ثبت قابل استنباط نیست.</p>
        {portfolio === null && <p role="status">اطلاعات سبد در دسترس نیست.</p>}
        {portfolio && (
          <>
            <h3>موقعیت‌ها</h3>
            {portfolio.positions.length ? <ul>{portfolio.positions.map((item) => (
              <li key={item.symbol}>{item.symbol} · {numerical.format(item.quantity)} سهم یا واحد · بهای تمام‌شده: {numerical.format(item.cost_basis_irr)} ریال · سهم از بهای سبد: {percent.format(item.cost_basis_share)}</li>
            ))}</ul> : <p>موقعیت آزمایشی ثبت نشده است.</p>}
            <p>سود یا زیان تحقق‌یافته: {portfolio.realized_net_irr == null ? unavailable : `${numerical.format(portfolio.realized_net_irr)} ریال`}</p>
            <form className="paper-form" onSubmit={submit}>
              <label>نماد<select required value={symbol} onChange={(event) => setSymbol(event.target.value)}><option value="">انتخاب نماد</option>{rows.map((row) => <option key={row.symbol}>{row.symbol}</option>)}</select></label>
              <label>نوع اجرا<select value={side} onChange={(event) => setSide(event.target.value)}><option value="BUY">خرید آزمایشی</option><option value="SELL">فروش آزمایشی</option></select></label>
              <label>تعداد درخواستی<input name="requested" type="number" min="1" max="1000000000" required /></label>
              <label>تعداد انجام‌شده<input name="filled" type="number" min="0" max="1000000000" required /></label>
              <label>قیمت هر واحد (ریال)<input name="price" type="number" min="0.01" step="0.01" max="1000000000000" /></label>
              <label>مجموع کارمزد (ریال)<input name="fees" type="number" min="0" step="0.01" defaultValue="0" required /></label>
              <label>پیوند به سیگنال آزمایشی
                {position ? <output>{position.signal_id ? numerical.format(position.signal_id) : 'بدون پیوند'}</output> : (
                  <select name="signal" key={symbol}><option value="">بدون پیوند</option>
                    {signals.filter((item) => item.symbol === symbol && item.state === 'WAITING_CONFIRMATION').map((item) => <option value={item.id} key={item.id}>{strategies[item.strategy]} · {date(item.session_date)}</option>)}
                  </select>
                )}
              </label>
              <button className="refresh-button" disabled={busy}>ثبت اجرای آزمایشی</button>
              <p role="status">{formStatus}</p>
            </form>
            <h3>اجراهای اخیر</h3>
            {portfolio.fills.length ? <ul>{portfolio.fills.map((item) => (
              <li key={item.request_id}>{item.symbol} · {item.side === 'BUY' ? 'خرید' : 'فروش'} · {lifecycle[item.execution]} · {numerical.format(item.filled_quantity)} از {numerical.format(item.requested_quantity)} · {utc(item.recorded_at)} (UTC)</li>
            ))}</ul> : <p>اجرایی ثبت نشده است.</p>}
          </>
        )}
      </div>
    </PersistentDetails>
  );
}


function DecisionCockpit({ report, loading, mode }) {
  const [category, setCategory] = usePreference('cockpit-filter', 'ALL');
  const [symbol, setSymbol] = usePreference('cockpit-symbol', null);
  const rows = Array.isArray(report?.symbols) ? report.symbols : [];
  const visible = category === 'ALL' ? rows : rows.filter(row => row.status === category);
  const selected = visible.find(row => row.symbol === symbol) ?? visible[0];
  const plan = selected?.plan;
  const [tone, entryLabel] = selected ? entryIndicator(selected) : ['unknown', 'نامشخص'];
  const [evidenceTone, evidenceLabel] = selected ? evidenceIndicator(selected.features) : ['unknown', 'نامشخص'];
  const detected = (selected?.strategies ?? []).filter(item => item.status === 'DETECTED');
  const formatField = value => value == null || value === '' || (Array.isArray(value) && !value.length)
    ? unavailable : Array.isArray(value) ? value.map(formatField).join('، ') : typeof value === 'object' ? unavailable : typeof value === 'number' ? numerical.format(value) : String(value);
  const fields = [
    ['entry_price_zone', 'ناحیه ورود'], ['stop_loss', 'حد زیان'],
    ['take_profit_targets', 'اهداف سود'], ['reward_to_risk_ratio', 'نسبت بازده به ریسک'],
    ['expected_holding_period', 'مدت نگهداری'], ['potential_reward', 'بازده بالقوه'],
    ['potential_risk', 'ریسک بالقوه'],
  ];
  return (
    <section id="decision-cockpit" className="panel cockpit" aria-labelledby="cockpit-title">
      <header className="cockpit-header">
        <div><span className="cockpit-eyebrow">AI TRADING DECISION COCKPIT</span><h2 id="cockpit-title">مرکز تصمیم‌گیری نوسان‌گیری</h2><span className="cockpit-eyebrow">{mode === 'SWING' ? 'پژوهش چندروزه · افق ۱ تا ۵ جلسه' : 'پژوهش درون‌روزی · داده ناکافی'}</span></div>
        <span className="readiness-code">فقط پژوهشی · <bdi dir="ltr">NOT_READY</bdi></span>
      </header>
      <div className="cockpit-body">
        <div className="cockpit-kpis" aria-label="فیلتر وضعیت پژوهشی نمادها">
          {['ALL', 'BUY', 'WATCH', 'WAIT', 'HOLD', 'SELL', 'AVOID', 'INSUFFICIENT_DATA'].map(key => (
            <button type="button" className="cockpit-kpi" key={key} data-status={key} aria-pressed={category === key} onClick={() => setCategory(key)}>
              <span>{key === 'ALL' ? 'همه نمادها' : labels[key]}</span>
              <strong>{report ? numerical.format(key === 'ALL' ? rows.length : rows.filter(row => row.status === key).length) : '—'}</strong>
            </button>
          ))}
        </div>
        <div className="cockpit-grid">
          <div className="cockpit-list">
            <h3>دیده‌بان شخصی · فرصت‌های پژوهشی</h3>
            <p className="cockpit-disclaimer">نمادهای دیده‌بان شخصی؛ نمادهای فاقد هویت تأییدشده با داده ناکافی نمایش داده می‌شوند. فرصت‌های کل بازار در بخش اسکن بازار قرار دارند.</p>
            {loading ? <p role="status">در حال دریافت داده…</p> : !report ? <p role="status">داده در دسترس نیست.</p> : !visible.length ? <p>نمادی در این وضعیت وجود ندارد.</p> :
              <div className="cockpit-scroll"><table className="cockpit-table"><thead><tr><th scope="col">نماد</th><th scope="col">شرط پژوهشی</th><th scope="col">وضعیت</th></tr></thead><tbody>
              {visible.map(row => {
                const hits = (row.strategies ?? []).filter(item => item.status === 'DETECTED');
                return <tr key={row.symbol} className={selected?.symbol === row.symbol ? 'is-selected' : undefined}><th scope="row"><button type="button" className="cockpit-symbol" aria-pressed={selected?.symbol === row.symbol} onClick={() => setSymbol(row.symbol)}>{row.symbol}</button></th><td>{hits.map(item => strategies[item.strategy] ?? item.strategy).join('، ') || 'تأیید نشده'}</td><td><bdi dir="ltr">{row.status}</bdi></td></tr>;
              })}
              </tbody></table></div>}
          </div>
          <div className="cockpit-inspector" aria-live="polite">
            <h3>{selected ? 'جزئیات پژوهش · ' + selected.symbol : 'جزئیات فرصت معاملاتی'}</h3>
            {selected ? <>
              <div className="decision-color-guide"><span className={'decision-badge decision-badge--' + evidenceTone}>{evidenceLabel}</span><span className={'decision-badge decision-badge--' + tone}>{entryLabel}</span></div>
              <p className="cockpit-disclaimer">جلسه داده: {date(plan?.data_freshness?.session_date)} · زمان دریافت (UTC): {utc(plan?.data_freshness?.retrieved_at_utc)}</p>
              <p>{detected.map(item => strategies[item.strategy] ?? item.strategy).join('، ') || 'شرط پژوهشی تأیید نشده است.'}</p>
              <dl className="plan-fields">{fields.map(([key, title]) => <div key={key}><dt>{title}</dt><dd>{formatField(plan?.[key])}</dd></div>)}<div><dt>احتمال موفقیت</dt><dd>اعتبارسنجی نشده</dd></div></dl>
              <p className="cockpit-disclaimer">شواهد مخالف: {(plan?.contradicting_evidence ?? []).map(key => strategies[key] ?? key).join('، ') || 'شاهد مخالف ثبت نشده؛ به معنی نبود ریسک نیست.'}</p>
              <FundResearchPanel research={selected.fund_research} />
              <p className="cockpit-status">ورود یا خروج قابل اجرا تأیید نشده است.</p>
            </> : <p className="cockpit-disclaimer">برای مشاهده شواهد، نمادی را انتخاب کنید.</p>}
            <div className="cockpit-actions">{mode === "SWING" && <a className="refresh-button" href="#market-scanner">فرصت‌های منتخب کل بازار</a>}<a className="refresh-button" href="#trading-title">بررسی کامل پیشنهادها</a><a className="refresh-button" href="https://d.easytrader.ir/" target="_blank" rel="noopener noreferrer">EasyTrader ↗</a></div>
          </div>
        </div>
        <p className="cockpit-disclaimer">داده‌ها از API پیشنهادهای معاملاتی خوانده می‌شوند؛ مالکیت فقط مربوط به سبد آزمایشی است. هیچ سفارش واقعی از این سامانه ارسال نمی‌شود.</p>
      </div>
    </section>
  );
}


function HistoricalCoverage({ report, loading }) {
  const rows = Array.isArray(report?.symbols) ? report.symbols : [];
  const validCount = row => Number.isInteger(row.coverage?.accepted_sessions) && row.coverage.accepted_sessions >= 0 ? row.coverage.accepted_sessions : null;
  const continuous = row => Number.isInteger(row.coverage?.reference_continuous_sessions) && row.coverage.reference_continuous_sessions >= 0 ? row.coverage.reference_continuous_sessions : null;
  const known = rows.filter(row => validCount(row) !== null);
  const covered = rows.filter(row => validCount(row) >= 21 && continuous(row) >= 21);
  const latest = rows.reduce((value, row) => typeof row.coverage?.last_session === 'string' && row.coverage.last_session > value ? row.coverage.last_session : value, '');
  const display = value => value == null ? '—' : numerical.format(value);
  return (
    <section id="historical-coverage" className="panel coverage-panel" aria-labelledby="coverage-title">
      <header className="cockpit-header"><div><span className="cockpit-eyebrow">MARKET DATA QUALITY</span><h2 id="coverage-title">کیفیت و پوشش تاریخچه بازار</h2><span className="cockpit-eyebrow">دیده‌بان پژوهشی · داده‌های روزانه ذخیره‌شده</span></div><span className="readiness-code">تقویم و تازگی اجرایی تأیید نشده</span></header>
      <div className="cockpit-body">
        {loading ? <p role="status">در حال دریافت پوشش تاریخچه…</p> : !report ? <p role="status">اطلاعات پوشش در دسترس نیست.</p> : <>
          <dl className="coverage-kpis">
            <div><dt>نمادهای دیده‌بان</dt><dd>{display(rows.length)}</dd></div>
            <div><dt>پوشش گزارش‌شده</dt><dd>{display(known.length)} از {display(rows.length)}</dd></div>
            <div><dt>حداقل ۲۱ جلسه پیوسته</dt><dd>{display(covered.length)} از {display(rows.length)}</dd></div>
            <div><dt>آخرین جلسه مشاهده‌شده در دیده‌بان</dt><dd>{date(latest)}</dd></div>
          </dl>
          <div className="coverage-scroll" tabIndex={0} role="region" aria-label="پوشش تاریخچه به تفکیک نماد">
            <table className="cockpit-table coverage-table"><thead><tr>{['نماد','جلسات معتبر','جلسات پیوسته','پوشش نسبت به هدف ۱۲۰ جلسه','اولین جلسه','آخرین جلسه','بررسی پنجره روند'].map(label => <th key={label} scope="col">{label}</th>)}</tr></thead>
            <tbody>{rows.map(row => {
              const accepted = validCount(row), chain = continuous(row);
              const windowReady = accepted !== null && chain !== null && accepted >= 21 && chain >= 21;
              const countKnown = accepted !== null && chain !== null;
              const width = accepted === null ? 0 : Math.min(100, accepted / 120 * 100);
              return <tr key={row.symbol}><th scope="row">{row.symbol}</th><td>{display(accepted)}</td><td>{display(chain)}</td><td>{accepted === null ? 'نامشخص' : <><div className="coverage-meter" aria-hidden="true"><span style={{width: width + '%'}}/></div><small>{display(Math.round(width))}٪ از هدف جمع‌آوری</small></>}</td><td>{date(row.coverage?.first_session)}</td><td>{date(row.coverage?.last_session)}</td><td><span className={'decision-badge decision-badge--' + (windowReady ? 'aligned' : countKnown ? 'pending' : 'unknown')}>{windowReady ? 'پنجره کافی' : countKnown ? 'نیاز به داده یا پیوستگی بیشتر' : 'نامشخص'}</span>{latest && row.coverage?.last_session && row.coverage.last_session < latest && <small className="coverage-lag">قدیمی‌تر از آخرین مشاهده دیده‌بان</small>}</td></tr>;
            })}</tbody></table>
            {!rows.length && <p>نمادی در گزارش وجود ندارد.</p>}
          </div>
          <p className="cockpit-disclaimer">هدف ۱۲۰ جلسه، اندازه پنجره جمع‌آوری است نه درصد کامل بودن تقویم معاملات. پیوستگی فقط تطبیق مرجع قیمت را نشان می‌دهد و تعدیل شرکتی یا تازگی قابل اجرا را تأیید نمی‌کند. پنجره ۲۱ جلسه‌ای برای بررسی روند است، نه مجوز ورود یا اعتبارسنجی راهبرد.</p>
        </>}
        <PersistentDetails preference="coverage-collection-help"><summary>راهنمای به‌روزرسانی داده‌های ذخیره‌شده</summary><p>از پوشه پروژه در ترمینال اجرا کنید، سپس داشبورد را به‌روزرسانی کنید.</p><pre dir="ltr" className="coverage-command">docker compose exec backend python -m django collect_tsetmc_history{'\n'}docker compose exec backend python -m django collect_market_scan_history --sessions 45 --top-up</pre><p className="cockpit-disclaimer">جمع‌آوری بازار گسترده جدا از دیده‌بان پژوهشی است. اجرای این دستورات به دسترسی منبع وابسته است.</p></PersistentDetails>
      </div>
    </section>
  );
}

export function TradingDashboard({ refresh }) {
  const [report, setReport] = useState(undefined);
  const [portfolio, setPortfolio] = useState(undefined);
  const [signals, setSignals] = useState(undefined);
  const [reloadId, setReloadId] = useState(0);
  const routeMode = new URLSearchParams(location.search).get('trading_mode');
  const [modePreference, setModePreference] = usePreference('trading-mode', 'SWING');
  const [mode, setMode] = useState(() => {
    if (['SWING', 'INTRADAY'].includes(routeMode)) return routeMode;
    return modePreference === 'INTRADAY' ? 'INTRADAY' : 'SWING';
  });

  const selectMode = (nextMode) => {
    const url = new URL(location.href);
    url.searchParams.set('trading_mode', nextMode);
    history.replaceState(null, '', url);
    if (nextMode !== mode) setReport(undefined);
    setMode(nextMode);
    setModePreference(nextMode);
  };
  const [filter, setFilter] = usePreference('decision-filter', 'WATCH');

  useEffect(() => {
    const controller = new AbortController();
    const signal = AbortSignal.any([controller.signal, AbortSignal.timeout(10000)]);
    for (const [path, setValue] of [
      [`recommendations?trading_mode=${mode}`, setReport], ['paper-portfolio', setPortfolio], ['signals', setSignals],
    ]) {
      get(`/api/trading/${path}`, signal).then(
        (value) => { if (!controller.signal.aborted) setValue(value); },
        () => { if (!controller.signal.aborted) setValue(null); },
      );
    }
    return () => controller.abort();
  }, [refresh, reloadId, mode]);

  const currentReport = report?.trading_mode === mode ? report : null;
  const rows = currentReport?.symbols ?? [];
  const selectedMode = currentReport?.trading_modes[mode];
  const visible = rows.filter((row) => row.status === filter);
  const signalRows = signals?.signals ?? [];

  return (
    <div id="trading-recommendations">
      <DecisionCockpit report={currentReport} loading={report === undefined} mode={mode} />
      {mode === 'SWING' && <HistoricalCoverage report={currentReport} loading={report === undefined} />}
      <section className="panel" aria-labelledby="trading-title">
        <div className="panel-heading"><h2 id="trading-title">پیشنهادهای معاملاتی</h2><span className="readiness-code">فقط آزمایشی · <bdi dir="ltr">NOT_READY</bdi></span></div>
        <div className="trading-content">
          <p>فعلاً هیچ پیشنهاد قابل اجرای خرید، نگهداری یا فروش فعال نیست. وضعیت مالکیت فقط از سبد آزمایشی محاسبه می‌شود.</p>
          <div className="decision-filters" aria-label="افق معامله">
            <button type="button" className="decision-filter" aria-pressed={mode === 'SWING'} onClick={() => selectMode('SWING')}>نوسان‌گیری چندروزه</button>
            <button type="button" className="decision-filter" aria-pressed={mode === 'INTRADAY'} onClick={() => selectMode('INTRADAY')}>درون‌روزی</button>
          </div>
          {mode === 'INTRADAY' ? (
            <p className="analysis-note">حالت درون‌روزی دادهٔ کافی ندارد. کندل‌های درون‌روزی، تقویم و شرایط اجرای جلسه هنوز تأیید نشده‌اند.</p>
          ) : (
            <p className="analysis-note">افق پژوهش: {selectedMode ? selectedMode.target_sessions.map((value) => numerical.format(value)).join(' تا ') : '۱ تا ۵'} جلسهٔ معاملاتی. رتبه‌بندی فرصت و آمادگی ورود هر دو <bdi dir="ltr">NOT_READY</bdi> هستند.</p>
          )}
          {mode === 'SWING' && <>
          <div className="decision-filters" aria-label="فیلتر وضعیت پیشنهادها">
            {Object.entries(labels).map(([key, label]) => (
              <button key={key} type="button" className="decision-filter" aria-pressed={key === filter} onClick={() => setFilter(key)}>{label} <small>{report ? numerical.format(rows.filter((row) => row.status === key).length) : '—'}</small></button>
            ))}
          </div>
          <p className="decision-color-guide"><span className="decision-badge decision-badge--aligned">آبی: شواهد هم‌سو</span> <span className="decision-badge decision-badge--pending">کهربایی: در انتظار تأیید ورود</span> <span className="decision-badge decision-badge--ready">سبز: ورود تأییدشده</span> <span>احتمال موفقیت: نامشخص</span></p>
          <div aria-live="polite">
            {report === undefined && <p>در حال بررسی داده‌ها و راهبردها…</p>}
            {report === null && <p>نتایج در دسترس نیست. <bdi dir="ltr">INSUFFICIENT_DATA</bdi></p>}
            {report && !visible.length && <p>نمادی در این وضعیت وجود ندارد.</p>}
            {visible.map((row) => <DecisionPlan key={row.symbol} row={row} />)}
          </div>
          </>}
          <PersistentDetails className="trade-readiness" preference="trading-readiness">
            <summary>آمادگی داده، اعتبار راهبرد و نتایج تاریخی</summary>
            <p>برای رتبه‌بندی یا توصیهٔ قابل اجرا، کیفیت خارج از نمونه، نقدشوندگی، ریسک و بازده خالص باید تأیید شوند.</p>
            <p>ارزیابی تاریخی: دادهٔ ناکافی <bdi dir="ltr">INSUFFICIENT_DATA</bdi></p>
            {signals?.paper_summaries?.length > 0 && (
              <>
                <p>خلاصهٔ تمرین‌های بسته‌شده با قیمت‌های واردشده توسط کاربر</p>
                <ul>{signals.paper_summaries.map((item) => (
                  <li key={`${item.strategy}-${item.version}`}>{strategies[item.strategy]} · نسخهٔ <bdi>{item.version}</bdi> · {numerical.format(item.exercises)} تمرین · خالص {numerical.format(item.net_irr)} ریال · هزینه {numerical.format(item.fees_irr)} ریال</li>
                ))}</ul>
              </>
            )}
            <p>ورودی‌های غیرفعال: {['buyer_seller_power', 'individual_money_flow', 'market_regime', 'nav_premium', 'global_gold', 'exchange_rates', 'news_sentiment', 'forecast'].map((key) => analyticalInputs[key]).join('، ')}.</p>
          </PersistentDetails>
        </div>
      </section>
      {mode === 'SWING' && <MarketScanner refresh={refresh} />}
      <PersistentDetails preference="signal-history" className="market-disclosure" id="signal-history">
        <summary>تاریخچهٔ سیگنال‌ها</summary>
        <div className="panel trading-content">
          {signals === null && <p role="status">تاریخچه در دسترس نیست.</p>}
          {signals && !signalRows.length && <p>سیگنال آزمایشی ثبت نشده است.</p>}
          {signalRows.map((item) => (
            <details className="evidence-card" key={item.id}>
              <summary>{item.symbol} · {strategies[item.strategy]} · {lifecycle[item.state]} · آزمایشی</summary>
              <div className="evidence-body">
                <p>ایجاد: {utc(item.created_at)} (UTC)</p>
                <ol>{item.events.map((event) => <li key={event.state}>{lifecycle[event.state]} · {utc(event.recorded_at)} (UTC)</li>)}</ol>
                <p>{item.outcome ? `نتیجهٔ ثبت دستی: ${numerical.format(item.outcome.net_irr)} ریال پس از کارمزد ${numerical.format(item.outcome.fees_irr)} ریال` : 'نتیجه‌ای ثبت نشده است.'}</p>
              </div>
            </details>
          ))}
        </div>
      </PersistentDetails>
      <PaperPortfolio portfolio={portfolio} rows={rows} signals={signalRows} reload={() => setReloadId((number) => number + 1)} />
    </div>
  );
}
