// Runs sx.c compiled to WebAssembly (32-bit pointers, no C library) on tasks described in JSON, for
// test_strings.py to compare with the native build: every result slot of sx_search and the program found.
//   node sx_wasm.js sx.wasm job.json
// job: {case: [file of 3 x 65536 uint16 + 65536 bytes], tasks: [{nex, vals (hex), vlen, tgt (hex), max_exec, maxb,
//       op_weights (22 or null), leaf_weights (or null), max_len, unify}]}
const fs = require("fs");
const [wasmPath, jobPath] = process.argv.slice(2);
const job = JSON.parse(fs.readFileSync(jobPath, "utf8"));
const t0 = process.cpuUsage();
const env = { cpu_seconds: () => { const u = process.cpuUsage(t0); return (u.user + u.system) / 1e6; } };
const X = new WebAssembly.Instance(new WebAssembly.Module(fs.readFileSync(wasmPath)), { env }).exports;
const alloc = (n) => { const p = X.malloc(Math.max(16, n)); if (!p) throw new Error("no memory"); return p; };
const bytes = (u8) => { const p = alloc(u8.length); new Uint8Array(X.memory.buffer, p, u8.length).set(u8); return p; };
const ints = (a) => { const p = alloc(4 * a.length); new Int32Array(X.memory.buffer, p, a.length).set(a); return p; };

const caseBuf = fs.readFileSync(job.case);
const T = 65536 * 2;
X.sx_set_case(bytes(caseBuf.subarray(0, T)), bytes(caseBuf.subarray(T, 2 * T)), bytes(caseBuf.subarray(2 * T, 3 * T)), bytes(caseBuf.subarray(3 * T)));

function program(id, depth) {
  const op = alloc(4), args = alloc(16), w = alloc(4), rec = alloc(65536);
  const n = X.sx_value(id, op, args, w, rec, 65536);
  if (n < 0) throw new Error("sx_value");
  const o = new Int32Array(X.memory.buffer, op, 1)[0];
  const a = Array.from(new Int32Array(X.memory.buffer, args, 4));
  const weight = new Int32Array(X.memory.buffer, w, 1)[0];
  if (o < 0) return { leaf: -1 - o, weight };
  return { op: o, weight, args: a.slice(0, job.arity[o]).map((k) => program(k, depth + 1)) };
}

const results = [];
for (const t of job.tasks) {
  X.sx_set_max_len(t.max_len || 100);
  X.sx_set_op_weights(t.op_weights ? ints(t.op_weights) : 0);
  if (t.leaf_weights) X.sx_set_leaf_weights(t.leaf_weights.length, ints(t.leaf_weights)); else X.sx_set_leaf_weights(0, 0);
  const vals = bytes(Buffer.from(t.vals, "hex")), vlen = ints(t.vlen), tgtB = Buffer.from(t.tgt, "hex"), tgt = bytes(tgtB);
  const perm = ints([...Array(22).keys()]), out = alloc(16 * 8), cpu = alloc(8);
  X.sx_search(t.nex, t.vlen.length, vals, vlen, tgt, tgtB.length, perm, 0, 1.0, -3.0, 8, BigInt(t.max_exec), 0.0, t.maxb,
              0, 0, 0, 0, 0, 0, 0, 1, out, cpu);
  const o = Array.from(new BigInt64Array(X.memory.buffer, out, 16)).map(Number);
  const r = { out: o.slice(0, 11), prog: o[0] ? program(o[5], 0) : null, unify: null };
  if (t.unify && !o[0]) {
    const c = alloc(4), a = alloc(4), b = alloc(4);
    const w = X.sx_unify(c, a, b);
    if (w) r.unify = [w, ...[c, a, b].map((p) => new Int32Array(X.memory.buffer, p, 1)[0])];
  }
  results.push(r);
}
console.log(JSON.stringify(results));
