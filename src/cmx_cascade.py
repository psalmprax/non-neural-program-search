"""Three additions to the context mixer (cmx.c) and demos of each on generated streams.

  1. Cached 56-bit `aux` mapper: a raw merchant or log-template string is mapped once to a class id and cached, in
     the lower 56 bits that cmx.c keeps of `aux`.
  2. Gated scoring (`mode=0` read-only, `cmx_score_gated`): every event is scored read-only first; an event above
     the alert threshold is not learned by the entity's state, so a repeated anomaly cannot train itself in.
     The price, not measured here: a real change of habit above the threshold is never learned either.
  3. A base model mixed in (`cmx_score_base`, `cmx_next_dist`): any distribution over the V symbols is carried down
     the mixer's binary tree as one more input of the mixer.

What the demos do and do not show (docs/check_28761d7.md, section 5):
  - In `make_synthetic_log_streams` every anomaly is a symbol from 200 up and every normal symbol is below 200.
    Flagging a symbol the entity never produced in training finds all of them with no false alarm
    (`set_lookup_baseline`, reported beside the mixer); the mixer does worse than that lookup, and worse again with
    the aux mapper. The streams test that the code runs, not that the mixer detects anomalies well.
  - `compute_reduction_x` is one divided by the share of events flagged.
  - The poisoning demo repeats one unseen symbol; the same lookup flags every repeat.
  - `make_multi_entity_drift_streams` draws each symbol from a mixture of a linear model of the features and an
    entity habit, so "base model + mixer beats either" holds by construction. On BankSim, real payments, the base
    model added nothing: 2.8802 against 2.8792 bits per token (results/validate_banksim.json).
"""
import hashlib
import json
import os
import random
import re
import sys
import time

import numpy as np
from sklearn.linear_model import LogisticRegression

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import cmx  # noqa: E402

AUX_MASK_56 = (1 << 56) - 1


def pack_aux_56(semantic_id, bucket_id=0):
    """Pack (semantic_id, bucket_id) strictly into the lower 56 bits preserved by cmx.c's `(uint64_t)aux << 8`."""
    low = int(semantic_id) & ((1 << 40) - 1)
    hi = int(bucket_id) & ((1 << 16) - 1)
    return int(((hi << 40) | low) & AUX_MASK_56)


class CachedSemanticAuxMapper:
    """Computes semantic class IDs ONCE per unique raw merchant/log template and caches them for O(1) runtime lookup."""

    def __init__(self, tagger=None):
        self._tagger = tagger or self._default_tagger
        self._cache = {}
        self.tagger_calls = 0
        self.lookups = 0

    @staticmethod
    def normalize_template(raw):
        """Lightweight Drain-style pre-normalizer masking variable numbers/hex before semantic cache lookup."""
        norm = re.sub(r"\b[0-9a-fA-F]{8,}\b", "<HEX>", str(raw).lower())
        return re.sub(r"\d+", "<N>", norm).strip()

    @staticmethod
    def _default_tagger(norm_template):
        return int.from_bytes(hashlib.blake2b(norm_template.encode("utf-8"), digest_size=5).digest(), "little")

    def map_one(self, template, bucket_id=0):
        self.lookups += 1
        key = self.normalize_template(template)
        if key not in self._cache:
            self.tagger_calls += 1
            self._cache[key] = int(self._tagger(key))
        return pack_aux_56(self._cache[key], bucket_id=bucket_id)

    def map_batch(self, templates, buckets=None):
        if buckets is None:
            return np.array([self.map_one(t) for t in templates], dtype=np.int64)
        return np.array([self.map_one(t, b) for t, b in zip(templates, buckets)], dtype=np.int64)

    @property
    def cache_hit_rate(self):
        return 1.0 - (self.tagger_calls / max(1, self.lookups))


class StreamingAnomalyCascade:
    """Inline cmx.c entity surprise gate + async triage on the top `alert_frac` surprise tail.

    Uses read-only-first gated scoring (`score_gated`) by default so flagged anomalies never poison
    per-entity local tables or history buffers.
    """

    def __init__(self, nbits=8, hbits=16, lbits=7, alert_frac=0.001, aux_mapper=None, triage_fn=None):
        self.model = cmx.CMX(nbits=nbits, hbits=hbits, lbits=lbits, limit_g=255, limit_l=60, lr=6)
        self.nbits = nbits
        self.alert_frac = float(alert_frac)
        self.aux_mapper = aux_mapper or CachedSemanticAuxMapper()
        self.triage_fn = triage_fn or self._default_triage
        self.entities = {}
        self.threshold = float("inf")

    @staticmethod
    def _default_triage(alert):
        return {
            "entity": alert["entity"],
            "index": alert["index"],
            "bits": round(float(alert["bits"]), 3),
            "verdict": "escalate" if alert["bits"] >= alert["threshold"] else "benign",
        }

    def fit(self, streams_by_entity, use_aux=True):
        """Train shared cmx.c model + per-entity states on normal historical traffic (mode 7) and calibrate threshold."""
        steady_bits = []
        t0 = time.perf_counter()
        n_events = 0
        for ent_id, (syms, templates) in streams_by_entity.items():
            e = self.entities.get(ent_id) or self.model.entity()
            aux = self.aux_mapper.map_batch(templates) if (use_aux and templates is not None) else None
            bits, e = self.model.score(e, syms, aux=aux, mode=7)
            self.entities[ent_id] = e
            warmup = min(16, len(bits) // 4)
            steady_bits.append(bits[warmup:] if len(bits) > warmup else bits)
            n_events += len(syms)
        dt = time.perf_counter() - t0
        flat = np.concatenate(steady_bits) if steady_bits else np.zeros(1)
        self.threshold = float(np.quantile(flat, max(0.0, min(1.0, 1.0 - self.alert_frac))))
        return {
            "train_events": n_events,
            "train_sec": round(dt, 4),
            "train_tok_per_sec": round(n_events / max(dt, 1e-6), 1),
            "threshold_bits": round(self.threshold, 4),
            "entity_bytes": self.model.esize,
            "model_bytes": len(self.model.to_bytes()),
            "aux_unique_cached": self.aux_mapper.tagger_calls,
        }

    def score_and_triage(self, streams_by_entity, use_aux=True, gate_updates=True):
        """Frozen shared model: score every event in microseconds, escalate ONLY top tail to triage_fn.

        When gate_updates=True (default), uses cmx_score_gated so events with bits >= threshold are
        NOT committed into entity local tables or history (blocking slow-drift state poisoning).
        """
        t0 = time.perf_counter()
        per_entity_bits = {}
        alerts = []
        n_events = 0
        n_quarantined = 0
        for ent_id, (syms, templates) in streams_by_entity.items():
            e = self.entities.get(ent_id) or self.model.entity()
            aux = self.aux_mapper.map_batch(templates) if (use_aux and templates is not None) else None
            if gate_updates:
                bits, e, committed = self.model.score_gated(e, syms, aux=aux, mode=4, max_bits=self.threshold)
                n_quarantined += int((~committed).sum())
            else:
                bits, e = self.model.score(e, syms, aux=aux, mode=4)
            self.entities[ent_id] = e
            per_entity_bits[ent_id] = bits
            n_events += len(syms)
            flagged = np.flatnonzero(bits >= self.threshold)
            for idx in flagged:
                alerts.append({
                    "entity": ent_id,
                    "index": int(idx),
                    "symbol": int(syms[idx]),
                    "template": templates[idx] if templates is not None else "",
                    "bits": float(bits[idx]),
                    "threshold": self.threshold,
                })
        hot_dt = time.perf_counter() - t0

        t1 = time.perf_counter()
        triaged = [self.triage_fn(a) for a in alerts]
        triage_dt = time.perf_counter() - t1

        esc_rate = len(alerts) / max(1, n_events)
        return {
            "events": n_events,
            "hot_sec": round(hot_dt, 4),
            "hot_tok_per_sec": round(n_events / max(hot_dt, 1e-6), 1),
            "alerts": len(alerts),
            "quarantined": n_quarantined,
            "escalation_rate": round(esc_rate, 6),
            "compute_reduction_x": round(1.0 / max(esc_rate, 1e-9), 1),
            "triage_sec": round(triage_dt, 4),
            "mean_bits": round(float(np.concatenate(list(per_entity_bits.values())).mean()), 4) if per_entity_bits else 0.0,
            "aux_cache_hit_rate": round(self.aux_mapper.cache_hit_rate, 4),
            "per_entity_bits": per_entity_bits,
            "triaged": triaged,
        }


def make_synthetic_log_streams(n_entities=80, train_len=250, test_len=250, anomaly_rate=0.002, seed=42):
    """Multi-entity structured log/transaction streams where each entity follows template-conditioned habits
    and rare anomalies violate the template->symbol correspondence."""
    rng = random.Random(seed)
    templates_pool = [
        ("AUTH_OK user={u} ip=10.0.1.{ip}", 0),
        ("READ_DB table=orders rows={ip}", 1),
        ("PAYMENT_CARD merch=grocery_{ip} amt=24", 2),
        ("PAYMENT_CARD merch=coffee_{ip} amt=5", 3),
        ("SYNC_HEARTBEAT node={u} ms={ip}", 4),
        ("EXPORT_REPORT dept=fin_{ip}", 5),
    ]
    train_streams, test_streams, test_labels = {}, {}, {}
    for e in range(n_entities):
        fav = rng.sample(range(len(templates_pool)), 3)
        sym_map = {t_idx: (t_idx * 31 + (e % 7) * 5 + k) % 200 for k, t_idx in enumerate(fav)}
        tr_s, tr_t = [], []
        for step in range(train_len):
            t_idx = fav[step % 3] if rng.random() < 0.85 else rng.choice(fav)
            raw = templates_pool[t_idx][0].format(u=e, ip=rng.randint(1, 250))
            tr_s.append(sym_map[t_idx])
            tr_t.append(raw)
        train_streams[e] = (tr_s, tr_t)

        te_s, te_t, te_y = [], [], []
        for step in range(test_len):
            is_anom = rng.random() < anomaly_rate
            if is_anom:
                raw = f"ADMIN_ESCALATE_EXFIL user={e} bytes={rng.randint(10000, 99999)}"
                sym = (200 + rng.randrange(55)) % 256
                te_s.append(sym)
                te_t.append(raw)
                te_y.append(1)
            else:
                t_idx = fav[step % 3] if rng.random() < 0.85 else rng.choice(fav)
                raw = templates_pool[t_idx][0].format(u=e, ip=rng.randint(1, 250))
                te_s.append(sym_map[t_idx])
                te_t.append(raw)
                te_y.append(0)
        test_streams[e] = (te_s, te_t)
        test_labels[e] = np.array(te_y, dtype=int)
    return train_streams, test_streams, test_labels


def benchmark_poisoning_resistance(n_entities=20, train_len=250, burst_len=25, tail_normal=40, seed=11):
    """Slow-drift anomaly poisoning attack test:
    After normal training, an attacker repeatedly sends the SAME anomalous symbol `burst_len` times
    per entity (trying to train the entity's local table into treating the attack as normal), followed by
    normal events. Compares ungated mode=4 vs anomaly-safe gated read-only scoring (`score_gated`)."""
    train_s, _, _ = make_synthetic_log_streams(n_entities=n_entities, train_len=train_len, test_len=10, anomaly_rate=0.0, seed=seed)

    global_syms = sorted({s for tr_s, _ in train_s.values() for s in tr_s})
    attack_streams = {}
    attack_labels = {}
    for e, (tr_s, tr_t) in train_s.items():
        used_syms = set(tr_s)
        # Pick a valid global symbol never seen by this entity, maximizing Hamming distance from its habits
        other_syms = [s for s in global_syms if s not in used_syms]
        atk_sym = max(other_syms, key=lambda s: min(bin(s ^ u).count("1") for u in used_syms))
        atk_tpl = f"ADMIN_EXFIL_BACKDOOR user={e} seq=999"
        syms, tpls, y = [], [], []
        # 20 normal prefix events
        for k in range(20):
            syms.append(tr_s[k])
            tpls.append(tr_t[k])
            y.append(0)
        # Sustained slow-drift poisoning attack: repeat exact same anomaly `burst_len` times
        for _ in range(burst_len):
            syms.append(atk_sym)
            tpls.append(atk_tpl)
            y.append(1)
        # Normal recovery events after attack
        for k in range(tail_normal):
            idx = (20 + k) % len(tr_s)
            syms.append(tr_s[idx])
            tpls.append(tr_t[idx])
            y.append(0)
        attack_streams[e] = (syms, tpls)
        attack_labels[e] = np.array(y, dtype=int)

    out = {}
    for gate in (False, True):
        cas = StreamingAnomalyCascade(nbits=8, hbits=15, lbits=7, alert_frac=0.005)
        cas.fit(train_s, use_aux=True)
        pre_entities = dict(cas.entities)
        res = cas.score_and_triage(attack_streams, use_aux=True, gate_updates=gate)
        late_attack_hits, late_attack_total = 0, 0
        all_attack_hits, all_attack_total = 0, 0
        post_normal_bits = []
        first_atk_bits, last_atk_bits = [], []
        for e in sorted(attack_streams):
            b = res["per_entity_bits"][e]
            y = attack_labels[e]
            atk_idx = np.flatnonzero(y == 1)
            first_atk_bits.append(float(b[atk_idx[0]]))
            last_atk_bits.append(float(b[atk_idx[-1]]))
            all_attack_hits += int((b[atk_idx] >= cas.threshold).sum())
            all_attack_total += len(atk_idx)
            late_idx = atk_idx[5:]
            late_attack_hits += int((b[late_idx] >= cas.threshold).sum())
            late_attack_total += len(late_idx)
            post_normal_bits.extend(b[atk_idx[-1] + 1:].tolist())
        # Verify strict read-only preservation on pure-attack segment when gated
        ro_preserved = True
        if gate:
            e0 = pre_entities[0]
            atk_only_s = [attack_streams[0][0][20]] * 10
            atk_only_t = [attack_streams[0][1][20]] * 10
            aux_only = cas.aux_mapper.map_batch(atk_only_t)
            _, e_after, comm = cas.model.score_gated(e0, atk_only_s, aux=aux_only, mode=4, max_bits=cas.threshold)
            ro_preserved = (e_after == e0) and (not comm.any())
        if gate:                                          # the lookup of benchmark_cascade on the same attack
            hits = sum(int(sum(sy not in set(train_s[e][0]) for sy, lab in zip(attack_streams[e][0], attack_labels[e]) if lab))
                       for e in attack_streams)
            out["set_lookup_baseline"] = {"attack_recall_all": round(hits / max(1, sum(int(v.sum()) for v in attack_labels.values())), 4)}
        tag = "gated_readonly" if gate else "ungated_mode4"
        out[tag] = {
            "threshold_bits": round(cas.threshold, 4),
            "attack_recall_all": round(all_attack_hits / max(1, all_attack_total), 4),
            "attack_recall_late_5_to_25": round(late_attack_hits / max(1, late_attack_total), 4),
            "mean_first_attack_bits": round(float(np.mean(first_atk_bits)), 4),
            "mean_last_attack_bits": round(float(np.mean(last_atk_bits)), 4),
            "post_attack_normal_mean_bits": round(float(np.mean(post_normal_bits)), 4),
            "quarantined_events": res["quarantined"],
            "entity_state_unpoisoned_on_attack": ro_preserved if gate else False,
        }
    return out


# ------------------------------------------- Tree-Marginalized Base-Probability Residual Mixing Benchmark
def make_multi_entity_drift_streams(n_train_entities=40, n_cold_entities=15, train_len=180, test_len=180,
                                    nbits=6, seed=17):
    """Realistic multi-entity stream with contextual features X_t -> V=2^nbits symbols:
      - Global feature-driven distribution P_global(s | x_t) learnable by a real global base model (LogisticRegression)
      - Per-entity idiosyncratic habits (2-3 preferred symbols + local transition cycle)
      - Mid-stream regime drift in the test period: existing entities shift local preferences while the global
        base model stays frozen; plus cold-start entities unseen in training test cold-start inheritance of P_base.
    """
    rng = np.random.default_rng(seed)
    V = 1 << nbits
    n_feat = 12
    # Global linear weights mapping continuous contextual features x_t -> V symbol logits
    W_global = rng.normal(0.0, 1.35, size=(n_feat, V))

    def softmax(z):
        z = z - z.max()
        e = np.exp(z)
        return e / e.sum()

    def gen_entity(ent_id, length, drift_shift=False):
        # Entity-specific base habit and transition preference
        ent_rng = np.random.default_rng(seed * 1009 + ent_id * 37 + (5000 if drift_shift else 0))
        fav = ent_rng.choice(V, size=3, replace=False)
        next_map = {int(fav[i]): int(fav[(i + 1) % 3]) for i in range(3)}
        X = ent_rng.normal(0.0, 1.0, size=(length, n_feat)).astype(np.float64)
        syms = np.zeros(length, dtype=np.int32)
        aux = np.zeros(length, dtype=np.int64)
        prev = -1
        for t in range(length):
            # Contextual regime bucket (coarse discrete aux)
            regime = int(X[t, 0] > 0) + 2 * int(X[t, 1] > 0) + 4 * int(X[t, 2] > 0)
            aux[t] = pack_aux_56(regime)
            # Global contextual distribution
            p_glob = softmax(X[t] @ W_global)
            # Combine global context (strong on feature signal) + entity local Markov habit (stronger after drift!)
            habit_w = 0.62 if drift_shift else 0.42
            p = (1.0 - habit_w) * p_glob
            if prev in next_map:
                p[next_map[prev]] += habit_w * 0.75
                p[fav[0]] += habit_w * 0.15
                p[fav[1]] += habit_w * 0.10
            else:
                for k_f in fav:
                    p[k_f] += habit_w / len(fav)
            p = p / p.sum()
            s = int(ent_rng.choice(V, p=p))
            syms[t] = s
            prev = s
        return X, syms, aux

    train_data = {}
    test_drift_data = {}
    for e in range(n_train_entities):
        train_data[e] = gen_entity(e, train_len, drift_shift=False)
        # Same entity drifts to a new local habit in the test period!
        test_drift_data[e] = gen_entity(e, test_len, drift_shift=True)

    cold_data = {}
    for e in range(n_train_entities, n_train_entities + n_cold_entities):
        cold_data[e] = gen_entity(e, test_len, drift_shift=False)

    return V, train_data, test_drift_data, cold_data


def benchmark_residual_base_mixing(nbits=6, seed=17):
    """Compare Standalone Base Model (trained LogisticRegression P_base) vs Standalone CMX vs Residual CMX
    (cmx.c with tree-marginalized P_base) on multi-entity drift streams and cold-start entities."""
    V, train_data, test_drift_data, cold_data = make_multi_entity_drift_streams(
        n_train_entities=40, n_cold_entities=15, train_len=160, test_len=160, nbits=nbits, seed=seed
    )
    # 1. Fit real standalone base model strictly on period-0 training features -> V-way P_base(s | x_t)
    X_tr = np.vstack([train_data[e][0] for e in sorted(train_data)])
    y_tr = np.concatenate([train_data[e][1] for e in sorted(train_data)])
    clf = LogisticRegression(C=1.0, max_iter=300)
    clf.fit(X_tr, y_tr)
    cls_idx = clf.classes_

    def predict_base_probs(X):
        raw = clf.predict_proba(X)
        full = np.full((len(X), V), 1e-6, dtype=np.float64)
        full[:, cls_idx] += raw
        full /= full.sum(axis=1, keepdims=True)
        return full

    # 2. Train standalone CMX (no base_p) and Residual CMX (tree-marginalized base_p) on period 0 (mode=7)
    m_plain = cmx.CMX(nbits=nbits, hbits=15, lbits=7, limit_g=255, limit_l=32, lr=6)
    m_resid = cmx.CMX(nbits=nbits, hbits=15, lbits=7, limit_g=255, limit_l=32, lr=6)
    ents_plain, ents_resid = {}, {}
    for e in sorted(train_data):
        X, syms, aux = train_data[e]
        bp = predict_base_probs(X)
        _, ep = m_plain.score(m_plain.entity(), syms, aux=aux, mode=7)
        _, er = m_resid.score(m_resid.entity(), syms, aux=aux, mode=7, base_p=bp)
        ents_plain[e] = ep
        ents_resid[e] = er

    # 3. Evaluate frozen shared models (mode=4) on drifted entities AND brand-new cold-start entities
    def eval_split(split_data, existing_plain, existing_resid):
        base_bits, plain_bits, resid_bits = [], [], []
        base_top1, resid_top1 = 0, 0
        cold_step0_base, cold_step0_plain, cold_step0_resid = [], [], []
        total = 0
        for e in sorted(split_data):
            X, syms, aux = split_data[e]
            bp = predict_base_probs(X)
            b_base = -np.log2(np.clip(bp[np.arange(len(syms)), syms], 1e-12, 1.0))
            ep = existing_plain.get(e) or m_plain.entity()
            er = existing_resid.get(e) or m_resid.entity()

            # Check next_dist top-1 accuracy on first 20 steps of each entity (read-only before commit)
            er_step = er
            for t in range(min(20, len(syms))):
                dist = m_resid.next_dist(er_step, aux=int(aux[t]), base_p=bp[t])
                resid_top1 += int(int(np.argmax(dist)) == int(syms[t]))
                base_top1 += int(int(np.argmax(bp[t])) == int(syms[t]))
                total += 1
                _, er_step = m_resid.score(er_step, [int(syms[t])], aux=[int(aux[t])], mode=4, base_p=bp[t:t + 1])

            b_plain, _ = m_plain.score(ep, syms, aux=aux, mode=4)
            b_resid, _ = m_resid.score(er, syms, aux=aux, mode=4, base_p=bp)
            base_bits.append(b_base)
            plain_bits.append(b_plain)
            resid_bits.append(b_resid)
            cold_step0_base.append(float(b_base[0]))
            cold_step0_plain.append(float(b_plain[0]))
            cold_step0_resid.append(float(b_resid[0]))
        return {
            "standalone_base_bits": round(float(np.concatenate(base_bits).mean()), 4),
            "standalone_cmx_bits": round(float(np.concatenate(plain_bits).mean()), 4),
            "residual_cmx_bits": round(float(np.concatenate(resid_bits).mean()), 4),
            "step0_base_bits": round(float(np.mean(cold_step0_base)), 4),
            "step0_cmx_bits": round(float(np.mean(cold_step0_plain)), 4),
            "step0_residual_bits": round(float(np.mean(cold_step0_resid)), 4),
            "base_top1_acc": round(base_top1 / max(1, total), 4),
            "residual_cmx_top1_acc": round(resid_top1 / max(1, total), 4),
        }

    drift_res = eval_split(test_drift_data, ents_plain, ents_resid)
    cold_res = eval_split(cold_data, {}, {})
    return {
        "vocab_size": V,
        "drift_entities": drift_res,
        "cold_start_entities": cold_res,
    }


def benchmark_cascade():
    train_s, test_s, labels = make_synthetic_log_streams(n_entities=100, train_len=300, test_len=300, anomaly_rate=0.002, seed=42)
    y_all = np.concatenate([labels[e] for e in sorted(labels)])
    out = {}
    for use_aux in (False, True):
        cas = StreamingAnomalyCascade(nbits=8, hbits=15, lbits=7, alert_frac=0.003)
        tr_info = cas.fit(train_s, use_aux=use_aux)
        te_info = cas.score_and_triage(test_s, use_aux=use_aux, gate_updates=True)
        scores = np.concatenate([te_info["per_entity_bits"][e] for e in sorted(labels)])
        preds = (scores >= cas.threshold).astype(int)
        tp = int(((preds == 1) & (y_all == 1)).sum())
        fp = int(((preds == 1) & (y_all == 0)).sum())
        fn = int(((preds == 0) & (y_all == 1)).sum())
        prec = tp / max(1, tp + fp)
        rec = tp / max(1, tp + fn)
        f1 = 2 * tp / max(1, 2 * tp + fp + fn)
        tag = "with_semantic_aux" if use_aux else "no_aux"
        out[tag] = {
            **tr_info,
            "test_events": te_info["events"],
            "test_mean_bits": te_info["mean_bits"],
            "hot_tok_per_sec": te_info["hot_tok_per_sec"],
            "alerts_escalated": te_info["alerts"],
            "quarantined_events": te_info["quarantined"],
            "escalation_rate": te_info["escalation_rate"],
            "compute_reduction_x": te_info["compute_reduction_x"],
            "aux_cache_hit_rate": te_info["aux_cache_hit_rate"],
            "anomaly_precision": round(prec, 4),
            "anomaly_recall": round(rec, 4),
            "anomaly_f1": round(f1, 4),
        }
    # the baseline these streams need: flag a symbol the entity never produced in training (no model, no state to poison)
    tp = fp = fn = 0
    for e in sorted(labels):
        seen = set(train_s[e][0])
        pred = np.array([sy not in seen for sy in test_s[e][0]])
        yy = labels[e] == 1
        tp += int((pred & yy).sum())
        fp += int((pred & ~yy).sum())
        fn += int((~pred & yy).sum())
    out["set_lookup_baseline"] = {
        "rule": "flag a symbol the entity never produced in training",
        "anomaly_precision": round(tp / max(1, tp + fp), 4),
        "anomaly_recall": round(tp / max(1, tp + fn), 4),
        "anomaly_f1": round(2 * tp / max(1, 2 * tp + fp + fn), 4),
        "alerts": tp + fp,
    }
    out["poisoning_resistance"] = benchmark_poisoning_resistance()
    out["residual_base_mixing"] = benchmark_residual_base_mixing()
    return out


if __name__ == "__main__":
    res = benchmark_cascade()
    out_path = os.path.join(HERE, "..", "results", "cmx_cascade_bench.json")
    json.dump(res, open(out_path, "w"), indent=1)
    print(json.dumps(res, indent=1))
