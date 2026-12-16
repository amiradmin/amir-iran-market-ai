import {formatPersianDate} from './dates';
import React,{useEffect,useState} from 'react';
export function OptionsScenario({row,onClose}) {
  const [form,setForm]=useState({spot:'',strike:'',days:'',rate:'',volatility:'',dividend:'',premium:''});
  const [result,setResult]=useState(null);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState(false);
  const [revision,setRevision]=useState(0);
  useEffect(()=>{setResult(null);setForm({spot:'',strike:'',days:'',rate:'',volatility:'',dividend:'',premium:''});setRevision(0);setBusy(false);setError(false);},[row.ins_code]);
  useEffect(()=>{
    if(!revision)return;
    const controller=new AbortController();
    const params=new URLSearchParams({spot:form.spot,strike:form.strike,years:Number(form.days)/365,rate:Number(form.rate)/100,volatility:Number(form.volatility)/100,dividend:Number(form.dividend)/100,premium:form.premium,side:row.option_type});
    setBusy(true);setError(false);setResult(null);
    fetch('/api/options/scenario?'+params,{signal:controller.signal,cache:'no-store'}).then(r=>{if(!r.ok)throw Error();return r.json();}).then(r=>{if(!controller.signal.aborted)setResult(r);}).catch(()=>{if(!controller.signal.aborted)setError(true);}).finally(()=>{if(!controller.signal.aborted)setBusy(false);});
    return ()=>controller.abort();
  },[revision,row.ins_code]);
  const obs=row.quantitative?.underlying_observation;
  const hv=row.quantitative?.historical_volatility;
  const hv20=hv?.hv20;
  return <section className="oi-block"><div className="oi-section-head"><h3>تحلیل پژوهشی {row.symbol}</h3><button type="button" onClick={onClose}>بستن</button></div>
    <p>قیمت پایه مشاهده‌شده: {obs?.last_price??'—'} | تاریخ منبع: {formatPersianDate(obs?.source_date)} | زمان منبع: {obs?.source_time??'—'}</p>
    <p>قیمت اعمال خام: {row.strike_price??'—'} | روز باقی‌مانده گزارش‌شده: {row.days_remaining_raw??'—'}</p>
    <p className="oi-muted">مشاهدات بالا ورودی خودکار مدل نیستند. سناریوی اروپایی فرضی با واحد مشترک، نرخ و نوسان واردشده توسط کاربر؛ نه ارزش‌گذاری زنده.</p>
    <p>HV20 پژوهشی: {hv20==null?'داده ناکافی':(hv20*100).toFixed(2)+'٪'} | آخرین جلسه: {formatPersianDate(hv?.last_session)}</p>
    {hv20!=null && hv20>0 && <button type="button" onClick={()=>{setForm(f=>({...f,volatility:String(hv20*100)}));setResult(null);setRevision(0);setBusy(false);}}>استفاده از HV20 در سناریوی فرضی</button>}
    <form className="options-controls" onSubmit={e=>{e.preventDefault();setRevision(n=>n+1);}}>
      {Object.entries({spot:'قیمت پایه فرضی',strike:'قیمت اعمال فرضی',days:'روز تا سررسید',rate:'نرخ سالانه ٪',volatility:'نوسان سالانه ٪',dividend:'بازده نقدی سالانه ٪',premium:'قیمت اختیار فرضی (اختیاری)'}).map(([k,label])=><label key={k}>{label}<input type="number" step="any" required={k!=='premium'} value={form[k]} onChange={e=>{setForm(f=>({...f,[k]:e.target.value}));setResult(null);setRevision(0);setBusy(false);}}/></label>)}
      <button type="submit" className="oi-primary" disabled={busy}>محاسبه سناریو</button>
    </form>
    {error&&<p role="alert">ورودی نامعتبر یا محاسبه در دسترس نیست.</p>}
    {result&&<div className="oi-metrics">{Object.entries({...result.values,moneyness:result.moneyness,IV_percent:result.implied_volatility==null?null:result.implied_volatility*100}).map(([k,v])=><div key={k} className="oi-metric"><span>{k}</span><strong>{v==null?'—':typeof v==='number'?v.toLocaleString('fa-IR',{maximumSignificantDigits:6}):v}</strong></div>)}</div>}
    <p className="oi-muted">Theta روزانه، Vega برای یک واحد درصد نوسان. ATM در محدوده یک درصد قیمت اعمال. تصمیم: NOT_READY.</p>
  </section>;
}
