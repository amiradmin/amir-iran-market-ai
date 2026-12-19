// Synthetic contract and timestamps.
import test from 'node:test';
import assert from 'node:assert/strict';
import {observe, usable, alerts, evaluate} from '../frontend/src/timing.mjs';
const start = Date.UTC(2026,0,1,7);
const row = {bid:100,ask:101,bid_size:1,ask_size:1,expiry_raw:'fixture',days_remaining_raw:3,
  coverage_issue:null,quality:{last_trade_price:100,spread_fraction:.01}};
const snapshot = t=>({status:'OBSERVED',snapshot_id:t+1,response_sha256:String(t),retrieved_at_utc:new Date(start+t*60000).toISOString()});
const step = (state,t,bid)=>observe(state,snapshot(t),{...row,bid,ask:bid+1},start+t*60000);
test('rejects stale, future, crossed, partial and expiring data',()=>{
  for(const ms of [-1,120001]) assert.ok(!usable(snapshot(0),row,start+ms));
  for(const fields of [{bid:102},{ask_size:0},{coverage_issue:'BASE'},{days_remaining_raw:0}])
    assert.ok(!usable(snapshot(0),{...row,...fields},start));
});
test('entry uses ask and exit uses bid',()=>{
  assert.equal(alerts(row,{entry:100,target:101}).length,0);
  assert.equal(alerts(row,{entry:101}).length,1);
  assert.equal(alerts(row,{stop:100}).length,1);
});
test('freeze prediction before outcome and compare with unchanged bid',()=>{
  const state=step(step({},0,100),5,110);
  assert.ok(Math.abs(state.pending.change-.05)<1e-8);
  assert.equal(step(state,19,114).outcomes.length,0);
  assert.equal(step(state,5,121),state);
  const end=step(state,20,115);
  assert.equal(end.outcomes.length,1);
  assert.ok(end.outcomes[0].error<end.outcomes[0].baseline);
  assert.equal(evaluate(end).show,false);
  assert.equal(step(state,22,115).missed,1);
});
test('only show research after multiple days and beating baseline',()=>{
  const outcomes=Array.from({length:30},(_,i)=>({origin:{at:start+i*86400000},error:.01,baseline:.02}));
  assert.equal(evaluate({outcomes}).show,true);
  assert.equal(evaluate({outcomes,missed:7}).show,false);
  assert.equal(evaluate({outcomes:outcomes.map(x=>({...x,error:.02}))}).show,false);
});
