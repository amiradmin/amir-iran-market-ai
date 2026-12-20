import SavedResults from "./SavedResults";
import {formatPersianTehranTimestamp,formatReportedExpiry} from './dates';
import React, { useEffect, useState, useRef } from 'react';
import { usePreference } from './preferences';
import './options-intelligence.css';
import './compact-market.css';
import { alerts, keyFor, usable } from './timing.mjs';

const blockers = {
  QUOTE: 'مظنه دوطرفه نامعتبر یا ناقص',
  SIZE: 'حجم خرید یا فروش نامعتبر',
  BASE: 'قیمت پایه موجود نیست یا زمان دریافت آن فاصله دارد',
  EXPIRY: 'سررسید گذشته یا نامشخص',
};

const fmt = v => v == null ? '—' : Number(v).toLocaleString('fa-IR',{maximumFractionDigits:2});
const percent = v => v == null ? '—' : fmt(v*100)+'٪';
const reasons = {
  NO_SNAPSHOTS:'جمع‌آورنده هنوز داده‌ای ذخیره نکرده است.',
  DATABASE_ERROR:'خواندن داده‌های ذخیره‌شده ممکن نیست.',
};

const normalizeSymbol = s => s.replace(/ي/g,'ی').replace(/ك/g,'ک').replace(/[\s\u200c]/g,'');

function ScanPicker({universe,scope,apply}) {
  const [draft,setDraft] = useState(null);
  const [search,setSearch] = useState('');
  const labels = new Map(universe.map(s=>[s.code,s.symbol]));
  const name = id => labels.get(id) || id;
  const close = () => {setDraft(null);setSearch('')};
  const save = list => {apply(list);close()};
  const toggle = id => setDraft(prev=>prev.includes(id)?prev.filter(x=>x!==id):[...prev,id]);
  const options = [...new Set([...(draft||[]).filter(id=>!labels.has(id)),...labels.keys()])];
  const visible = options.filter(id=>normalizeSymbol(name(id)).includes(normalizeSymbol(search)));
  const tooMany = draft && (draft.length>500 || encodeURIComponent(draft.join(',')).length>3500);
  return <section className="scan-picker">
    <div className="chain-bar">
      <span>{scope.length ? scope.slice(0,4).map(name).join('، ')+(scope.length>4?' و '+fmt(scope.length-4)+' نماد دیگر':'') : 'کل بازار'}</span>
      <button type="button" aria-expanded={draft!==null} onClick={()=>draft?close():setDraft(scope)}>انتخاب نمادهای پایش</button>
    </div>
    {draft && <div className="scan-edit">
      <input type="search" aria-label="جستجوی نماد پایه" placeholder="جستجوی نماد پایه" value={search} onChange={e=>setSearch(e.target.value)}/>
      <div className="scan-options">
        {visible.map(id=><label key={id}><input type="checkbox" checked={draft.includes(id)} onChange={()=>toggle(id)}/>
          {name(id)}{!labels.has(id)&&' · ناموجود'}</label>)}
        {!visible.length && <small>نمادی پیدا نشد.</small>}
      </div>
      {tooMany && <small role="alert">تعداد انتخاب‌ها را کاهش بده یا کل بازار را انتخاب کن.</small>}
      <div className="scan-actions">
        <button disabled={!draft.length||tooMany} onClick={()=>save(draft)}>اعمال ({fmt(draft.length)})</button>
        <button onClick={()=>save([])}>پایش کل بازار</button>
        <button onClick={()=>setDraft([])}>پاک کردن</button>
        <button onClick={close}>انصراف</button>
      </div>
      <small>انتخاب در همین مرورگر ذخیره می‌شود. جمع‌آوری داده برای کل بازار ادامه دارد.</small>
    </div>}
  </section>;
}

function AgentCycle({data,now}) {
  if (!data) return null;
  const cycle=data.processing || data.collector?.processing;
  const age=now-Date.parse(cycle?.retrieved);
  const recent=data.status==='OBSERVED' && age>=0 && age<=120000;
  const phases={
    WARMUP:'در انتظار سابقه پنج دقیقه‌ای',
    NO_BASE:'قیمت دارایی پایه نرسیده',
    NO_ACTIVITY:'در انتظار مظنه معتبر و معاملات تازه',
    TRACKING:'در حال ارزیابی پیش‌بینی‌های قبلی',
    FORECAST:'پیش‌بینی آزمایشی ثبت شد'
  };
  const message=!cycle?'پردازش هنوز تأیید نشده':!recent?'پردازش به‌روز تأیید نشده':
    cycle.snapshot_id!==data.snapshot_id?'در انتظار پردازش آخرین دریافت':phases[cycle.reason];
  return <details>
    <summary>ایجنت · {message}</summary>
    {cycle && <small>آخرین نوبت کل بازار · {formatPersianTehranTimestamp(cycle.retrieved)} · {fmt(cycle.contracts)} قرارداد
      <br/>پیش‌بینی جدید {fmt(cycle.forecasts)} · برآورد بازده خالص {fmt(cycle.net_estimates)} · در انتظار نتیجه {fmt(cycle.active)} · ارزیابی تکمیل‌شده {fmt(cycle.completed)}</small>}
    <small>هر افق جداگانه شمرده می‌شود. ثبت پیش‌بینی به معنی صدور سیگنال نیست.</small>
  </details>;
}

function VenueStatus({data,now}) {
  const today=new Intl.DateTimeFormat('sv-SE',{timeZone:'Asia/Tehran'}).format(now).replaceAll('-','');
  return <div className="venues">{[['1','بورس'],['2','فرابورس']].map(([flow,label])=>{
    const v=data?.venues?.[flow];
    const age=now-Date.parse(v?.retrieved_at_utc);
    const fresh=age>=0 && age<=120000 && String(v?.source_date)===today;
    return <span key={flow}>{label} · {fresh?v.title:'نامشخص'}</span>
  })}<small>وضعیت عمومی بازار طبق منبع، مستقل از مجاز بودن قرارداد</small></div>;
}

function tone(ctx,frequency) {
  const osc=ctx.createOscillator(), gain=ctx.createGain(), start=ctx.currentTime;
  osc.frequency.value=frequency;
  gain.gain.setValueAtTime(.001,start);
  gain.gain.exponentialRampToValueAtTime(.1,start+.02);
  gain.gain.exponentialRampToValueAtTime(.001,start+.45);
  osc.connect(gain);gain.connect(ctx.destination);
  osc.start();osc.stop(start+.46);
}

function Sound({data,now,priceHit}) {
  const audio=useRef(null), previous=useRef(''), seen=useRef(new Set());
  const [enabled,setEnabled]=useState(false);
  const [personal,setPersonal]=useState(false);
  const [failed,setFailed]=useState(false);
  useEffect(()=>()=>{audio.current?.close()},[]);
  async function toggle(){
    if(enabled){setEnabled(false);return}
    try {
      const ctx=audio.current ||= new AudioContext();
      await ctx.resume();tone(ctx,520);setEnabled(true);setFailed(false);
    } catch {setFailed(true)}
  }
  useEffect(()=>{
    const age=now-Date.parse(data?.retrieved_at_utc);
    const current=data?.status==='OBSERVED' && age>=0 && age<=120000;
    const candidate=data?.screen?.opportunity;
    if(enabled && current && candidate?.confirmed===true && candidate.id &&
       ['BUY','SELL'].includes(candidate.decision) && Date.parse(candidate.expires_at)>now &&
       !seen.current.has(candidate.id)){
      tone(audio.current,880);seen.current.add(candidate.id);
    }
    if(enabled && personal && current && priceHit && priceHit!==previous.current) tone(audio.current,680);
    previous.current=priceHit;
  },[enabled,personal,data,now,priceHit]);
  return <div className="sound">
    <button aria-pressed={enabled} onClick={toggle}>{enabled?'خاموش کردن صدا':'فعال‌سازی و تست صدا'}</button>
    {enabled && <label><input type="checkbox" checked={personal} onChange={e=>setPersonal(e.target.checked)}/> هشدار سطح‌های شخصی هم پخش شود</label>}
    <small>{failed?'مرورگر اجازه پخش صدا نداد.':'صدا برای فرصت تأییدشده در برگه باز است. تأیید سیگنال هنوز فعال نیست.'}</small>
  </div>;
}

function MarketScreen({data,now,choose,contract,limited}) {
  const screen = data?.screen;
  if (!screen || data.collector) return null;
  const age = now-Date.parse(data.retrieved_at_utc);
  const recent = age>=0 && age<=120000 && data.status==='OBSERVED';
  const reasons = {NO_SYMBOLS:'برای نمادهای انتخاب‌شده قراردادی در داده‌های فعلی نیست.',NO_HISTORY:'سابقه حدود پنج دقیقه قبل موجود نیست.', REPEATED:'پاسخ منبع تکراری است.',
    DATABASE_ERROR:'تاریخچه در دسترس نیست.', STALE:'زمان داده معتبر نیست.'};
  return <section className="market-screen">
    <strong>{limited?'پایش نمادهای منتخب':'پایش کل بازار'}</strong>
    {!recent || screen.reason ? <p>{!recent?'داده به‌روز نیست.':reasons[screen.reason]}</p> :
      <><span> · {fmt(screen.liquid)} از {fmt(screen.total)} قرارداد با مظنه دوطرفه و معاملات تازه</span>
      <div className="screen-items">{screen.items.map(item=>
        <button key={item.ins_code} aria-pressed={contract===item.ins_code} onClick={()=>choose(item)}>
          <b>{item.symbol} · {item.underlying}</b>
          <small>شکاف {percent(item.spread)} · {fmt(item.trades)} معامله جدید</small>
        </button>)}</div>
      <small>{screen.liquid?'به ترتیب کمترین شکاف قیمت، فقط برای بررسی.':'در حدود پنج دقیقه گذشته قراردادی با شرایط کافی پیدا نشد.'} سیگنال تأییدشده‌ای وجود ندارد.</small></>}
    {screen.symbols?.length>0 && <details className="scan-counts" open={limited && screen.symbols.length<=5}>
      <summary>جزئیات پایش هر نماد</summary>
      <div className="count-list">
        {screen.symbols.map(s=><div key={s.code}>
          <strong>{s.symbol}</strong><span>{fmt(s.total)} قرارداد</span>
          <span>{recent && !screen.reason ? fmt(s.liquid) : '—'} دارای شرایط</span>
          <small>آخرین تغییر مشاهده‌شده {s.changed?formatPersianTehranTimestamp(s.changed):'—'}</small>
        </div>)}
      </div>
    </details>}
  </section>;
}

function BrokerCheck({value,now}) {
  const age=now-Date.parse(value?.received);
  const state=value?.status==='MATCHED' && !(age>=0 && age<=300000) ? 'EXPIRED' : value?.status;
  const labels={
    PENDING:'در انتظار دریافت از آگاه', UPSTREAM_UNAVAILABLE:'پاسخی از آگاه نرسید',
    UNVERIFIED_MATCH:'تطبیق قرارداد تأیید نشد', EXPIRED:'داده قدیمی است',
    DISABLED:'غیرفعال', OFFLINE:'سرویس مقایسه در دسترس نیست'
  };
  if(!value) return null;
  return <details className="broker-check">
    <summary>بررسی دوم · آگاه (MCP) · {state==='MATCHED' ?
      value.same_number==null?'قیمت ناقص':value.same_number?'اعداد برابرند':'اعداد متفاوت‌اند' : labels[state]||'نامشخص'}</summary>
    {state==='MATCHED' && <p>آخرین قیمت معامله در آگاه {fmt(value.agah_last)} ریال · داده اصلی {fmt(value.primary_last)} در واحد خام · دریافت پاسخ {formatPersianTehranTimestamp(value.received)}</p>}
    <small>فقط برای مقایسه قرارداد انتخابی است. داده آگاه ممکن است با تأخیر و از حافظه موقت پنج‌دقیقه‌ای باشد. زمان معامله و یکسان بودن واحدها تأیید نشده و این داده وارد مدل نمی‌شود.</small>
  </details>;
}

function Monitor({data,row,now,onHit}) {
  const id = keyFor(row);
  const [levels,setLevels] = usePreference('timing-alerts:'+id,{});
  const valid = usable(data,row,now);

  const invalid = +levels.stop>0 && +levels.target>0 && +levels.stop>=+levels.target;
  const hits = valid && !invalid ? alerts(row,levels) : [];
  const headline = hits.join(' · ');
  useEffect(()=>{onHit(headline ? id+headline : ''); return ()=>onHit('')},[id,headline,onHit]);
  useEffect(()=>{
    if (!headline) return;
    const original = document.title;
    document.title = row.symbol+' · '+headline;
    return ()=>{document.title=original};
  },[headline,row.symbol]);
  const problem = blockers[row.coverage_issue] || (row.days_remaining_raw<=0 ? 'سررسید امروز یا نامعتبر است' :
    row.quality?.spread_fraction>.05 ? 'شکاف قیمت بیش از ۵٪ است' :
    !row.quality?.last_trade_price ? 'معامله تأییدشده‌ای گزارش نشده' : 'زمان یا کیفیت داده کافی نیست');
  return <>
    <div className="timing-message" role="status">
      <strong>{!valid ? 'پایش متوقف است' : hits.length ? hits.join(' · ') : 'در انتظار شواهد بیشتر'}</strong>
      <p>{!valid ? problem : 'تازگی سفارش‌ها و امکان اجرا تأیید نشده است. سیگنال خرید یا فروش فعال نیست.'}</p>
    </div>
    <div className="timing-grid">
      <div>عرضه برای خرید<b className="oi-ask">{+row.ask>0?fmt(row.ask):'—'}</b></div>
      <div>تقاضا برای فروش<b className="oi-bid">{+row.bid>0?fmt(row.bid):'—'}</b></div>
      <div>شکاف قیمت<b>{percent(row.quality?.spread_fraction)}</b></div>
    </div>
    <small>آخرین تغییر مشاهده‌شده در قیمت معامله · {row.price_change_seen?formatPersianTehranTimestamp(row.price_change_seen):'هنوز ثبت نشده'} (زمان دریافت)</small>
    <p>اعمال {fmt(row.strike_price)} · سررسید <bdi>{formatReportedExpiry(row.expiry_raw)}</bdi> · قیمت‌ها در واحد خام منبع</p>
    {valid && <p>برای جبران فاصله خرید و فروش، تقاضا باید {percent(+row.ask/+row.bid-1)} رشد کند. کارمزد و لغزش قیمت در این عدد لحاظ نشده‌اند.</p>}
    <BrokerCheck value={row.secondary} now={now}/>
    <section className="timing-model">
      <h2>ارزیابی پیش‌بینی تقاضا</h2>
      {!row.trial ? <p>گزارش سرور در دسترس نیست.</p> : <>
        <div className="timing-grid">{row.trial.horizons.map(h=>{
          const f = h.research;
          return <div key={h.minutes}>{fmt(h.minutes)} دقیقه
            <b>{valid && f && now<Date.parse(f.due) ? <bdi>{percent(f.change)}</bdi> : fmt(h.n)+' نتیجه'}</b>
            <small>{valid && f && now<Date.parse(f.due) ? <>از {fmt(f.bid)} تا {formatPersianTehranTimestamp(f.due)}</> :
              h.pending ? 'در حال آزمون' : 'منتظر داده کافی'}</small>
            <progress aria-label={'پیشرفت ارزیابی '+h.minutes} max="30" value={Math.min(30,h.n)}/>
            <small>ارزیابی {fmt(h.n)} از حداقل ۳۰ · {fmt(h.days)} از ۵ روز</small>
            <small>آموزش اولیه ریج {fmt(Math.min(20,h.training??0))} از ۲۰ · آزمون {fmt(h.comparison?.n??0)}</small>
          </div>
        })}</div>
        <details className="net-study"><summary>آزمون فرصت‌ها پس از هزینه · مدل بازده خالص</summary>
          {row.trial.horizons.map(({net_model:m,minutes})=>m && <p key={minutes}>
            <strong>{fmt(minutes)} دقیقه</strong> · آموزش تا آخرین پیش‌بینی این قرارداد · {fmt(m.rows)} نمونه در {fmt(m.batches)} نوبت
            <br/>آزمون همین قرارداد · {fmt(m.n)} کامل و {fmt(m.missing)} ناقص
            {m.n>0 && <><br/>میانگین خطای مطلق · مدل {percent(m.mae)} · قیمت ثابت {percent(m.baseline)}
            <br/>میانگین بازده همه نمونه‌های کامل <bdi>{percent(m.all_net)}</bdi></>}
            <br/>پیش‌بینی بازده مثبت · {fmt(m.selected)} آزمون کامل، {fmt(m.wins)} سودده و {fmt(m.unpriced)} ناقص
            {m.selected>0 && <> · میانگین بازده فرضی <bdi>{percent(m.mean_net)}</bdi></>}
          </p>)}
          <small>مدل ریج برای هر نوع اختیار و بازه، از قراردادهای کل بازار با حداقل ۱۰۰ نمونه در ۲۰ نوبت آموزش می‌بیند. هر پیش‌بینی قبل از مشاهده نتیجه ذخیره می‌شود. خرید با عرضه دریافت بعد و فروش با تقاضای پایان بازه، با هزینه فرضی {percent(row.trial.cost)} در هر سمت محاسبه می‌شود. نمونه‌های ناقص در میانگین نیستند. این نتایج سیگنال معامله نیستند.</small>
        </details>
        <details><summary>خطای مدل و بازده فرضی پس از هزینه</summary>
          {row.trial.horizons.map(h=><p key={h.minutes}><strong>{fmt(h.minutes)} دقیقه</strong> · {fmt(h.n)} نتیجه در {fmt(h.days)} روز · بدون نتیجه {fmt(h.missed)}<br/>
            میانگین خطای مطلق {percent(h.error)} · فرض قیمت ثابت {percent(h.baseline)}<br/>
            میانگین بازده فرضی <bdi>{percent(h.mean_net)}</bdi> · {fmt(h.paired)} جفت قیمت کامل · {fmt(h.incomplete)} ناقص</p>)}
          <h3>مقایسه روی نمونه‌های یکسان</h3>
          {row.trial.horizons.map(({comparison:c,minutes})=>c && <p key={minutes}>
            {fmt(minutes)} دقیقه · {fmt(c.n)} آزمون پس از آموزش
            {c.n>0 && <><br/>خطای رگرسیون ریج {percent(c.ridge)} · مدل روند {percent(c.drift)} · قیمت ثابت {percent(c.flat)}
            <br/>بازده فرضی ریج <bdi>{percent(c.mean_net)}</bdi> · {fmt(c.paired)} کامل · {fmt(c.missing)} ناقص</>}
          </p>)}
          <small>برای هر افق، ریج با حداقل ۲۰ نتیجه ثبت‌شده پیش از هر پیش‌بینی آموزش می‌بیند. بازده‌ها فقط بر مبنای جفت قیمت‌های موجود در بازپخش تاریخی‌اند.</small>
          <p>مدل نصف تغییر نسبی تقاضا در حدود ۵ دقیقهٔ گذشته را برای هر افق آزمایش می‌کند. نمایش تغییر پیش‌بینی‌شده به حداقل ۳۰ نتیجه در ۵ روز، خطای کمتر از مبنا و حداکثر یک نتیجهٔ مفقود به ازای پنج نتیجهٔ کامل نیاز دارد.</p>
          <p>اگر برآورد اولیه هزینه را پوشش دهد، ورود با عرضهٔ دریافت بعد و خروج با تقاضای سررسید پیش‌بینی شبیه‌سازی می‌شود. هزینهٔ فرضی هر طرف {percent(row.trial.cost)} است. موارد ناقص در میانگین نیستند و ممکن است بازده را خوش‌بینانه کنند. اجرای واقعی و سودآوری تأیید نشده است.</p>
        </details>
      </>}
    </section>
    {valid && row.trial?.scenario && <details>
      <summary>سناریوی آزمایشی ۱۵ دقیقه‌ای</summary>
      <p>ورود فرضی {fmt(row.trial.scenario.entry)} · هدف {fmt(row.trial.scenario.target)} · حد ضرر فرضی {fmt(row.trial.scenario.stop)}</p>
      <small>ورود بر اساس عرضه فعلی است. هدف و حد ضرر از چارک‌های تغییر تقاضا در پایان {fmt(row.trial.scenario.n)} بازه به دست آمده‌اند. مسیر قیمت درون بازه و امکان اجرای این سطح‌ها بررسی نشده است.</small>
    </details>}
    <h2>هشدارهای من</h2>
    <div className="timing-grid">{[['entry','سقف خرید'],['target','هدف فروش'],['stop','حد ضرر']].map(([key,title])=>
      <label key={key}>{title}<input type="number" min="0" step="any" placeholder="اختیاری" value={levels[key]??''}
        onChange={e=>setLevels({...levels,[key]:e.target.value})}/></label>)}</div>
    <small>{invalid?'حد ضرر باید پایین‌تر از هدف باشد.': 'هشدار فقط در همین صفحه و عنوان برگه و بر اساس سطح‌های انتخابی شماست. سفارش خودکار ثبت نمی‌شود.'}</small>
  </>;
}

export function OptionsIntelligence() {
  const auto = useRef(true);
  const [priceHit,setPriceHit]=useState('');
  const [universe, setUniverse] = useState([]);
  const [selected, setSelected] = usePreference('timing-underlying', null);
  const [scope,setScope] = usePreference('scan-underlyings-v1',[]);
  const scopeKey = scope.join(',');
  const legacy = ['توان'];
  const [kind, setKind] = usePreference('timing-type', 'both');
  const interval = 30;
  const [query, setQuery] = useState('');
  const [contract,setContract] = usePreference('timing-contract','');
  const [result, setResult] = useState(null);
  const [revision, setRevision] = useState(0);
  const choose = item => {
    auto.current=false;
    setSelected([item.underlying_code]);setKind(item.option_type);
    setContract(item.ins_code);setQuery('');
  };
  const ids = Array.isArray(selected) ? selected.slice(0,1) : [];
  const key = ids.join('|');
  const applyScope = list => {
    setScope(list);
    if (list.length && !list.includes(ids[0])) {
      auto.current=true;
      setSelected([list[0]]);
      setKind('both');
      setContract('');
      setQuery('');
    }
  };
  useEffect(() => {
    const controller = new AbortController();
    let busy = false;
    async function update() {
      if (busy) return;
      busy = true;
      const params = new URLSearchParams({type: kind,view:'timing',contract});
      if (scopeKey) params.set('scan_symbols',scopeKey);
      if (key) key.split('|').forEach(id => params.append('underlying', id));
      try {
        const response = await fetch('/api/options/scan?' + params, {signal: AbortSignal.any([controller.signal, AbortSignal.timeout(25000)]), cache: 'no-store'});
        const data = await response.json();
        if (controller.signal.aborted) return;
        if (!response.ok && !data.collector) throw Error('scan');
        if (Array.isArray(data.universe) && ['OBSERVED','STALE'].includes(data.status)) {
          setUniverse(data.universe);
          if (auto.current && !contract && data.screen?.items?.length && data.status==='OBSERVED') {
            choose(data.screen.items[0]);
          } else if (selected === null && data.universe.length) setSelected(data.universe.filter(s => legacy.includes(s.symbol)).map(s => s.code).slice(0,1));
        }
        setResult({key, scopeKey, kind, contract, data});
      } catch {
        if (!controller.signal.aborted) setResult({key, scopeKey, kind, contract, data: {status:'UNAVAILABLE', rows:[]}});
      } finally { busy = false; }
    }
    update();
    const timer = setInterval(update, ([30,60,300].includes(interval) ? interval : 60) * 1000);
    return () => { clearInterval(timer); controller.abort(); };
  }, [key, scopeKey, kind, contract, interval, revision, selected === null]);
  const data = result?.key === key && result.scopeKey===scopeKey && result?.kind === kind && result.contract === contract ? result.data : null;
  const rows = data?.rows ?? [];
  const [now,setNow] = useState(Date.now);
  useEffect(()=>{const timer=setInterval(()=>setNow(Date.now()),1000);return ()=>clearInterval(timer)},[]);
  const row = rows.find(r=>r.ins_code===contract && r.underlying_code===ids[0]);
  const stamp = data?.retrieved_at_utc || data?.collector?.retrieved_at_utc;
  const message = !data ? 'در حال دریافت داده‌ها…' :
    data.collector ? reasons[data.collector.reason] || 'آخرین داده بیش از ۱۵ دقیقه قدمت دارد.' :
    !['OBSERVED','STALE'].includes(data.status) ? 'درخواست زنجیره اختیار ناموفق بود. اتصال به سرویس را بررسی کن.' :
    !ids.length ? 'دارایی پایه را انتخاب کن.' :
    !rows.length ? 'قراردادی پیدا نشد. دارایی یا نوع قرارداد را تغییر بده.' :
    !row ? 'برای دیدن ارزیابی، یک قرارداد انتخاب کن. جمع‌آورنده همه قراردادهای واجد شرایط را در پس‌زمینه بررسی می‌کند.' : '';
  const normalize = s => s.replace(/ي/g,'ی').replace(/ك/g,'ک').replace(/[\s\u200c]/g,'');
  const choices = rows.filter(r=>normalize(r.symbol).includes(normalize(query)));
  return <section className="options-panel compact-chain timing" dir="rtl">
    <header className="chain-bar"><h1>زمان خرید و فروش اختیار</h1>
      <button onClick={()=>{setResult(null);setRevision(v=>v+1)}}>تازه‌سازی</button></header>
    <VenueStatus data={data} now={now}/>
    <AgentCycle data={data} now={now}/>
    <ScanPicker universe={universe} scope={scope} apply={applyScope}/>
    <MarketScreen limited={!!scope.length} data={data} now={now} contract={contract} choose={choose}/>
    <div className="timing-grid" onChangeCapture={()=>{auto.current=false}}>
      <label>دارایی پایه<select value={ids[0]||''} onChange={e=>{setSelected(e.target.value?[e.target.value]:[]);setContract('');setQuery('')}}>
        <option value="">انتخاب دارایی</option>{universe.filter(s=>!scope.length||scope.includes(s.code)).map(s=><option value={s.code} key={s.code}>{s.symbol}</option>)}</select></label>
      <label>نوع اختیار<select value={kind} onChange={e=>{setKind(e.target.value);setContract('');setQuery('')}}>
        <option value="both">همه</option><option value="call">خرید</option><option value="put">فروش</option></select></label>
      <label>قرارداد<select value={row?.ins_code||''} onChange={e=>setContract(e.target.value)}>
        <option value="">انتخاب قرارداد</option>{choices.map(r=><option key={r.ins_code} value={r.ins_code}>{r.symbol} · {formatReportedExpiry(r.expiry_raw)}</option>)}</select></label>
    </div>
    {rows.length>25 && <input type="search" aria-label="فیلتر قرارداد" placeholder="فیلتر فهرست قراردادها" value={query} onChange={e=>{auto.current=false;setQuery(e.target.value);setContract('')}}/>}
    <small>{stamp && <>آخرین دریافت <bdi>{formatPersianTehranTimestamp(stamp)}</bdi> · </>}بررسی هر ۳۰ ثانیه</small>
    {message ? <div className="timing-message" role="status"><strong>تصمیم در دسترس نیست</strong><p>{message}</p></div> :
      <Monitor key={keyFor(row)} data={data} row={row} now={now} onHit={setPriceHit}/>}
    <Sound data={data} now={now} priceHit={priceHit}/>
    <SavedResults revision={revision}/>
  </section>;
}
