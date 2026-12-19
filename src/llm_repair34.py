"""Study 34, part 3: the language-model proposer run, written and tested but not run (no model is called here).

Per task:
  1. Propose: the model writes up to k Python `transform(row)` functions (slm_hybrid.PYTHON_PROMPT, with the
     unlabeled held-out inputs shown as the engine sees them).
  2. Check: each runs behind slm_hybrid's filter and restricted runner; the first that reproduces every training
     example answers ("checked").
  3. Repair: if none does, the string and small integer constants in the model's code go to the engine
     (nnps.strings.synthesize_strings(constants=...)); a program it finds that fits answers ("repaired").
  4. Otherwise the engine alone ("engine", when the model gave no constants), or no answer ("none").

Model-written code runs only with allow_model_code=True (see slm_hybrid.eval_python_restricted for what stands
between that code and the machine). The cost estimate uses study 31's measured tokens per task.
"""
import ast
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import slm_hybrid  # noqa: E402

# Study 31's language-model arm: 1,420,195 tokens over 327 PROSE tasks (results/study31/llm_prose.json).
STUDY31_TOKENS_PER_CALL = 1420195 / 327
# Cheapest hosted price for Nemotron 3 Ultra 550B, read 19 December 2026 (getdeploying.com): $0.50 per million input
# tokens, $2.20 per million output tokens. Study 31 recorded total tokens only, so a cost is a range between them.
PRICE_LOW, PRICE_HIGH = 0.50e-6, 2.20e-6


def code_constants(codes, max_len=30, max_int=100):
    """String and small integer constants in the model's code, for the engine's search (bools and long strings out)."""
    strings, ints = set(), set()
    for code in codes:
        try:
            tree = ast.parse(code)
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant):
                v = node.value
                if isinstance(v, str) and 0 < len(v) <= max_len:
                    strings.add(v)
                elif isinstance(v, int) and not isinstance(v, bool) and abs(v) <= max_int:
                    ints.add(v)
    return sorted(strings) + sorted(ints)


def propose(llm, train_in, train_out, test_in, k=5, max_tokens=4096):
    """Up to k candidate programs: the first at temperature 0, the rest at 0.4 (as slm_hybrid.propose_python)."""
    prompt = slm_hybrid.PYTHON_PROMPT.format(
        examples=slm_hybrid._fmt_examples(train_in, train_out),
        unlabeled_block=slm_hybrid._fmt_unlabeled_block(test_in, cap=10))
    codes, t0 = [], time.perf_counter()
    for idx in range(k):
        raw = llm.complete(prompt, max_tokens=max_tokens, temperature=0.0 if idx == 0 else 0.4)
        code = slm_hybrid.parse_python_code(raw)
        if code:
            codes.append(code)
    return codes, time.perf_counter() - t0


def solve_task(train_in, train_out, test_in, llm=None, k=5, time_limit=3.0, allow_model_code=False,
               max_tokens=4096, timeout_s=3.0):
    """Propose, check, repair; returns a record with the answer's source and its outputs on `test_in`."""
    rec = {"source": "none", "outputs": None, "proposals": 0, "constants": [], "llm_sec": 0.0, "engine_text": None}
    codes = []
    if llm is not None and allow_model_code:
        codes, rec["llm_sec"] = propose(llm, train_in, train_out, test_in, k=k, max_tokens=max_tokens)
        rec["proposals"] = len(codes)
        for code in codes:
            fits, outs = slm_hybrid.eval_python_restricted(code, train_in, train_out, test_in, timeout_s=timeout_s)
            if fits:
                rec.update(source="checked", outputs=outs)
                return rec
    consts = code_constants(codes)
    rec["constants"] = consts
    from nnps.strings import synthesize_strings
    r = synthesize_strings(list(zip(train_in, train_out)), time_limit=time_limit,
                           constants=[(c, 1) for c in consts] or None, unlabeled=test_in, top_k=1)
    if r is not None:
        rec.update(source="repaired" if consts else "engine", outputs=[r["run"](row) for row in test_in],
                   engine_text=r.get("text"))
    return rec


def estimate_cost(n_tasks, k=5, tokens_per_call=STUDY31_TOKENS_PER_CALL):
    """Tokens and a dollar range for a run: k calls per task at study 31's measured tokens per call."""
    tokens = n_tasks * k * tokens_per_call
    return {"tasks": n_tasks, "calls": n_tasks * k, "tokens": round(tokens),
            "usd_low": round(tokens * PRICE_LOW, 2), "usd_high": round(tokens * PRICE_HIGH, 2)}
