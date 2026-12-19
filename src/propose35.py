"""Study 35: a language model writes programs, the engine checks and repairs them, on tasks people wrote (BUSTLE's 38
and SyGuS's 89 string tasks as packaged with CrossBeam, study 30's files). The registered protocol
(docs/prereg_study35.md), per task, from its training examples:

  1. Propose: up to K calls with slm_hybrid.PYTHON_PROMPT (the training examples, and up to 10 of the held-out
     inputs without their outputs, as study 34's draft did); the first at temperature 0, the rest at 0.4. A reply's
     reasoning (<think>...</think>) is removed, and its first ```python block that defines `transform` is the
     proposal. Proposals stop at the first that passes the check.
  2. Check: each proposal runs behind slm_hybrid's filter and restricted runner (the same limits) on the training
     inputs and on the held-out inputs. It passes when it reproduces every training output and gives a value on every
     held-out input. Its held-out outputs are kept even when it does not pass: the model-alone arm needs them.
  3. Engine alone: study 30's plain search (nnps.strings.synthesize_strings with unify off and no unlabeled rows) for
     ENGINE_SECONDS CPU seconds. A program it finds passes the same check.
  4. Repair, only when no proposal passes: the same search with the string and small integer constants of every
     proposal's code (llm_repair34.code_constants) beside BUSTLE's own; skipped when they add none.

Arms, scored on the held-out examples (right: every held-out output equal):
  L1  the first proposal, whether or not it passes
  LC  the first proposal that passes; if none passes, the first proposal
  H   as LC, but when no proposal passes, the repair search's program if it passes, else the engine alone's if it
      passes, else the first proposal
  E   the engine alone (no program that passes: no answer)

Model-written code runs only with allow_model_code=True (slm_hybrid.eval_python_restricted says what stands between
that code and the machine; the registered run does it in a throwaway CI runner). The API key is read from the
environment for its own host only (slm_hybrid._env_key_for), redirects are refused, and no record holds the key.
"""
import ast
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import llm_repair34  # noqa: E402
import slm_hybrid  # noqa: E402

K = 5
ENGINE_SECONDS = 30.0
MAX_TOKENS = 8192
TEMPERATURES = (0.0, 0.4)
CODE_SECONDS = 3.0
MODEL = "nvidia/nemotron-3-ultra-550b-a55b"
NVIDIA_BASE = "https://integrate.api.nvidia.com/v1"
# Cheapest hosted price for Nemotron 3 Ultra 550B, read 19 December 2026 (getdeploying.com), as in study 34.
PRICE_IN, PRICE_OUT = 0.50e-6, 2.20e-6
# A guard, not a target: the whole run stops calling the model past this many tokens (at most $15.40 even if every
# token were priced as output). The registered run's worst case, 127 tasks x 5 calls x (prompt + 8,192), is below it.
BUDGET_TOKENS = 7_000_000


# ------------------------------------------------------------------------------------------------ the model's API
class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """A redirect is an error: the key goes to the registered host and nowhere else."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class ChatAPI:
    """One model behind an OpenAI-compatible chat endpoint. Each call returns a record of its reply text, finish
    reason, tokens (prompt, completion, total), seconds and error (an HTTP status or an exception's type name); calls
    that the server refuses for load (429, 5xx) or that fail in transit are tried again, up to `attempts` times."""

    def __init__(self, model=MODEL, base_url=NVIDIA_BASE, timeout=300, attempts=6, pause=1.6, sleep=time.sleep,
                 opener=None):
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.url = self.base_url + "/chat/completions"
        self.timeout, self.attempts, self.pause, self.sleep = timeout, attempts, pause, sleep
        self.opener = opener or urllib.request.build_opener(_NoRedirect)

    def call(self, prompt, max_tokens, temperature):
        rec = {"text": "", "finish": None, "ptok": 0, "ctok": 0, "ttok": 0, "sec": 0.0, "err": None, "attempts": 0}
        key = slm_hybrid._env_key_for(self.base_url)
        if not key:
            rec["err"] = "no key for this host"
            return rec
        body = json.dumps({"model": self.model, "messages": [{"role": "user", "content": prompt}],
                           "temperature": temperature, "max_tokens": max_tokens}).encode()
        t0, data = time.time(), None
        for a in range(self.attempts):
            rec["attempts"] = a + 1
            req = urllib.request.Request(self.url, data=body, headers={
                "Authorization": "Bearer " + key, "Content-Type": "application/json", "Accept": "application/json"})
            try:
                with self.opener.open(req, timeout=self.timeout) as f:
                    data = json.load(f)
                rec["err"] = None
                break
            except urllib.error.HTTPError as e:
                rec["err"] = f"HTTP {e.code}"
                retry = e.code in (429, 500, 502, 503, 504)
            except (urllib.error.URLError, TimeoutError, OSError, ValueError) as e:
                rec["err"] = type(e).__name__
                retry = True
            if not retry or a + 1 == self.attempts:
                break
            self.sleep(min(20 * 2 ** a, 300))
        rec["sec"] = round(time.time() - t0, 2)
        if isinstance(data, dict):
            usage = data.get("usage") or {}
            rec["ptok"] = int(usage.get("prompt_tokens") or 0)
            rec["ctok"] = int(usage.get("completion_tokens") or 0)
            rec["ttok"] = int(usage.get("total_tokens") or rec["ptok"] + rec["ctok"])
            try:
                ch = (data.get("choices") or [{}])[0]
                content = (ch.get("message") or {}).get("content") or ""
                if isinstance(content, list):
                    content = "".join(p.get("text", "") if isinstance(p, dict) else str(p) for p in content)
                rec["text"], rec["finish"] = str(content), ch.get("finish_reason")
            except (AttributeError, IndexError, TypeError):
                rec["err"] = rec["err"] or "unreadable reply"
        self.sleep(self.pause)
        return rec


class Budget:
    """Tokens spent so far, against a limit; past it, no more calls."""

    def __init__(self, limit):
        self.limit, self.spent = int(limit), 0

    def exhausted(self):
        return self.spent >= self.limit

    def add(self, tokens):
        self.spent += int(tokens)


# ------------------------------------------------------------------------------------------- reading a reply
_THINK = re.compile(r"<think>.*?</think>", re.S)
_FENCE = re.compile(r"```[ \t]*(?:python|py)?[ \t]*\n?(.*?)```", re.S | re.I)


def strip_reasoning(text):
    """The reply without its reasoning: paired <think> blocks removed; text before a lone </think> (a server that
    leaves out the opening tag) dropped; text from a lone <think> on (reasoning cut off at max_tokens) dropped."""
    t = _THINK.sub("", text or "")
    if "</think>" in t:
        t = t.rsplit("</think>", 1)[1]
    if "<think>" in t:
        t = t.split("<think>", 1)[0]
    return t


def parse_code(text):
    """The proposal in a reply: its first fenced block that defines `transform`; else, if the whole reply (reasoning
    removed) is Python that defines it, that; else None."""
    t = strip_reasoning(text)
    for block in _FENCE.findall(t):
        if re.search(r"\bdef\s+transform\s*\(", block):
            return block.strip()
    s = t.strip()
    if re.search(r"\bdef\s+transform\s*\(", s):
        try:
            ast.parse(s)
            return s
        except (SyntaxError, ValueError):
            return None
    return None


def build_prompt(train_in, train_out, test_in):
    """Study 34's prompt: the training examples, and up to 10 held-out inputs without outputs."""
    return slm_hybrid.PYTHON_PROMPT.format(examples=slm_hybrid._fmt_examples(train_in, train_out),
                                           unlabeled_block=slm_hybrid._fmt_unlabeled_block(test_in, cap=10))


# ------------------------------------------------------------------------------- running a proposal (the check)
_HEAD, _sep, _ = slm_hybrid._SANDBOX_RUNNER.partition('fn = ns.get("transform")')
if not _sep:
    raise ImportError("slm_hybrid's runner changed: propose35 builds on its set-up part")
# The same set-up (copied modules, short builtins, limits of the operating system); only the end differs: every row
# is run, a row that raises gives None, and the outputs go back whether or not they fit.
_RUNNER_ALL = _HEAD + r'''fn = ns.get("transform")
if not callable(fn):
    print(json.dumps({"ok": False, "err": "no transform"}))
    sys.exit(0)
def one(row):
    try:
        return str(fn(list(row)))
    except Exception:
        return None
tr = [one(r) for r in payload["train_in"]]
te = [one(r) for r in payload["test_in"]]
print(json.dumps({"ok": True, "train": tr, "test": te}))
'''


def eval_all(code, train_in, train_out, test_in, timeout_s=CODE_SECONDS):
    """Run a proposal on the training and held-out inputs behind slm_hybrid's filter and limits. Returns refused
    (the filter's no), ran, fits (every training output reproduced), passes (fits, and a value on every held-out
    input) and test (held-out outputs, None where a row raised; None if it did not run)."""
    out = {"refused": False, "ran": False, "fits": False, "passes": False, "test": None}
    if not slm_hybrid._is_safe_python(code):
        out["refused"] = True
        return out
    payload = json.dumps({"code": code, "train_in": train_in, "train_out": train_out, "test_in": test_in,
                          "modules": slm_hybrid._SAFE_MODULES})
    cwd = tempfile.mkdtemp(prefix="nnps35_code_")
    try:
        proc = subprocess.run([sys.executable, "-I", "-S", "-c", _RUNNER_ALL], input=payload, text=True,
                              capture_output=True, timeout=timeout_s, env={}, cwd=cwd)
    except subprocess.TimeoutExpired:
        return out
    finally:
        shutil.rmtree(cwd, ignore_errors=True)
    if proc.returncode != 0 or not proc.stdout.strip():
        return out
    try:
        res = json.loads(proc.stdout.strip().splitlines()[-1])
    except json.JSONDecodeError:
        return out
    if not res.get("ok"):
        return out
    tr, te = res.get("train") or [], res.get("test") or []
    if len(tr) != len(train_out) or len(te) != len(test_in):
        return out
    fits = all(a is not None and a == b for a, b in zip(tr, train_out))
    out.update(ran=True, fits=fits, passes=fits and all(v is not None for v in te), test=te)
    return out


def is_right(test, expected):
    return test is not None and len(test) == len(expected) and all(a is not None and a == b for a, b in zip(test, expected))


# --------------------------------------------------------------------------------------------------- the engine
def engine_search(train_in, train_out, test_in, seconds, constants=None):
    """Study 30's plain search (unify off, no unlabeled rows), with optional extra constants of weight 1. Returns
    fits, passes (a value on every held-out input), the held-out outputs, the program, its weight, CPU seconds."""
    from nnps.strings import synthesize_strings
    rec = {"fits": False, "passes": False, "test": None, "text": None, "weight": None, "cpu": 0.0, "err": None}
    t0 = time.process_time()
    try:
        r = synthesize_strings(list(zip(train_in, train_out)), time_limit=seconds, unify=False,
                               constants=[(c, 1) for c in constants] if constants else None)
    except Exception as e:                 # a task the engine cannot take is recorded, not fatal to the shard
        rec["err"] = type(e).__name__
        r = None
    rec["cpu"] = round(time.process_time() - t0, 3)
    if r is not None:
        outs = []
        for row in test_in:
            try:
                v = r["run"](list(row))
            except Exception:
                v = None
            outs.append(None if v is None else str(v))
        rec.update(fits=True, passes=all(v is not None for v in outs), test=outs, text=r["text"], weight=r["weight"])
    return rec


def new_constants(codes, train_in, train_out):
    """The constants of the proposals' code that BUSTLE's extractor does not already give."""
    import bustle
    base = set(bustle.constants(train_in, train_out))
    return [c for c in llm_repair34.code_constants(codes) if c not in base]


# ------------------------------------------------------------------------------------------------------ the arms
def arms_of(props, eng, rep):
    """The four arms' right/wrong, and where H's answer came from."""
    first = props[0] if props else None
    l1 = bool(first and first["right"])
    passing = next((p for p in props if p["passes"]), None)
    lc = bool(passing["right"]) if passing else l1
    if passing:
        h, src = bool(passing["right"]), f"checked{passing['i'] + 1}"
    elif rep is not None and rep["passes"]:
        h, src = bool(rep["right"]), "repaired"
    elif eng["passes"]:
        h, src = bool(eng["right"]), "engine"
    else:
        h, src = l1, ("unchecked" if first and first["parsed"] else "none")
    return {"L1": l1, "LC": lc, "H": h, "E": bool(eng["right"])}, src


def run_task(task, chat=None, k=K, engine_seconds=ENGINE_SECONDS, max_tokens=MAX_TOKENS, code_seconds=CODE_SECONDS,
             allow_model_code=False, budget=None):
    """One task through the protocol above. Returns (row, codes): the row holds names, scores, tokens, seconds and
    the engine's programs (no task text); codes are the proposals' code, in order."""
    tr_in, tr_out, te_in, te_out = task["train_in"], task["train_out"], task["test_in"], task["test_out"]
    if chat is not None and not allow_model_code:
        raise ValueError("model-written code runs only with allow_model_code=True")
    t0 = time.time()
    props, codes = [], []
    if chat is not None:
        prompt = build_prompt(tr_in, tr_out, te_in)
        for i in range(k):
            if budget is not None and budget.exhausted():
                props.append({"i": i, "err": "budget", "finish": None, "ptok": 0, "ctok": 0, "ttok": 0, "sec": 0.0,
                              "parsed": False, "refused": False, "ran": False, "fits": False, "passes": False,
                              "right": False})
                codes.append(None)
                break
            c = chat.call(prompt, max_tokens, TEMPERATURES[0] if i == 0 else TEMPERATURES[1])
            if budget is not None:
                budget.add(c["ttok"])
            code = parse_code(c["text"])
            p = {"i": i, "err": c["err"], "finish": c["finish"], "ptok": c["ptok"], "ctok": c["ctok"],
                 "ttok": c["ttok"], "sec": c["sec"], "parsed": code is not None, "refused": False, "ran": False,
                 "fits": False, "passes": False, "right": False}
            if code is not None:
                ev = eval_all(code, tr_in, tr_out, te_in, timeout_s=code_seconds)
                p.update(refused=ev["refused"], ran=ev["ran"], fits=ev["fits"], passes=ev["passes"],
                         right=is_right(ev["test"], te_out))
            props.append(p)
            codes.append(code)
            if p["passes"]:
                break
    eng = engine_search(tr_in, tr_out, te_in, engine_seconds)
    eng["right"] = bool(eng["passes"] and is_right(eng["test"], te_out))
    rep = None
    if props and not any(p["passes"] for p in props):
        extra = new_constants([c for c in codes if c], tr_in, tr_out)
        if extra:
            rep = engine_search(tr_in, tr_out, te_in, engine_seconds, constants=extra)
            rep["right"] = bool(rep["passes"] and is_right(rep["test"], te_out))
            rep["constants"] = len(extra)
    arms, src = arms_of(props, eng, rep)
    strip = lambda d: None if d is None else {k2: v for k2, v in d.items() if k2 != "test"}  # noqa: E731
    row = {"name": task.get("name"), "set": task.get("set"), "train": len(tr_out), "test": len(te_out),
           "props": props, "engine": strip(eng), "repair": strip(rep), "arms": arms, "source": src,
           "seconds": round(time.time() - t0, 2)}
    return row, codes


def cost_usd(ptok, ctok):
    return ptok * PRICE_IN + ctok * PRICE_OUT
