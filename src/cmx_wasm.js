// Runs cmx.c compiled to WebAssembly (32-bit pointers, no C library) on a job described in JSON, and prints what
// test_cmx.py compares with the native build: the model's fingerprint, every cost, the compressed bytes and a hash
// of the saved model.   node cmx_wasm.js cmx.wasm job.json
const fs = require("fs");
const crypto = require("crypto");
const [wasmPath, jobPath] = process.argv.slice(2);
const job = JSON.parse(fs.readFileSync(jobPath, "utf8"));
const inst = new WebAssembly.Instance(new WebAssembly.Module(fs.readFileSync(wasmPath)), {});
const X = inst.exports;
const mem = () => new Uint8Array(X.memory.buffer);
const alloc = (n) => { const p = X.malloc(Math.max(8, n)); if (!p) throw new Error("no memory"); return p; };

const h = X.cmx_new(job.nbits, job.hbits, job.lbits, job.limit_g, job.limit_l, job.lr);
if (!h) throw new Error("cmx_new");
const esize = X.cmx_ent_size(h);
const ents = {};
function entity(k) {
  if (!(k in ents)) { const p = alloc(esize); X.cmx_ent_new(h, p); ents[k] = p; }
  return ents[k];
}
function putSyms(syms) {
  const p = alloc(4 * syms.length);
  new Int32Array(X.memory.buffer, p, syms.length).set(syms);
  return p;
}
const costs = [];
for (const [k, syms, mode] of job.steps) {
  const e = entity(k), sp = putSyms(syms), cp = alloc(8 * syms.length);
  if (X.cmx_score(h, e, sp, 0, BigInt(syms.length), mode, cp) !== 0) throw new Error("cmx_score");
  const c = new BigInt64Array(X.memory.buffer, cp, syms.length);
  for (const v of c) costs.push(v.toString());
}
const fp = BigInt.asUintN(64, X.cmx_fingerprint(h)).toString();
const e0 = alloc(esize); X.cmx_ent_new(h, e0);
const sp = putSyms(job.compress), cap = 64 + 32 * job.compress.length, op = alloc(cap);
const n = Number(X.cmx_compress(h, e0, sp, 0, BigInt(job.compress.length), 4, op, BigInt(cap)));
if (n < 0) throw new Error("cmx_compress");
const data = Buffer.from(mem().slice(op, op + n)).toString("hex");
const msize = Number(X.cmx_model_size(h)), mp = alloc(msize);
X.cmx_save_buf(h, mp);
const model = crypto.createHash("sha256").update(mem().slice(mp, mp + msize)).digest("hex");
console.log(JSON.stringify({ fingerprint: fp, costs, data, model_sha256: model, entity_bytes: esize }));
