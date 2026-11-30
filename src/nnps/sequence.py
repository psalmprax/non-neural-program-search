"""Long-context prediction of symbol streams without hidden layers (study 18).

    m = SequenceModel(plan_sequence(Config(), "text")).fit(train)      # int array, -1 between documents; or str / bytes / list
    bits = m.bits(test)                                                # per symbol, everything learned is frozen
    p = m.next_dist()                                                  # distribution of the next symbol after what was scored

The predictor is the context mixer of ctxmix.c: count tables for the last 1-10 symbols, for words and lines, counts kept
inside the current document, two match models, one logistic regression that mixes them. Where it applies and where not:

  text    program text, logs, any stream that repeats itself inside a document: study 18, L1-L3 passed (1.08 bits per
          character against 1.62 for the best n-gram and 1.61 for a small recurrent net; 80% against 69% next-character
          accuracy). Weights per tree node were added after the registered test (exploratory: 1.06).
  tokens  streams of composite tokens (high part << low_bits | low part), e.g. payments = category x amount band:
          the mixer beat the n-gram only by 0.02 bits and LOST to a small recurrent net by 0.08 (L2 failed). Side
          contexts (tokctx.py: which categories recently, in any order; position in the stream) recover half of that.
          With Config(neural_allowed=True) the recurrent net is used instead.
"""
import numpy as np

TEXT = dict(nbits=8, orders=10, text=True, local_orders=(1, 2, 3, 4, 5, 6), local_text=(0, 1, 7), match=(4, 10), limit_g=255, limit_l=30,
            lr=0.02, opt="adagrad", apm=True, node_mixer=True)
TOKENS = dict(orders=5, local_orders=(0, 1, 2), match=(2, 4), limit_g=1023, limit_l=255, lr=0.05, opt="adagrad", apm=True)
SIDE = ("cat1", "cat2", "cat3", "cat4", "set8", "set32", "ever", "last", "rate16")


def plan_sequence(cfg, kind="text", low_bits=None):
    """What the system uses for a stream of this kind, with the reasons (the same idea as config.plan)."""
    if kind not in ("text", "tokens"):
        raise ValueError(f"unknown kind of stream {kind}")
    if kind == "text":
        return {"kind": kind, "model": "context-mixer", "low_bits": None, "reasons": [
            "program text or another stream that repeats itself inside a document: context mixer (study 18, L1-L3 passed: "
            "1.08 bits per character against 1.62 for the best n-gram and 1.61 for a small recurrent net)"]}
    if cfg.neural_allowed:
        return {"kind": kind, "model": "gru", "low_bits": low_bits, "reasons": [
            "token stream, neural part allowed: small recurrent net (study 18, L2 failed for the mixer: 2.78 bits per payment "
            "token against 2.86, and 2.82 with side contexts)"]}
    R = ["token stream, no neural part: context mixer (study 18: 0.02 bits better than the n-gram, 0.08 worse than a small recurrent net)"]
    if low_bits:
        R.append("composite tokens: side contexts on the high part and the position in the stream (study 18, L4b passed: +0.04 bits)")
    return {"kind": kind, "model": "context-mixer+side" if low_bits else "context-mixer", "low_bits": low_bits, "reasons": R}


def as_stream(x):
    """str, bytes, an int array (with -1 at boundaries) or a list of those -> one int32 array, a boundary before every part."""
    if isinstance(x, (list, tuple)) and x and isinstance(x[0], (str, bytes, bytearray, np.ndarray, list, tuple)):
        return np.concatenate([as_stream(p) for p in x])
    if isinstance(x, str):
        x = x.encode("utf-8", "replace")
    if isinstance(x, (bytes, bytearray)):
        x = np.frombuffer(bytes(x), dtype=np.uint8)
    x = np.asarray(x, dtype=np.int32)
    return x if len(x) and x[0] < 0 else np.concatenate([[-1], x]).astype(np.int32)


class SequenceModel:
    def __init__(self, plan, nbits=8, log=lambda m: None, gru_seconds=600):
        self.plan, self.nbits, self.log, self.gru_seconds = plan, nbits, log, gru_seconds
        self.m = None

    # -- side information for composite tokens
    def _side(self, S):
        if self.plan["model"] != "context-mixer+side":
            return None, None
        import tokctx
        seen = np.arange(len(S)) - np.maximum.accumulate(np.where(S < 0, np.arange(len(S)), -1)) - 1
        if self.m is None:                                      # fixed on the training stream
            self.major = int(np.bincount(S[S >= 0] >> self.plan["low_bits"]).argmax())
            self.cap = int(np.percentile(seen[S >= 0], 95))
            self.K = int((S[S >= 0] >> self.plan["low_bits"]).max()) + 1   # categories: the same keys on every stream
        aux = tokctx.side_contexts(S, self.plan["low_bits"], self.major, list(SIDE), cap=self.cap, K=self.K)
        return aux, np.stack([seen / 100.0, np.log1p(np.maximum(seen, 0)) / 5.0], 1)

    def fit(self, train):
        S = as_stream(train)
        if self.plan["model"] == "gru":
            import gru_char as G
            cut = np.flatnonzero(S < 0)
            k = cut[max(1, int(len(cut) * 0.9))] if len(cut) > 10 else int(len(S) * 0.9)     # the last tenth of the streams validates
            self.V = 1 << self.nbits
            self.P, self.info = G.train(S[:k], S[k:], self.V, H=64 if self.V <= 256 else 128, E=16, T=128, B=64, lr=3e-3,
                                        budget_s=self.gru_seconds, log=self.log)
            return self
        import ctxmix as CX
        if self.plan["kind"] == "text":
            self.m_cfg = dict(TEXT, nbits=self.nbits)
            delayed = True                                      # new documents at test time: train the mixer for that
        else:
            self.m_cfg = dict(TOKENS, nbits=self.nbits)
            delayed = False
            if self.plan["model"] == "context-mixer+side":
                self.m_cfg.update(n_aux=len(SIDE), n_feat=2, node_mixer=True)
        aux, feat = self._side(S)
        self.m = CX.ContextMixer(**self.m_cfg)
        self.train_bits = self.m.fit(S, aux=aux, feat=feat, delayed=delayed) / np.log(2)
        return self

    def bits(self, stream, learn=False):
        """Bits for every symbol of the stream (0 at boundaries). learn=True: keep learning while predicting."""
        S = as_stream(stream)
        if self.plan["model"] == "gru":
            import gru_char as G
            return G.score(self.P, S, self.V)[0] / np.log(2)
        aux, feat = self._side(S)
        return self.m.score(S, aux=aux, feat=feat, learn=learn) / np.log(2)

    def next_dist(self):
        """Distribution of the next symbol after everything scored so far (context mixer without side contexts only)."""
        assert self.plan["model"] == "context-mixer", "next_dist needs the plain context mixer"
        return self.m.next_dist()

    def generate(self, n, temperature=1.0, seed=1):
        assert self.plan["model"] == "context-mixer", "generation needs the plain context mixer"
        return self.m.generate(n, temperature, seed)
