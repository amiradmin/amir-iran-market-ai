import React, {useEffect, useState} from 'react';
import './saved-results.css';

const number = n => n.toLocaleString('fa-IR');
const pct = n => n == null ? '—' : n.toLocaleString('fa-IR', {style:'percent', maximumFractionDigits:2});
const dateLabel = day => new Date(day+'T12:00:00Z').toLocaleDateString('fa-IR-u-ca-persian',
  {timeZone:'Asia/Tehran', year:'numeric', month:'long', day:'numeric'});
const models = {lightgbm:'LightGBM', xgboost:'XGBoost', ridge_classifier:'Ridge', majority:'کلاس پرتکرار', drift:'مدل پایه'};

export function Report({data}) {
  const sum = key => data.horizons.reduce((n,h)=>n+h[key],0);
  const pools = Object.entries(data.pools);
  return <>
    <div className="daily-totals">
      {Object.entries({total:'کل پیش‌بینی‌ها',evaluated:'ارزیابی‌شده',pending:'در انتظار',missing:'ناقص'}).map(([k,label])=>
        <div key={k}><small>{label}</small><strong>{number(sum(k))}</strong></div>)}
    </div>
    <p>مدل پایه · جهت تغییر بهترین قیمت تقاضا در کل بازار</p>
    <div className="daily-scroll"><table aria-label="عملکرد مدل پایه">
      <thead><tr>{['افق','درست','غلط','دقت','معاملات فرضی','میانگین بازده خالص'].map(x=><th key={x}>{x}</th>)}</tr></thead>
      <tbody>{data.horizons.map(h=><tr key={h.minutes}>
        <th>{number(h.minutes)} دقیقه</th><td>{number(h.correct)}</td><td>{number(h.evaluated-h.correct)}</td>
        <td>{pct(h.evaluated ? h.correct/h.evaluated : null)}</td><td>{number(h.trades)}</td>
        <td><bdi>{pct(h.mean_net)}</bdi></td>
      </tr>)}</tbody>
    </table></div>
    <small>دقت فقط برای نتایج کامل است. افزایش، کاهش و بدون تغییر جدا حساب می‌شوند. بازده، میانگین معاملات شبیه‌سازی‌شده با ورود و خروج معتبر پس از هزینهٔ فرضی است. موارد ناقص می‌توانند نتیجه را خوش‌بینانه کنند.</small>
    {pools.length ? <details><summary>مقایسهٔ مدل‌ها روی پیش‌بینی‌های مشترک</summary>
      {pools.map(([pool,g])=>{
        const [type,m] = pool.split('-');
        return <div key={pool}>
          <p>{type==='call'?'اختیار خرید':'اختیار فروش'} · {number(Number(m))} دقیقه · {number(g.evaluated)} ارزیابی، {number(g.pending)} در انتظار، {number(g.missing)} ناقص</p>
          {g.evaluated>0 && <div className="daily-scroll"><table>
            <thead><tr><th>مدل</th><th>درست</th><th>غلط</th><th>دقت</th></tr></thead>
            <tbody>{Object.entries(g.models).map(([name,s])=><tr key={name}>
              <th>{models[name]||name}</th><td>{number(s.correct)}</td><td>{number(s.wrong)}</td><td>{pct(s.accuracy)}</td>
            </tr>)}</tbody>
          </table></div>}
        </div>;
      })}
    </details> : <p>برای مقایسهٔ مدل‌ها در این روز پیش‌بینی مشترکی ثبت نشده است.</p>}
  </>;
}

export default function SavedResults({revision}) {
  const [day,setDay] = useState('');
  const [data,setData] = useState(null);
  const [failed,setFailed] = useState(false);
  useEffect(()=>{
    const controller = new AbortController();
    let timer;
    async function update(){
      try {
        const response = await fetch('/api/options/results'+(day?'?day='+day:''), {
          signal:AbortSignal.any([controller.signal,AbortSignal.timeout(20000)]),cache:'no-store'
        });
        if(!response.ok) throw Error();
        const result = await response.json();
        if(!controller.signal.aborted){ setData({...result,requested:day}); setFailed(false); }
      } catch {
        if(!controller.signal.aborted) setFailed(true);
      } finally {
        if(!controller.signal.aborted) timer=setTimeout(update,60000);
      }
    }
    update();
    return ()=>{controller.abort();clearTimeout(timer)};
  },[day,revision]);
  return <section className="daily-results">
    <div className="daily-title"><h2>نتایج ذخیره‌شده</h2>
      {data?.dates.length>0 && <select aria-label="روز ثبت پیش‌بینی" value={day} onChange={e=>{setDay(e.target.value);setFailed(false)}}>
        <option value="">آخرین روز · {dateLabel(data.dates[0])}</option>
        {data.dates.map(d=><option key={d} value={d}>{dateLabel(d)}</option>)}
      </select>}
    </div>
    {failed ? <p role="alert">خواندن نتایج ناموفق بود. دوباره تازه‌سازی کن.</p> :
      !data || day!==data.requested ? <p>در حال دریافت نتایج…</p> :
      !data.day ? <p>پیش‌بینی ذخیره‌شده‌ای برای نمایش وجود ندارد.</p> :
      <Report data={data}/>}
  </section>;
}
