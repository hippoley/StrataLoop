// Independent parsed-JSON arithmetic reference; no Python or solver.
// This is deliberately a restricted safe-integer profile, NOT raw JSON
// conformance. Duplicate keys and numeric lexical forms need a wire parser.
import {readFileSync} from 'node:fs';
import assert from 'node:assert/strict';
const keys=(o,s)=>o!==null&&typeof o==='object'&&!Array.isArray(o)&&Object.keys(o).sort().join(' ')===s.split(' ').sort().join(' ');
const hex=x=>typeof x==='string'&&/^[a-f0-9]{64}$/.test(x);
const int=(x,a,b)=>Number.isSafeInteger(x)&&x>=a&&x<=b;
const canon=x=>Array.isArray(x)?'['+x.map(canon).join(',')+']':x!==null&&typeof x==='object'?'{'+Object.keys(x).sort().map(k=>JSON.stringify(k)+':'+canon(x[k])).join(',')+'}':JSON.stringify(x);
const require=(x)=>{if(!x)throw Error('invalid');};
export function verify(p,r){
  try{
    require(keys(p,'schema study_key horizon input_sha256 study_ns candidate_rule incumbent_rule'));
    require(keys(r,'schema study_key candidate_rule incumbent_rule horizon study_ns estimated_net_ns observations status timing_authenticated execution_authorized rsi_verified'));
    require(p.schema==='strataloop.prospective-policy.v1'&&r.schema==='strataloop.prospective-review.v1');
    require(hex(p.study_key)&&int(p.horizon,1,128)&&int(p.study_ns,1,1e15));
    const ids=p.input_sha256;
    require(Array.isArray(ids)&&ids.length===p.horizon&&ids.every(hex)&&new Set(ids).size===ids.length);
    for(const k of ['study_key','horizon','study_ns','candidate_rule','incumbent_rule'])require(canon(p[k])===canon(r[k]));
    for(const k of ['timing_authenticated','execution_authorized','rsi_verified'])require(r[k]===false);
    require(Array.isArray(r.observations)&&r.observations.length>=1&&r.observations.length<=p.horizon);
    let net=-BigInt(p.study_ns),failed=false;
    for(const [i,x] of r.observations.entries()){
      require(keys(x,'input_sha256 baseline_ns candidate_ns complete stable'));
      require(x.input_sha256===ids[i]&&int(x.baseline_ns,1,1e15)&&int(x.candidate_ns,1,1e15));
      require(typeof x.complete==='boolean'&&typeof x.stable==='boolean'&&!failed);
      failed=!(x.complete&&x.stable);
      if(!failed)net+=BigInt(x.baseline_ns)-BigInt(x.candidate_ns);
    }
    require(failed||r.observations.length===p.horizon);
    const eligible=!failed&&net>0n;
    require(Number.isSafeInteger(r.estimated_net_ns)&&BigInt(r.estimated_net_ns)===net);
    require(r.status===(eligible?'ELIGIBLE_FOR_REVIEW':'REJECTED'));
    return {decision:eligible?'review_eligible':'rejected',recomputed_net_ns:Number(net)};
  }catch{return {decision:'invalid'};}
}
const vectors=JSON.parse(readFileSync(new URL('./vectors.json',import.meta.url),'utf8'));
for(const v of vectors)assert.deepEqual(verify(v.policy,v.review),v.expected,v.name);
console.log('Prospective parsed arithmetic conformance:',vectors.length,'vectors passed');

/** Restricted canonical ASCII wire profile, not arbitrary JSON or RFC 8785.
 * Round-trip equality rejects duplicate keys, alternate number spellings,
 * whitespace and reordered fields. Bound nesting before recursive encoding.
 */
function decodeWire(raw){
  require(Buffer.isBuffer(raw)&&raw.length<=1000000&&raw.every(b=>b>=32&&b<=126));
  const s=raw.toString('ascii'),v=JSON.parse(s);
  function bounded(x,depth=0){
    require(depth<=32);
    if(typeof x==='number')require(Number.isSafeInteger(x));
    else if(typeof x==='string')require(/^[\x20-\x7e]*$/.test(x));
    else if(x!==null&&typeof x==='object'){
      for(const k of Object.keys(x)){
        require(/^[\x20-\x7e]*$/.test(k));
        bounded(x[k],depth+1);
      }
    }
  }
  bounded(v);
  require(canon(v)===s);
  return v;
}
export function verifyWire(policy,review){
  try{return verify(decodeWire(policy),decodeWire(review));}
  catch{return {decision:'invalid'};}
}
const wire=JSON.parse(readFileSync(new URL('./wire-vectors.json',import.meta.url),'utf8'));
for(const v of wire)assert.deepEqual(verifyWire(Buffer.from(v.policy,'utf8'),Buffer.from(v.review,'utf8')),v.expected,v.name);
console.log('Prospective canonical wire conformance:',wire.length,'vectors passed');
