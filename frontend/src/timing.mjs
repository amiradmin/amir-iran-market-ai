// Browser-local prospective replay, isolated by contract and model version.
const minute = 60000;
const day = new Intl.DateTimeFormat('en-CA', {timeZone:'Asia/Tehran'});
export const keyFor = r => JSON.stringify(['bid-drift-v1',r.underlying_code,r.ins_code,r.expiry_raw,r.strike_price,r.option_type]);

export function usable(data, r, now) {
  const age = now - Date.parse(data?.retrieved_at_utc);
  return data?.status === 'OBSERVED' && age >= 0 && age <= 120000 &&
    data.snapshot_id != null && !!data.response_sha256 && r?.coverage_issue === null &&
    r.days_remaining_raw > 0 && r.expiry_raw && Number(r.bid)>0 && Number(r.ask)>=Number(r.bid) &&
    Number.isFinite(Number(r.ask)) && r.bid_size>0 && r.ask_size>0 &&
    r.quality?.last_trade_price != null && r.quality.spread_fraction != null &&
    r.quality.spread_fraction <= .05;
}

export function alerts(r, levels) {
  const hits = [];
  if (+levels.entry > 0 && +r.ask <= +levels.entry) hits.push('عرضه به محدوده ورود رسید');
  if (+levels.target > 0 && +r.bid >= +levels.target) hits.push('تقاضا به هدف رسید');
  if (+levels.stop > 0 && +r.bid <= +levels.stop) hits.push('تقاضا به حد هشدار ضرر رسید');
  return hits;
}

export function observe(state, data, row, now) {
  const at = Date.parse(data.retrieved_at_utc);
  if (!usable(data,row,now) || at <= (state.last?.at ?? 0)) return state;
  const point = {at, id:data.snapshot_id, hash:data.response_sha256, bid:+row.bid, ask:+row.ask, seen:now};
  const today = day.format(at);
  const history = (state.history || []).filter(p=>day.format(p.at)===today && at-p.at<=7*minute);
  const past = history.filter(p=>at-p.at>=5*minute).at(-1);
  let pending = state.pending;
  let outcomes = state.outcomes || [];
  let missed = state.missed || 0;
  if (pending && (day.format(pending.origin.at)!==today || at>pending.due+90000)) {
    missed++;
    pending = null;
  }
  if (pending && at>=pending.due) {
    if (point.hash !== pending.origin.hash) {
      const actual = point.bid/pending.origin.bid-1;
      outcomes = [...outcomes,{...pending, end:point, error:Math.abs(actual-pending.change),
        baseline:Math.abs(actual)}].slice(-150);
      pending = null;
    }
  }
  if (!pending && past && past.hash!==point.hash && point.hash!==state.last?.hash) {
    // Limit extrapolation to the observed five-minute return, shrunk by half.
    const change = .5*(point.bid/past.bid-1);
    pending = {origin:point, past, change, due:now+15*minute};
  }
  return {last:point, history:[...history,point], pending, outcomes, missed};
}

export function evaluate(state) {
  const samples = state.outcomes || [];
  const n = samples.length;
  const days = new Set(samples.map(x=>day.format(x.origin.at))).size;
  const mean = field => n ? samples.reduce((s,x)=>s+x[field],0)/n : null;
  const error = mean('error'), baseline = mean('baseline');
  const enough = n>=30 && days>=5 && (state.missed||0)<=n/5;
  return {n,days,error,baseline,enough, show:enough && error<baseline && baseline>0};
}
