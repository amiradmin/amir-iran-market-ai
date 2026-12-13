import React from 'react';
import { PersistentDetails } from './preferences';
import { formatPersianDate, formatPersianUtcTimestamp } from './dates';

const ratioFormat = new Intl.NumberFormat('fa-IR', { maximumFractionDigits: 2 });
const percentFormat = new Intl.NumberFormat('fa-IR', {
  style: 'percent', signDisplay: 'exceptZero', maximumFractionDigits: 2,
});

function Status({ code }) {
  return (
    <span className="readiness-code">
      <bdi dir="ltr">{code}</bdi>
      {code === 'NOT_READY' ? 'آماده نیست' : 'دادهٔ ناکافی'}
    </span>
  );
}

function EvidenceCard({ finding }) {
  const close = finding.close_change;
  const volume = finding.relative_volume;
  return (
    <PersistentDetails className="evidence-card" preference={`evidence:${finding.symbol}`}>
      <summary>
        <strong>{finding.symbol}</strong>
        <span>{finding.investigate_activity ? 'حجم بالاتر از میانگین' : 'مشاهدهٔ جلسه'}</span>
        {finding.observation_status === 'INSUFFICIENT_DATA' && <Status code="INSUFFICIENT_DATA" />}
        {finding.session_date && <time className="evidence-date" dateTime={finding.session_date} dir="ltr">{formatPersianDate(finding.session_date)}</time>}
      </summary>
      <div className="evidence-body">
        <h3>مشاهده</h3>
        <dl className="source-list">
          <div><dt>تغییر قیمت پایانی</dt><dd>{close == null ? 'نامشخص' : <bdi>{percentFormat.format(close)}</bdi>}</dd></div>
          <div><dt>حجم نسبت به میانگین ۵ جلسهٔ قبلی</dt><dd>{volume == null ? 'نامشخص' : `${ratioFormat.format(volume)} برابر`}</dd></div>
        </dl>
        <h3>شواهد موافق بررسی</h3>
        <p>{finding.investigate_activity
          ? 'حجم بالاتر از میانگینِ پنج جلسهٔ قبلی است. افزایش حجم دلیل بررسی بیشتر است و جهت حرکت بعدی را مشخص نمی‌کند.'
          : 'از مقایسهٔ حجم با جلسات قبلی، شاهد کافی برای افزایش فعالیت به دست نیامد.'}</p>
        <h3>شواهد مخالف و محدودیت‌ها</h3>
        <p>{close == null
          ? 'قیمت مرجع منبع با قیمت پایانی جلسهٔ قبلی قابل تطبیق نبود یا دادهٔ کافی وجود نداشت. جهت تغییر قیمت گزارش نمی‌شود.'
          : close <= 0
            ? 'قیمت پایانی افزایش نیافته است. این مشاهده از تفسیر صعودیِ فعالیت معاملات حمایت نمی‌کند.'
            : 'قیمت پایانی افزایش یافته است. برای سنجش پایداری حرکت، دادهٔ کافی دربارهٔ نقدشوندگی، وضعیت بازار و رویدادهای شرکتی نداریم.'}</p>
        <p>علت حرکت از این داده‌ها قابل تشخیص نیست. حجم و قیمت پایانی ممکن است تحت تأثیر توقف نماد، بازگشایی یا تعدیل باشند.</p>
        {finding.source && <a className="evidence-link" href={finding.source.url}>مشاهدهٔ تاریخچه در <bdi dir="ltr">TSETMC ↗</bdi></a>}
      </div>
    </PersistentDetails>
  );
}

export function Intelligence({ report }) {
  return (
    <div className="intelligence-grid" id="intelligence">
      <section className="panel" aria-labelledby="investigation-title">
        <div className="panel-heading"><h2 id="investigation-title">نمادهای قابل بررسی</h2></div>
        {report === undefined && <p className="empty-state" role="status">در حال دریافت مشاهدات…</p>}
        {report === null && <p className="empty-state" role="status">بخش تحلیل در دسترس نیست. <Status code="INSUFFICIENT_DATA" /></p>}
        {report && (
          <div className="evidence-list">
            <p className="analysis-note">حجم نسبی نشان می‌دهد حجم جلسه چند برابر میانگین پنج جلسهٔ معاملاتی قبلی بوده است. تغییر قیمت پایانی فقط در صورت تطبیق قیمت مرجع محاسبه می‌شود.</p>
            {[...report.symbols].sort((a, b) => Number(Boolean(b.investigate_activity)) - Number(Boolean(a.investigate_activity)))
              .map((finding) => <EvidenceCard key={finding.symbol} finding={finding} />)}
            {report.symbols.length === 0 && <p className="empty-state">نمادی برای بررسی تنظیم نشده است.</p>}
          </div>
        )}
      </section>
      <section className="panel readiness-panel" aria-labelledby="readiness-title">
        <div className="panel-heading"><h2 id="readiness-title">آمادگی تصمیم</h2></div>
        <dl className="readiness-list">
          <div>
            <dt>شرایط بازار <Status code={report?.market_regime ?? 'INSUFFICIENT_DATA'} /></dt>
            <dd>برای تشخیص وضعیت کلی بازار به دادهٔ شاخص‌ها، گسترهٔ بازار و نقدشوندگی نیاز است.</dd>
          </div>
          <div>
            <dt>سناریوی آینده <Status code={report?.forecast ?? 'NOT_READY'} /></dt>
            <dd>برای پیش‌بینی به مدل ارزیابی‌شده و آزمون زمانی خارج از نمونه نیاز است.</dd>
          </div>
          <div>
            <dt>شرایط ورود و خروج <Status code={report?.decision ?? 'NOT_READY'} /></dt>
            <dd>پیش از تصمیم دستی، نقدشوندگی، هزینهٔ معامله، حد ریسک و شرط ابطال سناریو باید مشخص شوند.</dd>
          </div>
          <div>
            <dt>قابلیت اتکای تاریخی <Status code={report?.historical_evaluation ?? 'INSUFFICIENT_DATA'} /></dt>
            <dd>هنوز پیش‌بینی ثبت‌شده و نتیجهٔ تحقق‌یافته برای ارزیابی وجود ندارد.</dd>
          </div>
        </dl>
      </section>
    </div>
  );
}

export function PriceHistory({ finding }) {
  if (!finding?.history.length) return <p className="empty-detail">تاریخچهٔ قیمت ذخیره نشده است. <Status code="INSUFFICIENT_DATA" /></p>;
  return (
    <PersistentDetails className="price-history" preference={`price-history:${finding.symbol}`}>
      <summary>تاریخچهٔ قیمت و حجم</summary>
      <p>قیمت‌ها با مقیاس خام منبع نمایش داده می‌شوند. واحد پولی تأیید نشده است.</p>
      <p>زمان دریافت (<bdi dir="ltr">UTC</bdi>) <time dateTime={finding.source.retrieved_at_utc} dir="ltr">{formatPersianUtcTimestamp(finding.source.retrieved_at_utc)}</time> · <a href={finding.source.url}>منبع <bdi dir="ltr">TSETMC</bdi></a></p>
      <div className="history-scroll" tabIndex={0} role="region" aria-label="جدول تاریخچهٔ قیمت و حجم">
        <table className="history-table">
          <thead><tr>{['تاریخ شمسی', 'اولین', 'بیشترین', 'کمترین', 'پایانی', 'حجم'].map((label) => <th key={label} scope="col">{label}</th>)}</tr></thead>
          <tbody>{[...finding.history].reverse().map((row) => (
            <tr key={row.session_date}>
              <th scope="row"><time dateTime={row.session_date} dir="ltr">{formatPersianDate(row.session_date)}</time></th>
              {[row.open, row.high, row.low, row.close, row.volume].map((value, index) => <td key={index}><bdi dir="ltr">{value}</bdi></td>)}
            </tr>
          ))}</tbody>
        </table>
      </div>
      <p>واحد حجم: {finding.source.volume_unit === 'shares' ? 'سهم' : 'واحد صندوق'}</p>
    </PersistentDetails>
  );
}
