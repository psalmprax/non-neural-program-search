"""Shared entry point for tested program-search domains and scientific adapters."""
from .config import Config, Situation, plan


class System:
    def __init__(self, config=None, log=print):
        self.config, self.log = config or Config(), log

    def plan(self, situation):
        return plan(self.config, situation)

    def self_improve(self, pool=None, pool_seed=10, n=1000, regime="idiom", has_training_data=True):
        """The self-improvement loop on the chain language. Starts from nothing: round 0 by matching
        (or blind search), then learns only from its own solutions."""
        from . import chain
        p = self.plan(Situation("chain", has_training_data=has_training_data, n_ops=chain.NPRIM))
        self.log(p.explain())
        pool = pool if pool is not None else chain.pool_for(pool_seed, n, regime)
        return chain.ChainLoop(p, eps=self.config.eps, log=self.log).run(pool, pool_seed)

    def solve_deepcoder(self, seed=3, n_train=30000, budget=10000, has_training_data=True, n_val=2000, test=None):
        """Trains the guide on the DeepCoder-style language for this seed and solves its 300 test tasks (or `test`).

        budget: candidates per task, or an nnps.search.SearchBudget (candidates, work, CPU or wall time, memory).
        With Config(state_model="hand" or "generated") a state model is trained on the search's own traces first and
        the search runs through nnps.search.LineSearchEngine (Phase 1 of docs/implementation_and_validation_spec.md)."""
        from .domains import DeepCoderDomain
        p = self.plan(Situation("deepcoder", has_training_data=has_training_data, n_ops=38))
        self.log(p.explain())
        return DeepCoderDomain(p, seed, n_train, log=self.log, n_val=n_val, test=test).run(budget)

    def solve_manyops(self, seed=3, K=200, cold=True, budget=1000, has_training_data=True):
        """The many-operations language with K operations; cold: a fifth of them have no training data."""
        from .domains import ManyOpsDomain
        d = ManyOpsDomain(None, seed, K, cold, log=self.log)
        d.plan = self.plan(Situation("manyops", has_training_data=has_training_data, unseen_ops=d.unseen, n_ops=K))
        self.log(d.plan.explain())
        return d.run(budget)

    def sequence_model(self, kind="text", nbits=8, low_bits=None, gru_seconds=600):
        """A long-context predictor for a symbol stream (study 18). kind "text": characters of program text, logs and the
        like; "tokens": composite tokens, low_bits = width of the low part (e.g. 2 for category x amount quartile)."""
        from .sequence import SequenceModel, plan_sequence
        p = plan_sequence(self.config, kind, low_bits)
        self.log(f"stream of {kind}: {p['model']}\n" + "\n".join(f"  - {r}" for r in p["reasons"]))
        return SequenceModel(p, nbits=nbits, log=self.log, gru_seconds=gru_seconds)


    def scientific_search(self, adapter, problem, *, budget=None,
                          proposal_space_complete=False):
        """Run an evidence-first search through a domain-specific science adapter.

        The adapter owns the field's semantics, data provenance, independent
        adjudicator, frozen forward test, and replication protocol.
        """
        from scientific_search import run_scientific_search
        result = run_scientific_search(
            adapter, problem, budget=budget,
            proposal_space_complete=proposal_space_complete,
        )
        self.log(f"scientific domain {result['domain']}: {result['decision']}")
        return result
