"""Hybrid synthesis over sx.c top-K exact fits:
  1. Zero-LLM FlashFill-style syntactic AST + unlabeled token-boundary ranker (`flashfill_ast_score`, `flashfill_rank_fits`).
  2. Contrastive Multiple-Choice SLM selector (`contrastive_mc_select`) with logprob-margin abstention
     (supports OpenAI-compatible servers with `logprobs=True` and Ollama; NO cheating test-label oracle).
  3. 1-2 Click Version-Space Active Disambiguation (`active_disambiguate`) using minimax / max-entropy
     splitting over surviving candidate equivalence classes (strictly non-peeking).
  4. Competing baselines: direct transduction (Arm B) and model-written Python pass@K (Arm C, given the same
     unlabeled input rows as sx.c; run behind a filter and a restricted runner, and only when asked for).

What a check of these parts found is in docs/check_28761d7.md: on PROSE the hand-set ranker (1) is 12 points below
simply taking the lightest fit, so the lightest fit is the default order everywhere (`order="lightest"`) and the
ranker is opt-in (`order="ast"`).
"""
import ast
import json
import math
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import run30  # noqa: E402
import sx  # noqa: E402
import views as views_mod  # noqa: E402
from nnps.strings import synthesize_strings  # noqa: E402


TRANSDUCE_PROMPT = """You are given examples of a text transformation. Each example has one or more input strings and one output string.

Examples:
{examples}

Apply the exact same transformation to each of the following {n} inputs. Answer with a JSON list of {n} strings in order, and nothing else.

Inputs:
{inputs}
"""

CONST_PROMPT = """You are given examples of a text transformation.

Examples:
{examples}

List up to 3 short literal string or integer constants (e.g. delimiters, prefixes, suffixes, fixed tokens) that appear in or govern this transformation. Answer with a JSON list of at most 3 strings or integers, and nothing else.
"""

PYTHON_PROMPT = """You are given examples of a text transformation. Each input is a list of strings `row` and the output is a single string.

Examples:
{examples}
{unlabeled_block}
Write a self-contained Python function `def transform(row):` returning the transformed string (you may use `re`, `math`, `datetime`, `calendar` if needed). Output ONLY a ```python code block.
"""

CONTRASTIVE_MC_PROMPT = """You are given examples of a text transformation and {n_opts} candidate programs that ALL match the training examples exactly, but disagree on the unlabeled inputs below.

Training examples:
{examples}

Distinguishing unlabeled inputs:
{dist_inputs}

Candidate programs and their outputs on those distinguishing inputs:
{options}

Which single candidate generalizes the intended transformation best? Answer with ONLY the single letter ({label_list}).
"""

_MC_LABELS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def _fmt_examples(train_in, train_out):
    return "\n".join(
        f"Input: {json.dumps(i, ensure_ascii=False)}  Output: {json.dumps(o, ensure_ascii=False)}"
        for i, o in zip(train_in, train_out)
    )


def _fmt_unlabeled_block(unlabeled, cap=10):
    if not unlabeled:
        return ""
    sample = sx.Engine.select_unlabeled([list(r) for r in unlabeled], cap)
    lines = "\n".join(f"Input: {json.dumps(r, ensure_ascii=False)}" for r in sample)
    return f"\nAdditional unlabeled inputs (your function must handle all of these formats cleanly too):\n{lines}\n"


def parse_json_list(text, expected_len=None):
    if not text:
        return None
    m = re.search(r"\[.*\]", text, re.S)
    if not m:
        return None
    try:
        val = json.loads(m.group(0))
    except json.JSONDecodeError:
        return None
    if not isinstance(val, list):
        return None
    if expected_len is not None and len(val) != expected_len:
        return None
    return val


def parse_python_code(text):
    if not text:
        return None
    m = re.search(r"```(?:python)?\s*(.*?)```", text, re.S | re.I)
    code = m.group(1) if m else text
    return code.strip() or None


def _logsumexp(vals):
    if not vals:
        return float("-inf")
    m = max(vals)
    return m + math.log(sum(math.exp(v - m) for v in vals))


def parse_choice_letter(text, labels):
    if not text:
        return None
    allowed = set(labels)
    for tok in re.findall(r"[A-Za-z]", text.strip().upper()):
        if tok in allowed:
            return tok
    return None


def extract_option_logprobs(top_logprobs, labels):
    """Aggregate token logprobs across whitespace/case variants ('A', ' A', 'a') into {label: logprob} and margin."""
    buckets = {lab: [] for lab in labels}
    for entry in (top_logprobs or []):
        tok = entry.get("token", "")
        lp = entry.get("logprob")
        if lp is None:
            continue
        norm = tok.strip().upper()
        if norm in buckets:
            buckets[norm].append(float(lp))
    agg = {lab: _logsumexp(lps) for lab, lps in buckets.items() if lps}
    if not agg:
        return {}, None, None
    ranked = sorted(agg.items(), key=lambda kv: kv[1], reverse=True)
    top1_lab, top1_lp = ranked[0]
    if len(ranked) >= 2:
        margin = float(top1_lp - ranked[1][1])
    else:
        # Only one option appeared in top_logprobs; compare against remaining probability mass floor
        p_top = min(1.0 - 1e-9, math.exp(min(0.0, top1_lp)))
        margin = float(top1_lp - math.log(max(1e-9, 1.0 - p_top)))
    return agg, top1_lab, margin


# -------------------------------------------------------------------------------------- SLM Backends
class SLMBackend:
    """Minimal interface any real local/remote small LLM backend implements (no test-label peeking)."""

    name = "base"

    def complete(self, prompt, max_tokens=256, temperature=0.0):
        raise NotImplementedError

    def choose_option_logprobs(self, prompt, labels):
        """Return {'choice': label_or_None, 'logprobs': dict, 'margin': float_or_None, 'raw': str_or_None, 'sec': float}."""
        t0 = time.perf_counter()
        raw = self.complete(prompt, max_tokens=4, temperature=0.0)
        choice = parse_choice_letter(raw, labels)
        return {"choice": choice, "logprobs": {}, "margin": None, "raw": raw, "sec": time.perf_counter() - t0}

    def transduce(self, train_in, train_out, query_in):
        t0 = time.perf_counter()
        prompt = TRANSDUCE_PROMPT.format(
            examples=_fmt_examples(train_in, train_out),
            n=len(query_in),
            inputs="\n".join(json.dumps(r, ensure_ascii=False) for r in query_in),
        )
        raw = self.complete(prompt, max_tokens=max(64, 32 * len(query_in)), temperature=0.0)
        parsed = parse_json_list(raw, expected_len=len(query_in))
        outs = [str(x) for x in parsed] if parsed is not None else None
        return outs, time.perf_counter() - t0

    def propose_constants(self, train_in, train_out):
        t0 = time.perf_counter()
        prompt = CONST_PROMPT.format(examples=_fmt_examples(train_in, train_out))
        raw = self.complete(prompt, max_tokens=64, temperature=0.0)
        parsed = parse_json_list(raw)
        consts = []
        if parsed:
            for v in parsed[:3]:
                if isinstance(v, (str, int)) and not isinstance(v, bool):
                    consts.append(v)
        return consts, time.perf_counter() - t0

    def propose_python(self, train_in, train_out, unlabeled=None, k=5):
        """Generate up to k candidate Python transform(row) programs, receiving unlabeled rows symmetrically."""
        t0 = time.perf_counter()
        prompt = PYTHON_PROMPT.format(
            examples=_fmt_examples(train_in, train_out),
            unlabeled_block=_fmt_unlabeled_block(unlabeled, cap=10),
        )
        codes = []
        for idx in range(k):
            temp = 0.0 if idx == 0 else 0.4
            raw = self.complete(prompt, max_tokens=384, temperature=temp)
            code = parse_python_code(raw)
            if code:
                codes.append(code)
        return codes, time.perf_counter() - t0


_KEY_HOSTS = (("api.openai.com", "OPENAI_API_KEY"), ("huggingface.co", "HF_TOKEN"), ("integrate.api.nvidia.com", "NVIDIA_API_KEY"))


def _env_key_for(base_url):
    """An API key from the environment, only for the host it belongs to: a key is never sent to another server
    (a local one, a typo, a proxy) unless it is passed as `api_key`."""
    import urllib.parse
    u = urllib.parse.urlparse(base_url)
    host = (u.hostname or "").lower()
    if u.scheme != "https":
        return None
    for h, var in _KEY_HOSTS:
        if host == h or host.endswith("." + h):
            return os.environ.get(var)
    return None


class OpenAICompatBackend(SLMBackend):
    """Works with llama-server, vLLM, SGLang, Ollama /v1, LM Studio, or Hugging Face Router."""

    def __init__(self, model, base_url="http://127.0.0.1:8080/v1", api_key=None, timeout=120):
        self.model = model
        self.name = f"openai:{model}"
        self.url = base_url.rstrip("/") + "/chat/completions"
        self.api_key = api_key or _env_key_for(base_url) or "local"
        self.timeout = timeout

    def _post(self, payload):
        body = json.dumps(payload).encode()
        req = urllib.request.Request(
            self.url,
            data=body,
            headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as f:
                return json.load(f)
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
            return None

    def complete(self, prompt, max_tokens=256, temperature=0.0):
        data = self._post({
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": temperature,
            "max_tokens": max_tokens,
        })
        if not data:
            return None
        return (data.get("choices") or [{}])[0].get("message", {}).get("content")

    def choose_option_logprobs(self, prompt, labels):
        t0 = time.perf_counter()
        data = self._post({
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.0,
            "max_tokens": 4,
            "logprobs": True,
            "top_logprobs": min(20, max(5, len(labels) * 2)),
        })
        dt = time.perf_counter() - t0
        if not data:
            return {"choice": None, "logprobs": {}, "margin": None, "raw": None, "sec": dt}
        ch0 = (data.get("choices") or [{}])[0]
        raw = (ch0.get("message") or {}).get("content")
        lp_content = (ch0.get("logprobs") or {}).get("content") or []
        agg, lp_choice, margin = {}, None, None
        for item in lp_content:
            if not isinstance(item, dict):
                continue
            cand_agg, cand_choice, cand_margin = extract_option_logprobs(item.get("top_logprobs", []), labels)
            if cand_agg:
                agg, lp_choice, margin = cand_agg, cand_choice, cand_margin
                break
        choice = lp_choice or parse_choice_letter(raw, labels)
        return {"choice": choice, "logprobs": agg, "margin": margin, "raw": raw, "sec": dt}


class OllamaBackend(SLMBackend):
    """Direct local Ollama HTTP client (http://127.0.0.1:11434/api/chat)."""

    def __init__(self, model="qwen2.5:3b", host="http://127.0.0.1:11434", timeout=120):
        self.model = model
        self.name = f"ollama:{model}"
        self.url = host.rstrip("/") + "/api/chat"
        self.timeout = timeout

    def _post(self, payload):
        body = json.dumps(payload).encode()
        req = urllib.request.Request(self.url, data=body, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as f:
                return json.load(f)
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
            return None

    def complete(self, prompt, max_tokens=256, temperature=0.0):
        data = self._post({
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
            "options": {"temperature": temperature, "num_predict": max_tokens},
        })
        if not data:
            return None
        return (data.get("message") or {}).get("content")

    def choose_option_logprobs(self, prompt, labels):
        t0 = time.perf_counter()
        data = self._post({
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
            "logprobs": True,
            "top_logprobs": min(20, max(5, len(labels) * 2)),
            "options": {"temperature": 0.0, "num_predict": 4},
        })
        dt = time.perf_counter() - t0
        if not data:
            return {"choice": None, "logprobs": {}, "margin": None, "raw": None, "sec": dt}
        raw = (data.get("message") or {}).get("content")
        lp_list = data.get("logprobs") or []
        agg, lp_choice, margin = {}, None, None
        for item in lp_list:
            if not isinstance(item, dict):
                continue
            cand_agg, cand_choice, cand_margin = extract_option_logprobs(item.get("top_logprobs", []), labels)
            if cand_agg:
                agg, lp_choice, margin = cand_agg, cand_choice, cand_margin
                break
        choice = lp_choice or parse_choice_letter(raw, labels)
        return {"choice": choice, "logprobs": agg, "margin": margin, "raw": raw, "sec": dt}


# --------------------------------------------------------- Zero-LLM FlashFill-Style Syntactic AST Ranker
def eval_fit_rows(fit, rows, view_specs=None):
    """Evaluate a synthesized fit dict on raw input rows (applying view_specs when present)."""
    work = views_mod.apply_view_specs(rows, view_specs) if view_specs else rows
    tree = fit["tree"]
    return [run30.ev(tree, r, filt=False) for r in work]


def _depends_on_input(node):
    """True iff `node` references at least one input column ('in', k)."""
    if not isinstance(node, tuple):
        return False
    if node[0] == "in":
        return True
    if node[0] == "lit":
        return False
    return any(_depends_on_input(k) for k in node[1])


def _eval_const_int(node):
    """If `node` is an input-independent integer expression (literal, Add(2, 3), Len('Ann ')), return its int value."""
    if not isinstance(node, tuple) or _depends_on_input(node):
        return None
    val = run30.ev(node, [], filt=False)
    if isinstance(val, int) and not isinstance(val, bool):
        return val
    return None


def _has_find_index(node):
    """True if an integer-valued AST subtree uses a delimiter-anchored Find (ops 2, 3) on an input: a literal
    string looked up in an input column, Find(' ', in1) or Find('-', in1, start).
    Commit 28761d7 counted any Find that touches an input, so Find(Left('er', 1), Concatenate(Left(in1, 2), 'er'))
    earned the bonus and a program of weight 11 beat Left(in1, 3) (docs/check_28761d7.md, section 4)."""
    if not isinstance(node, tuple) or node[0] in ("lit", "in"):
        return False
    op, kids = node
    if op in (2, 3) and kids[0][0] == "lit" and isinstance(kids[0][1], str) and kids[1][0] == "in":
        return True
    return any(_has_find_index(k) for k in kids)


def _has_to_text(node):
    """True if an integer index subtree uses To_Text (op 17) — e.g. Len(To_Text(Len(x))) arithmetic hacks."""
    if not isinstance(node, tuple) or node[0] in ("lit", "in"):
        return False
    op, kids = node
    if op == 17:
        return True
    return any(_has_to_text(k) for k in kids)


def _len_count(node):
    """Count Len (op 5) occurrences inside an integer index subtree."""
    if not isinstance(node, tuple) or node[0] in ("lit", "in"):
        return 0
    op, kids = node
    return (1 if op == 5 else 0) + sum(_len_count(k) for k in kids)


def _has_dynamic_index(node):
    """True if an integer-valued AST subtree genuinely depends on an input via Find (2, 3) or Len (5)."""
    if not isinstance(node, tuple) or node[0] in ("lit", "in"):
        return False
    op, kids = node
    if op in (2, 3, 5) and _depends_on_input(node):
        return True
    return any(_has_dynamic_index(k) for k in kids)


def _score_index_arg(node, const_pen, find_bonus, len_bonus, allow_one=False):
    """Score an integer position/length argument of Left/Right/Mid/Replace."""
    cv = _eval_const_int(node)
    if cv is not None:
        if allow_one and cv == 1:
            return 0.4
        if cv >= 2:
            return -const_pen
        return 0.0
    if _has_to_text(node) or _len_count(node) >= 2:
        return -6.0  # Rube-Goldberg arithmetic constant encoding (e.g. Len(To_Text(Add(1, Len(in1)))))
    if _has_find_index(node):
        return find_bonus
    if _has_dynamic_index(node):
        return len_bonus
    return 0.0


def _ast_structural_score(tree):
    """FlashFill / BlinkFill-style syntactic prior over a BUSTLE AST (purely structural, zero labels/LLM)."""
    score = 0.0
    n_nodes = 0

    def walk(nd):
        nonlocal score, n_nodes
        n_nodes += 1
        if nd[0] in ("lit", "in"):
            return
        op, kids = nd
        if op == 4:  # Left(s, n)
            score += _score_index_arg(kids[1], const_pen=2.2, find_bonus=2.8, len_bonus=0.8, allow_one=True)
        elif op == 9:  # Right(s, n)
            score += _score_index_arg(kids[1], const_pen=2.2, find_bonus=2.8, len_bonus=0.8, allow_one=False)
        elif op == 6:  # Mid(s, start, length)
            score += _score_index_arg(kids[1], const_pen=3.2, find_bonus=2.8, len_bonus=0.8, allow_one=False)
            ln_c = _eval_const_int(kids[2])
            if ln_c is not None and ln_c > 20:
                pass  # 99 = to-end sentinel is not penalized
            else:
                score += _score_index_arg(kids[2], const_pen=2.2, find_bonus=1.8, len_bonus=0.6, allow_one=False)
        elif op == 8:  # Replace(text, start, n, rep)
            score += _score_index_arg(kids[1], const_pen=2.6, find_bonus=1.8, len_bonus=0.6, allow_one=False)
            ln_c = _eval_const_int(kids[2])
            if ln_c is not None and ln_c > 20:
                pass
            else:
                score += _score_index_arg(kids[2], const_pen=2.6, find_bonus=1.6, len_bonus=0.6, allow_one=False)
        elif op == 18:  # If(c, a, b)
            score -= 2.0
        elif op in (15, 16):  # Substitute
            score += 0.4
        for k in kids:
            walk(k)

    walk(tree)
    return score, n_nodes


_DELIMS = set(" -_.@/:,;()[]|")


def _token_boundary_stats(rows, outputs, fixed_tokens):
    """Fraction of variable alphanumeric tokens (len >= 2) in `outputs` that align on word/token boundaries
    vs cut mid-word inside the corresponding raw input row."""
    clean_toks, cut_toks = 0, 0
    for row, out in zip(rows, outputs):
        if not isinstance(out, str):
            continue
        raw_low = "\x00".join(str(x) for x in row).lower()
        for tok in re.findall(r"[A-Za-z0-9]+", out):
            tl = tok.lower()
            if len(tl) < 2 or tl in fixed_tokens:
                continue
            if tl not in raw_low:
                continue
            if re.search(rf"(?<![a-z0-9]){re.escape(tl)}(?![a-z0-9])", raw_low):
                clean_toks += 1
            else:
                cut_toks += 1
    tot = clean_toks + cut_toks
    return (clean_toks / tot if tot > 0 else None), cut_toks, tot


def _fixed_output_tokens(train_out):
    """Alphanumeric tokens appearing identically in EVERY training output (e.g. fixed suffix 'org' or 'Q')."""
    if not train_out:
        return set()
    sets = [set(t.lower() for t in re.findall(r"[A-Za-z0-9]+", o)) for o in train_out]
    return set.intersection(*sets) if sets else set()


def _unlabeled_consistency_score(train_in, train_out, unlabeled, outs_u):
    """Zero-LLM behavioral quality of a fit's outputs on unlabeled rows vs training output invariants."""
    if not unlabeled:
        return 0.0
    n = len(outs_u)
    score = 0.0
    n_none = sum(o is None for o in outs_u)
    if n_none:
        return -50.0 * (n_none / n)

    # 1. Empty outputs when training outputs are all non-empty
    if all(o != "" for o in train_out):
        frac_empty = sum(o == "" for o in outs_u) / n
        score -= 18.0 * frac_empty

    # 2. Leading/trailing whitespace leaks when training outputs have none
    if all(o == o.strip() for o in train_out):
        frac_ws = sum(o != o.strip() for o in outs_u) / n
        score -= 14.0 * frac_ws

    # 3. Delimiter leakage (e.g. Left("AB-99", 3) -> "AB-" when no training output contains '-')
    train_chars = set("".join(train_out))
    forbidden_delims = _DELIMS - train_chars
    if forbidden_delims:
        frac_leak = sum(any(ch in forbidden_delims for ch in o) for o in outs_u) / n
        score -= 10.0 * frac_leak

    # 4. Token-boundary alignment (BlinkFill heuristic): ONLY penalize mid-word cuts when training
    #    outputs themselves align cleanly on token boundaries!
    fixed_toks = _fixed_output_tokens(train_out)
    tr_clean, _, tr_tot = _token_boundary_stats(train_in, train_out, fixed_toks)
    if tr_tot > 0 and tr_clean is not None and tr_clean >= 0.8:
        u_clean, _, u_tot = _token_boundary_stats(unlabeled, outs_u, fixed_toks)
        if u_tot > 0 and u_clean is not None:
            score -= 16.0 * (1.0 - u_clean)
            score += 3.0 * u_clean

    # 5. Character-class & casing invariants
    if any(o for o in train_out) and all(o.isdigit() for o in train_out if o):
        frac_bad = sum(not o.isdigit() for o in outs_u if o) / n
        score -= 9.0 * frac_bad
    if any(any(c.isalpha() for c in o) for o in train_out) and all(o == o.upper() for o in train_out):
        frac_bad = sum(any(c.isalpha() for c in o) and o != o.upper() for o in outs_u) / n
        score -= 5.0 * frac_bad
    if any(any(c.isalpha() for c in o) for o in train_out) and all(o == o.lower() for o in train_out):
        frac_bad = sum(any(c.isalpha() for c in o) and o != o.lower() for o in outs_u) / n
        score -= 5.0 * frac_bad

    # 6. Output syntactic shape consistency (when training outputs share a tight shape family)
    tr_sigs = {sx.Engine._row_sig([o])[0] for o in train_out}
    if len(tr_sigs) <= 2:
        frac_mismatch = sum(sx.Engine._row_sig([o])[0] not in tr_sigs for o in outs_u) / n
        score -= 5.0 * frac_mismatch

    # 7. Constant-output collapse penalty when training outputs are diverse
    if len(set(train_out)) >= max(2, len(train_out) - 1) and len(set(tuple(r) for r in unlabeled)) >= 3:
        if len(set(outs_u)) == 1:
            score -= 6.0

    return score


def flashfill_ast_score(fit, train_in, train_out, unlabeled=None, view_specs=None, precomputed_outs=None):
    """Compute a Zero-LLM FlashFill-style generalization score for an exact sx.c fit (higher is better)."""
    ast_s, n_nodes = _ast_structural_score(fit["tree"])
    outs_u = precomputed_outs
    if outs_u is None and unlabeled:
        outs_u = eval_fit_rows(fit, unlabeled, view_specs=view_specs)
    unl_s = _unlabeled_consistency_score(train_in, train_out, unlabeled or [], outs_u or [])
    occam = -0.22 * float(fit.get("weight", 0)) - 0.06 * float(n_nodes)
    return ast_s + unl_s + occam


ORDERS = ("lightest", "ast")


def deduplicate_fits_by_behavior(fits, train_in, train_out, unlabeled, view_specs=None, order="lightest"):
    """Group fits into classes that behave alike on `unlabeled`, keep the best fit of each class, best class first.
    order="lightest" (default): by weight, then shorter text, as study 31's engine chooses.
    order="ast": by flashfill_ast_score, the hand-set ranker of commit 28761d7. On PROSE that ranker is right on
    32.4% of tasks where the lightest fit of the same pool is right on 44.6% (docs/check_28761d7.md), so it is
    kept for experiments and is not the default anywhere."""
    if order not in ORDERS:
        raise ValueError(f"order is one of {ORDERS}")
    if not fits:
        return [], []
    light = lambda f: (-f.get("weight", 0), -len(f.get("text", "")))
    if not unlabeled:
        key = (lambda f: (flashfill_ast_score(f, train_in, train_out),) + light(f)) if order == "ast" else light
        return [max(fits, key=key)], [()]

    work_rows = views_mod.apply_view_specs(unlabeled, view_specs) if view_specs else unlabeled
    best_per_beh = {}
    for f in fits:
        tree = f["tree"]
        outs = tuple(run30.ev(tree, r, filt=False) for r in work_rows)
        if order == "ast":
            key = (flashfill_ast_score(f, train_in, train_out, unlabeled, view_specs=view_specs, precomputed_outs=outs),) + light(f)
        else:
            key = light(f)
        if outs not in best_per_beh or key > best_per_beh[outs][0]:
            best_per_beh[outs] = (key, f)

    ordered = sorted(best_per_beh.items(), key=lambda kv: kv[1][0], reverse=True)
    uniq_outs = [outs for outs, _ in ordered]
    uniq_fits = [val[1] for _, val in ordered]
    return uniq_fits, uniq_outs


def flashfill_rank_fits(fits, train_in, train_out, unlabeled=None, view_specs=None):
    """The hand-set ranker of commit 28761d7 (order="ast") over sx.c's k fits: syntactic prior plus checks of the
    outputs on unlabeled rows. Opt-in: see deduplicate_fits_by_behavior for what it does on PROSE."""
    uniq_fits, uniq_outs = deduplicate_fits_by_behavior(fits, train_in, train_out, unlabeled or [], view_specs=view_specs, order="ast")
    if not uniq_fits:
        return None, {"unique_behaviors": 0, "top_score": None, "second_score": None}
    s0 = flashfill_ast_score(uniq_fits[0], train_in, train_out, unlabeled, view_specs=view_specs, precomputed_outs=uniq_outs[0] or None)
    s1 = (
        flashfill_ast_score(uniq_fits[1], train_in, train_out, unlabeled, view_specs=view_specs, precomputed_outs=uniq_outs[1] or None)
        if len(uniq_fits) > 1 else None
    )
    return uniq_fits[0], {
        "unique_behaviors": len(uniq_fits),
        "top_score": round(s0, 3),
        "second_score": round(s1, 3) if s1 is not None else None,
        "score_margin": round(s0 - s1, 3) if s1 is not None else None,
    }


def choose_fit(fits, train_in, train_out, unlabeled=None, view_specs=None, order="lightest"):
    """The fit to answer with: the lightest (default) or the hand-set ranker's choice (order="ast")."""
    if order == "ast":
        return flashfill_rank_fits(fits, train_in, train_out, unlabeled, view_specs=view_specs)
    uniq_fits, _ = deduplicate_fits_by_behavior(fits, train_in, train_out, unlabeled or [], view_specs=view_specs, order=order)
    if not uniq_fits:
        return None, {"unique_behaviors": 0}
    return uniq_fits[0], {"unique_behaviors": len(uniq_fits)}


# -------------------------------------------- Distinguishing Rows & Contrastive Multiple-Choice SLM Selection
def select_distinguishing_rows(fit_outputs, m=5):
    """Greedily pick up to m unlabeled row indices maximizing newly separated pairs (a, b) of fits."""
    k = len(fit_outputs)
    if k <= 1 or not fit_outputs[0]:
        return []
    n_rows = len(fit_outputs[0])
    all_pairs = [(a, b) for a in range(k) for b in range(a + 1, k)]
    unsep = set(all_pairs)
    chosen = []
    used = set()
    for _ in range(min(m, n_rows)):
        best_j, best_key = None, (-1, -1, 0)
        for j in range(n_rows):
            if j in used:
                continue
            newly = sum(1 for a, b in unsep if fit_outputs[a][j] != fit_outputs[b][j])
            total = sum(1 for a, b in all_pairs if fit_outputs[a][j] != fit_outputs[b][j])
            if total == 0:
                continue
            key = (newly, total, -j)
            if key > best_key:
                best_key = key
                best_j = j
        if best_j is None:
            break
        chosen.append(best_j)
        used.add(best_j)
        unsep = {(a, b) for a, b in unsep if fit_outputs[a][best_j] == fit_outputs[b][best_j]}
    return chosen


def build_contrastive_mc_prompt(train_in, train_out, unlabeled, uniq_fits, uniq_outs, dist_idx, max_options=6):
    """Construct a compact contrastive multiple-choice prompt showing top candidate programs and their outputs
    on maximally disagreeing unlabeled rows."""
    k = min(len(uniq_fits), max_options, len(_MC_LABELS))
    labels = list(_MC_LABELS[:k])
    dist_lines = "\n".join(
        f"  Row {r_i + 1}: {json.dumps(unlabeled[j], ensure_ascii=False)}"
        for r_i, j in enumerate(dist_idx)
    )
    opt_lines = []
    for lab, f, outs in zip(labels, uniq_fits[:k], uniq_outs[:k]):
        vals = [outs[j] for j in dist_idx]
        opt_lines.append(
            f"  {lab}) Program: {f.get('text', '')}\n"
            f"     Outputs: {json.dumps(vals, ensure_ascii=False)}"
        )
    prompt = CONTRASTIVE_MC_PROMPT.format(
        n_opts=k,
        examples=_fmt_examples(train_in, train_out),
        dist_inputs=dist_lines,
        options="\n".join(opt_lines),
        label_list=", ".join(labels),
    )
    return prompt, labels


def contrastive_mc_select(fits, train_in, train_out, unlabeled, llm, view_specs=None, m=5,
                          max_options=6, margin_threshold=0.7, require_logprobs=False, order="lightest"):
    """Contrastive multiple-choice SLM selection with logprob-margin abstention.

    - Zero LLM calls if all fits agree on all unlabeled rows.
    - If SLM returns a choice with logprob margin < margin_threshold (or fails to parse, or logprobs missing
      when require_logprobs=True), abstains cleanly (`abstained=True`) and falls back to the first fit in
      `order` (the lightest by default), allowing callers to escalate abstained tasks to active disambiguation.
    """
    uniq_fits, uniq_outs = deduplicate_fits_by_behavior(fits, train_in, train_out, unlabeled or [], view_specs=view_specs, order=order)
    if not uniq_fits:
        return None, {"llm_calls": 0, "llm_sec": 0.0, "unique_behaviors": 0, "dist_count": 0, "abstained": False}
    if len(uniq_fits) == 1 or not unlabeled or llm is None:
        return uniq_fits[0], {
            "llm_calls": 0, "llm_sec": 0.0, "unique_behaviors": len(uniq_fits),
            "dist_count": 0, "abstained": False, "reason": "unanimous_or_no_llm",
        }

    dist_idx = select_distinguishing_rows(uniq_outs[:max_options], m=m)
    if not dist_idx:
        return uniq_fits[0], {
            "llm_calls": 0, "llm_sec": 0.0, "unique_behaviors": len(uniq_fits),
            "dist_count": 0, "abstained": False, "reason": "no_disagreement",
        }

    prompt, labels = build_contrastive_mc_prompt(
        train_in, train_out, unlabeled, uniq_fits, uniq_outs, dist_idx, max_options=max_options
    )
    res = llm.choose_option_logprobs(prompt, labels)
    choice = res.get("choice")
    margin = res.get("margin")
    dt = float(res.get("sec", 0.0))

    abstained = False
    reason = "accepted"
    if choice not in labels:
        abstained = True
        reason = "unparsed_choice"
    elif margin is None and require_logprobs:
        abstained = True
        reason = "missing_logprobs"
    elif margin is not None and margin < float(margin_threshold):
        abstained = True
        reason = "low_logprob_margin"

    chosen = uniq_fits[0] if abstained else uniq_fits[labels.index(choice)]
    return chosen, {
        "llm_calls": 1,
        "llm_sec": dt,
        "unique_behaviors": len(uniq_fits),
        "dist_count": len(dist_idx),
        "choice": choice,
        "margin": round(margin, 4) if margin is not None else None,
        "margin_threshold": float(margin_threshold),
        "abstained": abstained,
        "reason": reason,
    }


# ------------------------------------------------------------ 1-2 Click Version-Space Active Disambiguation
def select_minimax_split_row(uniq_outs, surviving, used):
    """Pick the unused unlabeled row index minimizing worst-case remaining version-space size (minimax split),
    breaking ties by number of distinct answers, separating the top-2 AST-ranked hypotheses, and Shannon entropy."""
    if len(surviving) <= 1 or not uniq_outs or not uniq_outs[0]:
        return None, []
    n_rows = len(uniq_outs[0])
    k = len(surviving)
    best_j, best_key, best_opts = None, None, []
    for j in range(n_rows):
        if j in used:
            continue
        buckets = {}
        for c in surviving:
            v = uniq_outs[c][j]
            buckets[v] = buckets.get(v, 0) + 1
        if len(buckets) <= 1:
            continue
        worst = max(buckets.values())
        top2_sep = int(uniq_outs[surviving[0]][j] != uniq_outs[surviving[1]][j])
        ent = -sum((sz / k) * math.log2(sz / k) for sz in buckets.values())
        key = (-worst, len(buckets), top2_sep, round(ent, 6), -j)
        if best_key is None or key > best_key:
            best_key = key
            best_j = j
            # Distinct options ordered by AST rank of first surviving hypothesis producing each option
            seen_v, opts = set(), []
            for c in surviving:
                v = uniq_outs[c][j]
                if v not in seen_v:
                    seen_v.add(v)
                    opts.append(v)
            best_opts = opts
    return best_j, best_opts


def active_disambiguate(fits, train_in, train_out, unlabeled, query_fn, view_specs=None, max_clicks=2, order="lightest"):
    """Up to max_clicks questions to the user: `query_fn(row, candidate_outputs)` returns the wanted output of one
    unlabeled row, picked to split the fits that are still possible most evenly. No label is read while the fits
    are collected or the row is picked.

    Each answer is one more labelled example. A comparison with a method that gets three examples is fair only if
    that method gets the same rows too; with them, study 31's engine does about as well, and on PROSE better
    (docs/check_28761d7.md, section 3). What a click adds beyond the example is the choice of the row.
    """
    uniq_fits, uniq_outs = deduplicate_fits_by_behavior(fits, train_in, train_out, unlabeled or [], view_specs=view_specs, order=order)
    if not uniq_fits:
        return None, {"clicks": 0, "initial_classes": 0, "remaining_classes": 0, "queried_rows": [], "exhausted": False}
    if len(uniq_fits) == 1 or not unlabeled or max_clicks <= 0:
        return uniq_fits[0], {
            "clicks": 0, "initial_classes": len(uniq_fits), "remaining_classes": len(uniq_fits),
            "queried_rows": [], "exhausted": False,
        }

    surviving = list(range(len(uniq_fits)))
    used = set()
    queried = []
    exhausted = False
    for _ in range(int(max_clicks)):
        if len(surviving) <= 1:
            break
        j, opts = select_minimax_split_row(uniq_outs, surviving, used)
        if j is None:
            break
        used.add(j)
        answer = query_fn(unlabeled[j], opts)
        queried.append(j)
        nxt = [c for c in surviving if uniq_outs[c][j] == answer]
        if nxt:
            surviving = nxt
        else:
            exhausted = True
            break

    chosen = uniq_fits[surviving[0]]
    return chosen, {
        "clicks": len(queried),
        "initial_classes": len(uniq_fits),
        "remaining_classes": len(surviving),
        "queried_rows": queried,
        "exhausted": exhausted,
    }


def _make_runner(tree, view_specs):
    def run_chosen(inputs, _tree=tree, _specs=view_specs):
        row = list(inputs)
        if _specs:
            row = views_mod.apply_view_specs([row], _specs)[0]
        return run30.ev(_tree, row, filt=False)
    return run_chosen


def synthesize_topk(train_in, train_out, unlabeled, time_limit=3.0, top_k=12, use_views=True, full_column_views=True,
                    split=True, patience=2, cons_pen=6, piece_pen=6, order="lightest", max_exec=0):
    """No model, no click: sx.c's k lightest fits (with the unlabeled rows in the search, views over all rows,
    splitting), then one of them by `order` ("lightest" by default, "ast" for the hand-set ranker).
    time_limit=None with max_exec set gives the same pool on every machine."""
    ex = list(zip(train_in, train_out))
    r = synthesize_strings(
        ex, time_limit=time_limit, max_exec=max_exec, unlabeled=unlabeled, split=split, patience=patience,
        use_views=use_views, full_column_views=full_column_views, top_k=top_k, unify=False,
        cons_pen=cons_pen, piece_pen=piece_pen,
    )
    if r is None:
        return None, {"found": False, "cpu": 0.0, "n_fits": 0, "unique_behaviors": 0}
    chosen, meta = choose_fit(r["fits_found"], train_in, train_out, unlabeled, view_specs=r["view_specs"], order=order)
    meta.update({"found": True, "cpu": r["cpu"], "exec": r["exec"], "n_fits": len(r["fits_found"]), "order": order})
    return {
        **chosen, "fits_found": r["fits_found"], "view_specs": r["view_specs"],
        "cpu": r["cpu"], "run": _make_runner(chosen["tree"], r["view_specs"]),
    }, meta


def synthesize_with_ast_ranker(train_in, train_out, unlabeled, **kw):
    """synthesize_topk with the hand-set ranker of commit 28761d7 (order="ast"); kept under its old name."""
    kw.setdefault("order", "ast")
    return synthesize_topk(train_in, train_out, unlabeled, **kw)


def synthesize_with_slm(train_in, train_out, unlabeled, llm, time_limit=3.0, top_k=12, m_dist=5,
                        use_views=True, full_column_views=True, split=True, patience=2,
                        fallback_constants=True, margin_threshold=0.7, require_logprobs=False,
                        query_fn=None, max_clicks=2, cons_pen=6, piece_pen=6, order="lightest", max_exec=0):
    """Full hybrid pipeline:
      1. sx.c top-K exact fits + full-column views + split (+ optional SLM constant proposal on no-fit).
      2. Contrastive multiple-choice SLM selection with logprob-margin abstention (0 calls when unanimous).
      3. On abstention, optionally escalate to 1-2 clicks if `query_fn` is provided, else answer with the first
         fit in `order` (the lightest by default).
    Not run with a model so far: no number for steps 2 and 3 with a model exists (docs/check_28761d7.md).
    """
    ex = list(zip(train_in, train_out))
    r = synthesize_strings(
        ex, time_limit=time_limit, max_exec=max_exec, unlabeled=unlabeled, split=split, patience=patience,
        use_views=use_views, full_column_views=full_column_views, top_k=top_k, unify=False,
        cons_pen=cons_pen, piece_pen=piece_pen,
    )
    llm_calls, llm_sec, used_fallback = 0, 0.0, False
    if r is None and fallback_constants and llm is not None:
        consts, dt = llm.propose_constants(train_in, train_out)
        llm_calls += 1
        llm_sec += dt
        if consts:
            used_fallback = True
            r = synthesize_strings(
                ex, time_limit=None if time_limit is None else max(0.5, time_limit * 0.5),
                max_exec=max_exec // 2 if max_exec else 0, constants=[(c, 1) for c in consts],
                unlabeled=unlabeled, split=split, patience=patience,
                use_views=use_views, full_column_views=full_column_views, top_k=top_k, unify=False,
                cons_pen=cons_pen, piece_pen=piece_pen,
            )
    if r is None:
        return None, {"found": False, "llm_calls": llm_calls, "llm_sec": llm_sec, "used_fallback": used_fallback, "clicks": 0}

    chosen, meta = contrastive_mc_select(
        r["fits_found"], train_in, train_out, unlabeled, llm,
        view_specs=r["view_specs"], m=m_dist, margin_threshold=margin_threshold,
        require_logprobs=require_logprobs, order=order,
    )
    clicks = 0
    if meta.get("abstained") and query_fn is not None and max_clicks > 0:
        chosen, ad_meta = active_disambiguate(
            r["fits_found"], train_in, train_out, unlabeled, query_fn,
            view_specs=r["view_specs"], max_clicks=max_clicks, order=order,
        )
        clicks = ad_meta["clicks"]
        meta["active_disambig"] = ad_meta

    meta["llm_calls"] += llm_calls
    meta["llm_sec"] += llm_sec
    meta["used_fallback"] = used_fallback
    meta["cpu"] = r["cpu"]
    meta["n_fits"] = len(r["fits_found"])
    meta["clicks"] = clicks
    return {
        **chosen, "fits_found": r["fits_found"], "view_specs": r["view_specs"],
        "cpu": r["cpu"], "run": _make_runner(chosen["tree"], r["view_specs"]),
    }, meta


# -------------------------------------------------------------- Arm B (Transduction) & Arm C (Python pass@K)
def arm_direct_transduction(train_in, train_out, test_in, llm, chunk=40):
    """Arm B: standalone SLM directly predicts all test_in outputs in chunks."""
    outs, total_t, calls = [], 0.0, 0
    for a in range(0, len(test_in), chunk):
        part = test_in[a:a + chunk]
        got, dt = llm.transduce(train_in, train_out, part)
        total_t += dt
        calls += 1
        if got is None or len(got) != len(part):
            return None, {"llm_calls": calls, "llm_sec": total_t, "parsed": False}
        outs.extend(got)
    return outs, {"llm_calls": calls, "llm_sec": total_t, "parsed": True}


# Model-written Python: what it may import, and which attribute names it may touch. Everything else is refused.
# This is a filter plus a restricted runner, NOT a security boundary: run code from a model you do not control only
# inside a throwaway container or VM. arm_python_passk does not run it at all unless allow_model_code=True.
_SAFE_MODULES = {
    "re": ["compile", "match", "fullmatch", "search", "sub", "subn", "split", "findall", "finditer", "escape",
           "IGNORECASE", "I", "MULTILINE", "M", "DOTALL", "S", "VERBOSE", "X", "ASCII", "A"],
    "math": [n for n in dir(math) if not n.startswith("_")],
    "datetime": ["datetime", "date", "time", "timedelta", "timezone", "MINYEAR", "MAXYEAR"],
    "calendar": ["month_name", "month_abbr", "day_name", "day_abbr", "monthrange", "isleap", "leapdays", "weekday",
                 "monthcalendar", "MONDAY", "TUESDAY", "WEDNESDAY", "THURSDAY", "FRIDAY", "SATURDAY", "SUNDAY"],
    "string": ["ascii_letters", "ascii_lowercase", "ascii_uppercase", "digits", "hexdigits", "octdigits", "punctuation",
               "whitespace", "printable", "capwords"],
}
_SAFE_IMPORTS = set(_SAFE_MODULES)


def _public(*types_):
    return {n for t in types_ for n in dir(t) if not n.startswith("_")}


import datetime as _dt  # noqa: E402

_SAFE_ATTRS = frozenset(
    {n for names in _SAFE_MODULES.values() for n in names}
    | _public(str, list, dict, set, frozenset, tuple, int, float, bool, re.Pattern, re.Match,
              _dt.datetime, _dt.date, _dt.time, _dt.timedelta, _dt.timezone)
)
_BANNED_CALLS = {
    "eval", "exec", "compile", "open", "__import__", "input", "breakpoint",
    "globals", "locals", "vars", "getattr", "setattr", "delattr", "type", "object", "super", "memoryview",
}
_BANNED_NODES = (ast.ClassDef, ast.AsyncFunctionDef, ast.AsyncFor, ast.AsyncWith, ast.Await, ast.With, ast.Global, ast.Nonlocal)


def _is_safe_python(code):
    """The filter in front of the restricted runner: only the listed modules and their listed names may be imported,
    only attribute names of the listed modules and of plain values (str, list, dict, set, tuple, numbers, regex
    matches, dates) may be touched, no class, no `with`, no name or string containing a double underscore.
    An attribute allow-list, not a deny-list: `calendar.sys`, generator frames (`gi_frame.f_back.f_globals`) and
    whatever else is not a method of a plain value are refused without having to be named."""
    try:
        tree = ast.parse(code)
    except (SyntaxError, ValueError, RecursionError):
        return False
    for node in ast.walk(tree):
        if isinstance(node, _BANNED_NODES):
            return False
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name not in _SAFE_IMPORTS:
                    return False
        elif isinstance(node, ast.ImportFrom):
            if node.level or node.module not in _SAFE_IMPORTS:
                return False
            if any(alias.name not in _SAFE_MODULES[node.module] for alias in node.names):
                return False
        elif isinstance(node, ast.Attribute):
            if node.attr not in _SAFE_ATTRS:
                return False
        elif isinstance(node, ast.Name):
            if "__" in node.id or node.id in _BANNED_CALLS:
                return False
        elif isinstance(node, (ast.FunctionDef, ast.arg)):
            if "__" in (node.name if isinstance(node, ast.FunctionDef) else node.arg):
                return False
        elif isinstance(node, ast.Constant):
            if isinstance(node.value, str) and "__" in node.value:
                return False
    return True


_SANDBOX_RUNNER = r"""
import _strptime, calendar, datetime, json, math, re, resource, string, sys, time, types
datetime.datetime.strptime("2000-01-01", "%Y-%m-%d")
payload = json.load(sys.stdin)
# strptime and strftime import these two from C, through the caller's __import__: they get the one function each needs
internal = {"_strptime": types.SimpleNamespace(**{n: getattr(_strptime, n) for n in dir(_strptime) if n.startswith("_strptime")}),
            "time": types.SimpleNamespace(strftime=time.strftime)}
real = {"re": re, "math": math, "datetime": datetime, "calendar": calendar, "string": string}
# the code gets copies that hold the listed names only: no path from them back to sys or os
mods = {m: types.SimpleNamespace(**{n: getattr(real[m], n) for n in names if hasattr(real[m], n)})
        for m, names in payload["modules"].items()}
# limits of the operating system, which hold whatever the code reaches: no new file or socket can be opened
# (3 descriptors: stdin, stdout, stderr), nothing can be written to a file, 2 s of CPU, 512 MB
for lim, val in ((resource.RLIMIT_CPU, 2), (resource.RLIMIT_AS, 512 << 20), (resource.RLIMIT_FSIZE, 0), (resource.RLIMIT_NPROC, 0),
                 (resource.RLIMIT_NOFILE, 3)):
    try:
        resource.setrlimit(lim, (val, val))
    except (ValueError, OSError):
        pass
bi = __builtins__ if isinstance(__builtins__, dict) else vars(__builtins__)
safe_builtins = {k: bi[k] for k in (
    "abs", "all", "any", "bool", "chr", "dict", "divmod", "enumerate", "filter", "float", "frozenset",
    "int", "isinstance", "len", "list", "map", "max", "min", "ord", "pow", "range", "repr",
    "reversed", "round", "set", "slice", "sorted", "str", "sum", "tuple", "zip", "Exception",
    "ValueError", "IndexError", "TypeError", "KeyError", "AttributeError", "ZeroDivisionError", "True", "False", "None")
    if k in bi}
def _safe_import(name, globals=None, locals=None, fromlist=(), level=0):
    if not level and name in mods:
        return mods[name]
    if not level and name in internal:
        return internal[name]
    raise ImportError(name)
safe_builtins["__import__"] = _safe_import
ns = {"__builtins__": safe_builtins, **mods}
del real, bi
exec(payload["code"], ns, ns)
fn = ns.get("transform")
if not callable(fn):
    print(json.dumps({"ok": False, "err": "no transform"}))
    sys.exit(0)
for row, out in zip(payload["train_in"], payload["train_out"]):
    if str(fn(list(row))) != out:
        print(json.dumps({"ok": False, "fits": False}))
        sys.exit(0)
test_out = [str(fn(list(row))) for row in payload["test_in"]]
print(json.dumps({"ok": True, "fits": True, "outputs": test_out}))
"""


def eval_python_restricted(code, train_in, train_out, test_in, timeout_s=3.0, _skip_filter=False):
    """Run a candidate `transform(row)` in a separate Python process behind the filter above: copies of the allowed
    modules holding only the listed names, a short list of builtins, an empty environment, an empty working
    directory, and limits of the operating system: no new file or socket, no write to a file, 2 s of CPU, 512 MB.
    Returns (fits, test_outputs); a program that fails a training example or stops on any `test_in` row is rejected.
    Defence in depth, not a security boundary: with the filter skipped, code can still walk Python frames to the
    runner's own modules and then delete or rename files as this user (it cannot read or write a file, open a
    connection, or start a program that loads a shared library). `_skip_filter` is for the tests of the runner."""
    import shutil
    import tempfile
    if not _skip_filter and not _is_safe_python(code):
        return False, None
    payload = json.dumps({"code": code, "train_in": train_in, "train_out": train_out, "test_in": test_in,
                          "modules": _SAFE_MODULES})
    cwd = tempfile.mkdtemp(prefix="nnps_code_")
    try:
        proc = subprocess.run(
            [sys.executable, "-I", "-S", "-c", _SANDBOX_RUNNER],
            input=payload, text=True, capture_output=True, timeout=timeout_s, env={}, cwd=cwd,
        )
    except subprocess.TimeoutExpired:
        return False, None
    finally:
        shutil.rmtree(cwd, ignore_errors=True)
    if proc.returncode != 0 or not proc.stdout.strip():
        return False, None
    try:
        res = json.loads(proc.stdout.strip().splitlines()[-1])
    except json.JSONDecodeError:
        return False, None
    if not res.get("ok") or not res.get("fits"):
        return False, None
    return True, res.get("outputs")


eval_python_sandboxed = eval_python_restricted           # the name commit 28761d7 used; it was not a sandbox


def arm_python_passk(train_in, train_out, test_in, llm, k=5, timeout_s=3.0, allow_model_code=False):
    """Arm C: the model writes up to k Python `transform` functions, seeing the unlabeled `test_in` rows as sx.c
    does; the first that fits the training examples and runs on every `test_in` row answers.
    Code written by a model is run only with allow_model_code=True (see eval_python_restricted for what stands
    between that code and the machine, and why a throwaway container is still the place for it)."""
    if not allow_model_code:
        return None, {"llm_calls": 0, "llm_sec": 0.0, "fits": False,
                      "skipped": "model-written code is not run unless allow_model_code=True"}
    codes, dt = llm.propose_python(train_in, train_out, unlabeled=test_in, k=k)
    for idx, code in enumerate(codes):
        fits, outs = eval_python_restricted(code, train_in, train_out, test_in, timeout_s=timeout_s)
        if fits:
            return outs, {"llm_calls": len(codes), "llm_sec": dt, "fits": True, "attempt": idx + 1, "code": code}
    return None, {"llm_calls": len(codes), "llm_sec": dt, "fits": False}
