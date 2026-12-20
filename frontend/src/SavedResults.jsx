import React, {useEffect, useState} from 'react';
import './saved-results.css';

const number = n => n.toLocaleString('fa-IR');
const pct = n => n == null ? '—' : n.toLocaleString('fa-IR', {style:'percent', maximumFractionDigits:2});
const dateLabel = day => new Date(day+'T12:00:00Z').toLocaleDateString('fa-IR-u-ca-persian',
  {timeZone:'Asia/Tehran', year:'numeric', month:'long', day:'numeric'});
const models = {ensemble:'ترکیبی',lightgbm:'LightGBM', xgboost:'XGBoost', ridge_classifier:'Ridge', majority:'کلاس پرتکرار', drift:'مدل پایه'};

function Curve({values}) {
  if (!values.length) return '—';
  const low=Math.min(...values), high=Math.max(...values);
  const y=v=>high===low?16:30-28*(v-low)/(high-low);
  return <svg width="108" height="32" viewBox="0 0 108 32" role="img" aria-label="سود و زیان تجمعی از چپ به راست">
    <path d={'M0 '+y(0)+' H108'} stroke="#668294" strokeDasharray="3 2"/>
    <polyline fill="none" strokeWidth="1.7" stroke={values.at(-1)>=0?'#80dfce':'#ffaf92'}
      points={values.map((v,i)=>[1+i*106/(values.length-1),y(v)].join(',')).join(' ')}/>
  </svg>;
}

function Paper({group}) {
  const num=v=>v==null?'—':v.toLocaleString('fa-IR',{maximumFractionDigits:4});
  const entries=Object.entries(group.models).filter(([,s])=>s.paper);
  if (!entries.length) return null;
  return <div>
    <p>مدل ترکیبی · {number(group.models.ensemble.selected)} ورود فرضی · {number(group.wait)} انتظار</p>
    <div className="daily-scroll"><table aria-label="نتایج معاملات آزمایشی">
      <thead><tr>{['مدل','ورود فرضی','تکمیل','برد','ضریب سود','میانگین بازده','سود خالص','بیشترین افت','روند سود'].map(h=><th key={h}>{h}</th>)}</tr></thead>
      <tbody>{entries.reverse().map(([name,{paper:p,selected}])=><tr key={name}>
        <th>{models[name]}</th><td>{number(selected)}</td><td>{number(p.n)}</td>
        <td>{pct(p.win)}</td><td>{num(p.factor)}</td><td><bdi>{pct(p.expected)}</bdi></td>
        <td><bdi>{num(p.pnl)}</bdi></td><td>{num(p.drawdown)}</td><td><Curve values={p.curve}/></td>
      </tr>)}</tbody>
    </table></div>
    <small>برای هر ورود یک واحد سرمایهٔ فرضی در نظر گرفته شده است. سود و افت به همین واحد و بر اساس خروج‌های تکمیل‌شده‌اند. هزینهٔ فرضی هر طرف ۰٫۱٪ است. بدون زیان، ضریب سود تعریف نمی‌شود.</small>
  </div>;
}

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
      {pools.some(([,g])=>g.models.ensemble) && <small>نسخهٔ ۲ فقط برای ارزیابی است. ورود فرضی ترکیبی به حداقل ۱۰۰ ارزیابی قبلی، ۷۰٪ وزن رأی صعودی، بازده برآوردی مثبت، عمق دوطرفه و شکاف حداکثر ۲٪ نیاز دارد. سهم رأی احتمال برد نیست. محاسبات اختیار با نرخ و سود تقسیمی صفر فرض شده‌اند.</small>}
      {pools.map(([pool,g])=>{
        const [type,m] = pool.split('-');
        return <div key={pool}>
          <p>{g.legacy ? "نسخهٔ قبلی" : "نسخهٔ ۲"} · {type==='call'?'اختیار خرید':'اختیار فروش'} · {number(Number(m))} دقیقه · {number(g.evaluated)} ارزیابی، {number(g.pending)} در انتظار، {number(g.missing)} ناقص</p>
          {g.evaluated>0 && <div className="daily-scroll"><table>
            <thead><tr><th>مدل</th><th>درست</th><th>غلط</th><th>دقت</th></tr></thead>
            <tbody>{Object.entries(g.models).map(([name,s])=><tr key={name}>
              <th>{models[name]||name}</th><td>{number(s.correct)}</td><td>{number(s.wrong)}</td><td>{pct(s.accuracy)}</td>
            </tr>)}</tbody>
          </table></div>}
          <Paper group={g}/>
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
