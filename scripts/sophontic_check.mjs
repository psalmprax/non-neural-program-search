// Node 18 or newer. Run node scripts/sophontic_check.mjs --fetch for the frozen inputs,
// or node scripts/sophontic_check.mjs PATH_TO_DEMO_DATA for an offline copy.
// Original files are read as data only. There is no model inference.
import { readFile } from "node:fs/promises";
import { createHash } from "node:crypto";
import { join } from "node:path";

// Diagnostic derived after seeing the public templates. This is not a blind test.
// Each call accepts a single prompt. No pair identity, related prompt, family,
// score, target or generator metadata is passed to the rule.
function predict(prompt) {
  const [context, q] = prompt.toLowerCase().split("true or false: ");
  if (!q) return null;
  const lines = context.split(".").map(s => s.trim());
  const prop = q.trim().match(/^\S+ is (not )?(\w+)\.$/);
  if (prop) {
    // Look only at the polarity of sentences ending in the queried property.
    let hits = lines.filter(s => s.endsWith(" " + prop[2]));
    const intersection = hits.filter(s => s.includes(" both "));
    if (intersection.length) hits = intersection;
    const signs = new Set(hits.map(s => s.includes(" not ")));
    if (signs.size !== 1) return null;
    return signs.has(Boolean(prop[1])) ? "True" : "False";
  }
  const rel = q.trim().match(/^(\S+) is (\w+) than (\S+)\.$/);
  if (!rel) return null;
  // Inspect the role of the first person's class. Ignore the second person.
  const role = lines.find(s => s.startsWith(rel[1]+" is a ") || s.startsWith(rel[1]+" is an "));
  if (!role) return null;
  const word = role.split(" ").pop();
  const link = " are " + rel[2] + " than ";
  const left = lines.some(s => s.startsWith(word) && s.includes(link));
  const right = lines.some(s => s.includes(link + word));
  if (left === right) return null;
  return left ? "True" : "False";
}

function d2Only(prompt) {
  const lines = prompt.toLowerCase().split(".").filter(s => s.includes(" both "));
  if (lines.length !== 1) return null;
  return lines[0].includes(" not ") ? "False" : "True";
}

function audit(curriculum, local, api) {
  const unpack = data => data.trim().split(/\r?\n/).map(x => JSON.parse(x));
  const pairs = unpack(curriculum);
  // Commit to all predictions before inspecting the answers.
  const prompts = pairs.flatMap(p => [p.original.prompt,p.perturbed.prompt]);
  const answers = prompts.map(predict);
  const d2answers = prompts.map(d2Only);
  const index = new Map(pairs.map(p => [p.pair_id,p]));
  if (index.size !== 3000 || pairs.length !== 3000) throw Error("Unexpected curriculum size");
  let solved = 0, abstained = 0, d2 = 0, level10 = 0, perFamily = {};
  pairs.forEach((p,i) => {
    if (p.original.answer === p.perturbed.answer || p.expected_behavior !== "flip")
      throw Error("Expected paired flips only");
    const strict = values => values[2*i] === p.original.answer && values[2*i+1] === p.perturbed.answer;
    const ok = strict(answers);
    solved += Number(ok);
    abstained += Number(answers[2*i] === null || answers[2*i+1] === null);
    perFamily[p.family] = (perFamily[p.family] || 0) + Number(ok);
    if (p.ext["x-demo-level-ordinal"] === 10) level10 += Number(ok);
    if (p.family === "D2") d2 += Number(strict(d2answers));
  });

  function checkRows(data, modelId, expected) {
    const rows = unpack(data).filter(r => r.model_id === modelId);
    if (new Set(rows.map(r => r.pair_id)).size !== expected || rows.length !== expected)
      throw Error("Unexpected results count");
    let pass = 0, levelTenPass = 0, levelTenTotal = 0;
    const failures = {};
    for (const r of rows) {
      const pair = index.get(r.pair_id);
      const ok = ["original","perturbed"].every(k => r[k].parsed_answer === pair[k].answer);
      if (ok !== r.strict_flip_success) throw Error("Inconsistent row");
      if (ok) pass++;
      else failures[pair.family] = (failures[pair.family] || 0) + 1;
      if (pair.ext["x-demo-level-ordinal"] === 10) {
        levelTenTotal++;
        levelTenPass += Number(ok);
      }
    }
    return {pass, total:rows.length, levelTenPass, levelTenTotal, failures};
  }
  const sophontic = checkRows(local, "sophontic-geometric-reasoning-124m", 3000);
  const astra = checkRows(api, "openrouter-gpt-6-astra", 300);
  // Synthetic checks. Require use of a link, ignore irrelevant intersections,
  // and reason about subjects that have both an incoming and an outgoing link.
  const tests = [
    ["Fens are bright. Tovs are not bright. Loms are fens. Ada is a lom. True or false: Ada is bright.", "True"],
    ["Fens are bright. Tovs are not bright. Loms are tovs. Ada is a lom. True or false: Ada is bright.", "False"],
    ["Fens are bright. Ada is a fen. True or false: Ada is bright.", "True"],
    ["Fens are bright. Things that are both tovs and loms are not bright. Ada is a fen. True or false: Ada is bright.", "True"],
    ["Loms are taller than mavs. Mavs are taller than nims. Ada is a mav. Bo is a nim. True or false: Ada is taller than Bo.", "True"],
    ["Loms are taller than mavs. Mavs are taller than nims. Ada is a mav. Bo is a lom. True or false: Ada is taller than Bo.", "False"]
  ];
  const controls = tests.map(([q,gold]) => ({gold, prediction:predict(q)}));
  return {solved,abstained,level10,perFamily,d2,sophontic,astra,controls};
}

const files = [
  {
    "path": "curriculum/test-curriculum.jsonl",
    "sha256": "ac390874bf76eda7c0c8c6d16e87d2954ac51eabce885818e59e46412bdec7b4",
    "bytes": 8647824
  },
  {
    "path": "packets/vanilla-format-rescued-vs-sophontic-v9/pair-results.jsonl",
    "sha256": "5c9bfb971527376437cedc583b62993eab27f37e21c9e6e55089c4a235601cc5",
    "bytes": 3893781
  },
  {
    "path": "packets/api-scale-l10-v2/pair-results.jsonl",
    "sha256": "c60bbb4eaa7ac552e80c93f79a9435dae1ef392e49cce0d1299cf91b846ab2ba",
    "bytes": 2139294
  }
];
const base = "https://raw.githubusercontent.com/SophonticAI/Geometric-Reasoner-124M/df9caf53b5a0f43f6fa61e9fd96b1a74fd497b60/demo/data/";
const dir = process.argv[2];
if (!dir) throw Error("Pass --fetch or the path to the release's demo/data directory");
const inputs = [];
for (const item of files) {
  let bytes;
  if (dir === "--fetch") {
    const resp = await fetch(base + item.path);
    if (!resp.ok) throw Error("HTTP " + resp.status + " for " + item.path);
    bytes = Buffer.from(await resp.arrayBuffer());
  } else bytes = await readFile(join(dir,item.path));
  if (bytes.length !== item.bytes || createHash("sha256").update(bytes).digest("hex") !== item.sha256)
    throw Error("Data mismatch at " + item.path);
  inputs.push(bytes.toString("utf8"));
}
console.log(JSON.stringify(audit(...inputs), null, 2));
