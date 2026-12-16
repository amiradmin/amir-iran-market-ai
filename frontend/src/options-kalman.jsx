import {formatPersianDate} from './dates';
import React,{useState,useEffect} from 'react';
const fmt=(x)=>x==null?'—':Number(x).toLocaleString('fa-IR',{maximumFractionDigits:2});
const pct=x=>x==null?'—':fmt(x*100)+'٪';
const labels={UP:'صعودی',DOWN:'نزولی',FLAT:'خنثی'};
export function OptionsKalman({symbols}) {
  const [chosen,setChosen]=useState(null);
  const selected=symbols.find(s=>s.code===chosen)??symbols[0];
  const k=selected?.kalman;
  const [shadow,setShadow]=useState(null);
  useEffect(()=>{
    const controller=new AbortController();
    setShadow(null);
    if(!selected?.code)return;
    const update=()=>fetch('/api/options/forecast-status?underlying='+encodeURIComponent(selected.code),{signal:controller.signal,cache:'no-store'}).then(r=>{if(!r.ok)throw Error();return r.json();}).then(r=>{if(!controller.signal.aborted)setShadow(r);}).catch(()=>{if(!controller.signal.aborted)setShadow(null);});
    update(); const timer=setInterval(update,60000);
    return ()=>{clearInterval(timer);controller.abort();};
  },[selected?.code]);
  const points=k?.points??[];
  const values=points.flatMap(p=>[p.close,p.filtered]);
  const min=Math.min(...values),max=Math.max(...values);
  const x=i=>36+i*640/Math.max(1,points.length-1);
  const y=v=>190-(v-min)/Math.max(max-min,1e-9)*155;
  const path=key=>points.map((p,i)=>(i?'L':'M')+x(i)+' '+y(p[key])).join(' ');
  return <section className="oi-block"><div className="oi-section-head"><div><span className="oi-eyebrow">KALMAN / D1</span><h3>تحلیل روند دارایی پایه</h3></div><span className="oi-muted">پژوهشی · بدون سیگنال</span></div>
    <div className="options-controls"><label>نماد <select value={selected?.code??''} onChange={e=>setChosen(e.target.value)}>{symbols.map(s=><option key={s.code} value={s.code}>{s.symbol}</option>)}</select></label></div>
    {!points.length?<p className="oi-empty">داده پیوسته کافی برای تحلیل روند وجود ندارد.</p>:<>
      <div className="oi-metrics">{[['روند فیلترشده',labels[k.trend]],['شیب هر مشاهده',pct(k.slope_fraction)],['جلسات پیوسته',fmt(k.continuous_sessions)],['آخرین جلسه',formatPersianDate(k.last_session)]].map(([label,value])=><div className="oi-metric" key={label}><span>{label}</span><strong>{value}</strong></div>)}</div>
      <svg viewBox="0 0 710 235" width="100%" role="img" aria-label="قیمت مشاهده شده و خط فیلتر کالمن">
        {[0,1,2,3].map(i=><g key={i}><line x1="36" x2="676" y1={35+i*155/3} y2={35+i*155/3} stroke="#30485b"/><text x="34" y={31+i*155/3} fill="#a6bacb" fontSize="10" textAnchor="start">{fmt(max-i*(max-min)/3)}</text></g>)}
        <path d={path('close')} stroke="#a6bacb" strokeWidth="1.6" fill="none"/><path d={path('filtered')} stroke="#6ad6e6" strokeWidth="2.6" fill="none"/>
        <text x="36" y="215" fill="#a6bacb" fontSize="11">{formatPersianDate(points[0].session_date)}</text><text x="676" y="215" textAnchor="end" fill="#a6bacb" fontSize="11">{formatPersianDate(points.at(-1).session_date)}</text>
      </svg>
      <div className="oi-kalman-legend" aria-label="راهنمای نمودار">
        <span><i className="oi-kalman-swatch actual" aria-hidden="true"/>قیمت پایانی</span>
        <span><i className="oi-kalman-swatch filtered" aria-hidden="true"/>فیلتر کالمن</span>
      </div>
      <p className="oi-muted">واحد خام منبع</p>
      <details className="oi-explainer"><summary>ارزیابی بازپخش تاریخی و مقایسه مبنا</summary>{k.retrospective?<><p>نمونه‌ها: {fmt(k.retrospective.samples)} | خطای نسبی کالمن: {pct(k.retrospective.mae_fraction)} | خطای مبنای آخرین قیمت: {pct(k.retrospective.baseline_mae_fraction)}</p><p>دقت جهت: {pct(k.retrospective.direction_accuracy)} | مبنای تکرار جهت قبل: {pct(k.retrospective.previous_direction_accuracy)} | نمونه‌های جهت: {fmt(k.retrospective.direction_samples)}</p></>:<p>داده ناکافی</p>}<p>بازپخش روی نسخه فعلی تاریخچه است؛ زمان انتشار اولیه و اصلاحات تاریخی تأیید نشده‌اند. این دقت پیش‌بینی زنده یا احتمال موفقیت نیست.</p></details>
    </>}
    <details className="oi-explainer"><summary>پایش پیش‌بینی کالمن · افق ۱ تا ۵ مشاهده</summary>
      <p>پیش‌بینی‌ها پیش از تاریخ هدف در پایگاه داده ثبت می‌شوند. تا تأیید تقویم و ارزیابی کافی، قیمت‌های آینده نمایش داده نمی‌شوند.</p>
      {shadow?.horizons?<div className="options-table"><table><thead><tr>{['افق','در انتظار','ارزیابی شده','رد شده','خطای کالمن','خطای مبنا','دقت جهت'].map(s=><th key={s}>{s}</th>)}</tr></thead><tbody>{shadow.horizons.map(h=><tr key={h.horizon}><td>{fmt(h.horizon)}</td><td>{fmt(h.pending)}</td><td>{fmt(h.evaluated)}</td><td>{fmt(h.rejected)}</td><td>{pct(h.mae_fraction)}</td><td>{pct(h.baseline_mae_fraction)}</td><td>{pct(h.direction_accuracy)}</td></tr>)}</tbody></table></div>:<p>داده پایش در دسترس نیست.</p>}
      <p className="oi-muted">افق‌ها تعداد مشاهدات معاملاتی ثبت‌شده هستند، نه جلسات تقویمی تأییدشده. دقت جهت احتمال موفقیت نیست.</p>
    </details>
    <details className="oi-explainer"><summary>پایش مدل Kronos Mini</summary><p>آزمایشی؛ تاریخ‌های هدف فرضی و تقویم تأیید نشده است.</p>
    {shadow?.kronos?.horizons?<div className="options-table"><table><thead><tr>{['افق','در انتظار','ارزیابی شده','رد شده','خطای مدل','خطای مبنا','دقت جهت'].map(s=><th key={s}>{s}</th>)}</tr></thead><tbody>{shadow.kronos.horizons.map(h=><tr key={h.horizon}><td>{fmt(h.horizon)}</td><td>{fmt(h.pending)}</td><td>{fmt(h.evaluated)}</td><td>{fmt(h.rejected)}</td><td>{pct(h.mae_fraction)}</td><td>{pct(h.baseline_mae_fraction)}</td><td>{pct(h.direction_accuracy)}</td></tr>)}</tbody></table></div>:<p>داده کافی نیست.</p>}</details>
    <p className="oi-muted">تقویم بازار و تازگی تاریخچه تأیید نشده‌اند. روند براساس شیب فیلتر با آستانه پژوهشی ۰٫۱٪ است. پیش‌بینی و تصمیم معاملاتی NOT_READY.</p>
  </section>;
}
