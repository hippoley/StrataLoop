// Independent reference implementation for parsed, restricted integer JSON.
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import assert from 'node:assert/strict';

const canonical = v => Array.isArray(v) ? '[' + v.map(canonical).join(',') + ']' :
  v !== null && typeof v === 'object' ? '{' + Object.keys(v).sort().map(k => JSON.stringify(k)+':'+canonical(v[k])).join(',')+'}' : JSON.stringify(v);
const digest = v => createHash('sha256').update(canonical(v), 'utf8').digest('hex');
const hex = x => typeof x === 'string' && x.length === 64 && /^[a-f0-9]{64}$/.test(x);
const keys = (o, ks) => o !== null && typeof o === 'object' && !Array.isArray(o) && Object.keys(o).sort().join(',') === ks;
const validClause = (c,n) => Array.isArray(c) && c.every(x => Number.isSafeInteger(x) && Math.abs(x)>=1 && Math.abs(x)<=n);
const sat = (clauses,a) => clauses.every(c => c.some(x => (a[Math.abs(x)-1]===1)===(x>0)));

export function verify(r, ctx) {
  const {n,base,assumptions,revoked} = ctx;
  const result = decision => ({decision});
  if (!Number.isSafeInteger(n)||n<1||n>100000||!Array.isArray(base)||!base.every(c=>validClause(c,n))||!validClause(assumptions,n)||!Array.isArray(revoked)||!revoked.every(hex)) return result('invalid');
  if (!keys(r,'assignment,base_sha256,schema')||r.schema!=='strataloop.scoped-sat.v0.1'||!hex(r.base_sha256)||!Array.isArray(r.assignment)||r.assignment.length!==n||!r.assignment.every(v=>v===0||v===1)) return result('invalid');
  const id=digest(r);
  if(revoked.includes(id)) return {decision:'revoked',receipt_sha256:id};
  if(r.base_sha256!==digest({n,base})) return result('scope_mismatch');
  if(!sat(assumptions.map(x=>[x]),r.assignment)) return result('incompatible');
  if(!sat(base,r.assignment)) return result('invalid_witness');
  return {decision:'valid_witness',receipt_sha256:id};
}
const vectors=JSON.parse(readFileSync(new URL('./vectors.json',import.meta.url),'utf8'));
for(const v of vectors) assert.deepEqual(verify(v.receipt,v.context),v.expected,v.name);
console.log('Node conformance:',vectors.length,'vectors passed');

export function verifyWire(raw) {
  try {
    if (!Buffer.isBuffer(raw) || raw.length > 1000000 || raw.some(b=>b>127)) throw Error('wire');
    const input=raw.toString('ascii');
    const value=JSON.parse(input);
    if (canonical(value)!==input || !keys(value,'context,receipt') || !keys(value.context,'assumptions,base,n,revoked')) throw Error('wire');
    return verify(value.receipt,value.context);
  } catch { return {decision:'invalid'}; }
}
const wireVectors=JSON.parse(readFileSync(new URL('./wire-vectors.json',import.meta.url),'utf8'));
for(const v of wireVectors) assert.deepEqual(verifyWire(Buffer.from(v.raw_hex,'hex')),v.expected,v.name);
console.log('Node wire conformance:',wireVectors.length,'vectors passed');
