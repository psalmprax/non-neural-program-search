"""Synthetic, deterministic tests for SCIENTIA-X hypothesis/experiment core."""
import json
import math
import sqlite3
from concurrent.futures import ThreadPoolExecutor

import pytest

from scientia_x import (
    DuplicateObservationError,
    EvidenceLedger,
    Experiment,
    Hypothesis,
    HypothesisArchive,
    InconsistentObservationError,
    LedgerConflictError,
    LedgerIntegrityError,
)


def hypotheses():
    return [
        Hypothesis("H_A", "Mechanism A predicts a positive response", 0.5,
                   {"source": "synthetic-fixture", "model": "A"}),
        Hypothesis("H_B", "Mechanism B predicts a negative response", 0.5,
                   {"source": "synthetic-fixture", "model": "B"}),
    ]


def experiment(name="test", *, pa=0.9, pb=0.2, cost=1.0):
    return Experiment(
        name, "Measure a response with a known noise model", cost,
        {"H_A": {"positive": pa, "negative": 1.0 - pa},
         "H_B": {"positive": pb, "negative": 1.0 - pb}},
        {"measurement_noise": "included in predictive likelihoods"},
    )


def test_noisy_likelihoods_produce_information_gain_and_expected_entropy():
    archive = HypothesisArchive(hypotheses())
    score = archive.score_experiments([experiment()])[0]
    p_positive = 0.55
    p_a_given_positive = 0.45 / 0.55
    p_a_given_negative = 0.05 / 0.45

    def binary_entropy(p):
        return -(p * math.log2(p) + (1.0 - p) * math.log2(1.0 - p))

    expected_entropy = (
        p_positive * binary_entropy(p_a_given_positive)
        + (1.0 - p_positive) * binary_entropy(p_a_given_negative)
    )
    expected = 1.0 - expected_entropy
    assert score.expected_information_gain_bits == pytest.approx(expected)
    assert score.expected_posterior_entropy_bits == pytest.approx(expected_entropy)
    assert score.information_per_cost == pytest.approx(expected)


def test_perfectly_discriminating_test_has_one_bit_of_information():
    archive = HypothesisArchive(hypotheses())
    exact = Experiment("perfect", "Deterministic discriminator", 1.0,
                       {"H_A": {"A": 1.0, "B": 0.0},
                        "H_B": {"A": 0.0, "B": 1.0}})
    score = archive.score_experiments([exact])[0]
    assert score.expected_information_gain_bits == pytest.approx(1.0)
    assert score.expected_posterior_entropy_bits == pytest.approx(0.0)


def test_experiment_selection_uses_information_per_cost_and_budget():
    archive = HypothesisArchive(hypotheses())
    weak_but_cheap = experiment("cheap", pa=0.65, pb=0.35, cost=0.2)
    strong_but_expensive = experiment("expensive", pa=0.99, pb=0.01, cost=20.0)
    scores = archive.score_experiments([strong_but_expensive, weak_but_cheap])
    assert scores[0].experiment_id == "cheap"
    chosen = archive.select_next_experiment([strong_but_expensive, weak_but_cheap], max_cost=1.0)
    assert chosen.experiment_id == "cheap"
    assert archive.ledger.events[-1].event_type == archive.SELECTION_EVENT


def test_experiment_selection_filters_minimum_gain_before_ranking():
    archive = HypothesisArchive(hypotheses())
    cheap = experiment("cheap", pa=0.65, pb=0.35, cost=0.2)
    expensive = experiment("expensive", pa=0.99, pb=0.01, cost=20.0)
    chosen = archive.select_next_experiment([cheap, expensive], min_information_gain_bits=0.1)
    assert chosen.experiment_id == "expensive"
    assert archive.select_next_experiment([cheap, expensive], max_cost=1.0,
                                          min_information_gain_bits=0.1) is None


def test_ties_are_resolved_by_experiment_id_not_input_order():
    archive = HypothesisArchive(hypotheses())
    a = experiment("a", pa=0.8, pb=0.2)
    b = experiment("b", pa=0.8, pb=0.2)
    assert archive.score_experiments([b, a])[0].experiment_id == "a"


def test_uninformative_experiments_are_not_selected():
    archive = HypothesisArchive(hypotheses())
    no_signal = Experiment("noise-only", "Same outcome distribution under both", 1.0,
                           {"H_A": {"yes": 0.5, "no": 0.5},
                            "H_B": {"yes": 0.5, "no": 0.5}})
    assert archive.score_experiments([no_signal])[0].expected_information_gain_bits == pytest.approx(0.0)
    assert archive.select_next_experiment([no_signal]) is None


def test_observation_updates_bayes_posterior_and_preserves_rivals():
    archive = HypothesisArchive(hypotheses())
    result = archive.observe(experiment(), "positive", observation_id="obs-001",
                            details={"instrument": "synthetic", "replicate": 1})
    assert result.outcome_probability == pytest.approx(0.55)
    assert result.probabilities["H_A"] == pytest.approx(0.45 / 0.55)
    assert result.probabilities["H_B"] == pytest.approx(0.10 / 0.55)
    assert set(archive.posterior) == {"H_A", "H_B"}
    assert sum(archive.posterior.values()) == pytest.approx(1.0)


def test_impossible_observation_is_rejected_without_mutating_archive_or_ledger():
    archive = HypothesisArchive(hypotheses())
    impossible = Experiment("impossible", "Outcome excluded by both models", 1.0,
                             {"H_A": {"x": 1.0, "y": 0.0},
                              "H_B": {"x": 1.0, "y": 0.0}})
    before = dict(archive.posterior)
    event_count = len(archive.ledger.events)
    with pytest.raises(InconsistentObservationError):
        archive.observe(impossible, "y", observation_id="impossible-obs")
    assert dict(archive.posterior) == before
    assert len(archive.ledger.events) == event_count


def test_duplicate_observation_id_cannot_be_counted_twice():
    archive = HypothesisArchive(hypotheses())
    archive.observe(experiment(), "positive", observation_id="once")
    after_first = dict(archive.posterior)
    with pytest.raises(DuplicateObservationError):
        archive.observe(experiment(), "positive", observation_id="once")
    assert dict(archive.posterior) == after_first


def test_sqlite_ledger_reopens_and_replays_posterior(tmp_path):
    path = tmp_path / "scientia-evidence.sqlite3"
    first_ledger = EvidenceLedger(path)
    first = HypothesisArchive(hypotheses(), ledger=first_ledger)
    first.observe(experiment(), "positive", observation_id="durable-1",
                  details={"run": "synthetic-test"})
    first_ledger.close()

    reopened = EvidenceLedger(path)
    restored = HypothesisArchive(hypotheses(), ledger=reopened)
    assert dict(restored.posterior) == pytest.approx(dict(first.posterior))
    assert reopened.verify() is True
    assert [event.sequence for event in reopened.events] == list(range(1, len(reopened.events) + 1))
    reopened.close()


def test_ledger_rejects_update_and_delete(tmp_path):
    path = tmp_path / "immutable.sqlite3"
    ledger = EvidenceLedger(path)
    ledger.append("fixture.created", {"answer": 42}, event_id="fixture-1")
    ledger.close()
    connection = sqlite3.connect(path)
    with pytest.raises(sqlite3.IntegrityError, match="immutable"):
        connection.execute("UPDATE scientia_events SET event_type='changed' WHERE sequence=1")
    with pytest.raises(sqlite3.IntegrityError, match="immutable"):
        connection.execute("DELETE FROM scientia_events WHERE sequence=1")
    connection.close()


def test_hash_chain_detects_privileged_tampering(tmp_path):
    path = tmp_path / "tamper.sqlite3"
    ledger = EvidenceLedger(path)
    ledger.append("fixture.created", {"answer": 42}, event_id="fixture-1")
    ledger.close()
    connection = sqlite3.connect(path)
    connection.execute("DROP TRIGGER scientia_events_no_update")
    connection.execute("UPDATE scientia_events SET payload_json=? WHERE sequence=1",
                       (json.dumps({"answer": 43}, separators=(",", ":")),))
    connection.commit()
    connection.close()
    with pytest.raises(LedgerIntegrityError, match="hash mismatch"):
        EvidenceLedger(path)


def test_ledger_event_ids_are_idempotent_only_for_identical_payloads():
    ledger = EvidenceLedger()
    first = ledger.append("fixture", {"x": 1}, event_id="same-id")
    same = ledger.append("fixture", {"x": 1}, event_id="same-id")
    assert first.event_hash == same.event_hash
    with pytest.raises(LedgerConflictError):
        ledger.append("fixture", {"x": 2}, event_id="same-id")
    assert len(ledger.events) == 1


def test_experiment_and_hypothesis_validation_fail_closed():
    with pytest.raises(ValueError):
        Hypothesis("", "missing ID", 0.5)
    with pytest.raises(ValueError):
        Hypothesis("h", "zero prior", 0.0)
    with pytest.raises(ValueError):
        Hypothesis("h", "non-finite provenance", 1.0, {"v": float("nan")})
    with pytest.raises(ValueError):
        Experiment("bad", "non-normalized", 1.0,
                   {"H_A": {"yes": 0.9, "no": 0.0}, "H_B": {"yes": 0.5, "no": 0.5}})
    with pytest.raises(ValueError):
        Experiment("bad", "missing outcome", 1.0,
                   {"H_A": {"yes": 1.0, "no": 0.0}, "H_B": {"yes": 1.0, "other": 0.0}})
    with pytest.raises(ValueError):
        Experiment("bad", "negative cost", -1.0,
                   {"H_A": {"yes": 1.0, "no": 0.0}, "H_B": {"yes": 1.0, "no": 0.0}})


def test_archive_requires_multiple_unique_hypotheses_and_matching_experiment_universe():
    with pytest.raises(ValueError, match="at least two"):
        HypothesisArchive([hypotheses()[0]])
    with pytest.raises(ValueError, match="unique"):
        HypothesisArchive([hypotheses()[0], hypotheses()[0]])
    archive = HypothesisArchive(hypotheses())
    wrong_universe = Experiment("wrong", "only a subset", 1.0,
                                {"H_A": {"yes": 1.0, "no": 0.0}})
    with pytest.raises(ValueError, match="exactly"):
        archive.score_experiments([wrong_universe])


def test_nested_likelihoods_and_metadata_are_immutable_to_callers():
    likelihoods = {"H_A": {"yes": 0.8, "no": 0.2}, "H_B": {"yes": 0.2, "no": 0.8}}
    item = Experiment("frozen", "copy and freeze maps", 1.0, likelihoods,
                      {"nested": {"label": "before"}})
    likelihoods["H_A"]["yes"] = 0.1
    assert item.likelihoods["H_A"]["yes"] == pytest.approx(0.8)
    with pytest.raises(TypeError):
        item.likelihoods["H_A"]["yes"] = 0.1
    with pytest.raises(TypeError):
        item.metadata["nested"]["label"] = "after"


def test_multiple_observations_replay_the_full_posterior_trajectory(tmp_path):
    path = tmp_path / "multi-observation.sqlite3"
    ledger = EvidenceLedger(path)
    archive = HypothesisArchive(hypotheses(), ledger=ledger)
    first = experiment("first", pa=0.9, pb=0.2)
    second = experiment("second", pa=0.8, pb=0.3)
    archive.observe(first, "positive", observation_id="obs-a")
    archive.observe(second, "negative", observation_id="obs-b")
    expected = dict(archive.posterior)
    ledger.close()

    reopened = EvidenceLedger(path)
    restored = HypothesisArchive(hypotheses(), ledger=reopened)
    assert dict(restored.posterior) == pytest.approx(expected)
    assert [event.event_type for event in reopened.events].count(
        HypothesisArchive.OBSERVATION_EVENT
    ) == 2
    reopened.close()


def test_concurrent_writers_preserve_a_contiguous_hash_chain(tmp_path):
    path = tmp_path / "concurrent.sqlite3"
    ledgers = [EvidenceLedger(path) for _ in range(8)]
    try:
        def write(index):
            ledger = ledgers[index % len(ledgers)]
            return ledger.append("fixture.concurrent", {"index": index},
                                 event_id=f"concurrent-{index}").sequence

        with ThreadPoolExecutor(max_workers=8) as pool:
            sequences = list(pool.map(write, range(40)))
        assert sorted(sequences) == list(range(1, 41))
        events = ledgers[0].events
        assert len(events) == 40
        assert events[0].previous_hash == "0" * 64
        assert all(left.event_hash == right.previous_hash
                   for left, right in zip(events, events[1:]))
        assert ledgers[0].verify() is True
    finally:
        for ledger in ledgers:
            ledger.close()


def test_stale_archives_cannot_append_observations_or_selections(tmp_path):
    path = tmp_path / "archives.sqlite3"
    ledgers = [EvidenceLedger(path), EvidenceLedger(path)]
    try:
        archives = [HypothesisArchive(hypotheses(), ledger=ledger) for ledger in ledgers]
        probe = experiment(pa=0.9, pb=0.1)

        def observe(index):
            try:
                archives[index].observe(probe, "positive", observation_id=f"obs-{index}")
                return True
            except LedgerConflictError:
                return False

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(observe, range(2)))
        assert sorted(results) == [False, True]
        stale = archives[results.index(False)]
        assert dict(stale.posterior) == pytest.approx({"H_A": 0.5, "H_B": 0.5})
        with pytest.raises(LedgerConflictError, match="stale"):
            stale.select_next_experiment([probe])

        restored = HypothesisArchive(hypotheses(), ledger=ledgers[0])
        assert restored.posterior["H_A"] == pytest.approx(0.9)
        restored.select_next_experiment([probe])
        restored.observe(probe, "positive", observation_id="retry")
        replayed = HypothesisArchive(hypotheses(), ledger=ledgers[1])
        assert replayed.posterior["H_A"] == pytest.approx(81 / 82)
    finally:
        for ledger in ledgers:
            ledger.close()


def test_hypothesis_lineage_records_transformations_and_replays(tmp_path):
    from scientia_x import HypothesisLineage

    path = tmp_path / "lineage.sqlite3"
    ledger = EvidenceLedger(path)
    archive = HypothesisArchive(hypotheses(), ledger=ledger)
    lineage = HypothesisLineage(archive)
    record = lineage.record_transformation(
        ["H_A"], "H_B", "canonicalize-and-substitute",
        {"expression": "x + x"}, {"expression": "2*x"},
        metadata={"domain": "synthetic", "step": 1},
        transformation_id="transform-1",
    )
    assert record.input_digest != record.output_digest
    assert record.event_hash
    assert lineage.ancestors("H_B") == ("H_A",)
    assert lineage.descendants("H_A") == ("H_B",)
    ledger.close()

    reopened = EvidenceLedger(path)
    restored = HypothesisArchive(hypotheses(), ledger=reopened)
    restored_lineage = HypothesisLineage(restored)
    assert restored_lineage.transformations == lineage.transformations
    assert restored_lineage.ancestors("H_B") == ("H_A",)
    reopened.close()


def test_hypothesis_lineage_rejects_cycles_and_unknown_hypotheses():
    from scientia_x import HypothesisLineage, LineageError

    archive = HypothesisArchive(hypotheses())
    lineage = HypothesisLineage(archive)
    lineage.record_transformation(
        ["H_A"], "H_B", "derive", {"x": 1}, {"x": 2},
        transformation_id="edge-a-b",
    )
    before = len(archive.ledger.events)
    with pytest.raises(LineageError, match="cycle"):
        lineage.record_transformation(
            ["H_B"], "H_A", "reverse-derive", {"x": 2}, {"x": 1},
            transformation_id="edge-b-a",
        )
    with pytest.raises(LineageError, match="unknown"):
        lineage.record_transformation(
            ["H_MISSING"], "H_A", "derive", {}, {},
            transformation_id="unknown-source",
        )
    assert len(archive.ledger.events) == before


def test_equivalence_claim_is_never_promoted_or_merged_by_a_proposer():
    from scientia_x import HypothesisLineage

    archive = HypothesisArchive(hypotheses())
    lineage = HypothesisLineage(archive)
    claim = lineage.record_equivalence_claim(
        "H_A", "H_B", "polynomial-normal-form",
        {"checker": "pending-independent-checker", "proof": ["x+x", "2*x"]},
        claim_id="claim-a-b",
    )
    assert claim.status == "UNVERIFIED"
    assert set(archive.posterior) == {"H_A", "H_B"}
    assert len(lineage.equivalence_claims) == 1
    assert lineage.equivalence_claims[0].certificate_digest == claim.certificate_digest


def test_lineage_instances_reject_stale_transformation_writes(tmp_path):
    from scientia_x import HypothesisLineage

    path = tmp_path / "lineage-stale.sqlite3"
    ledgers = [EvidenceLedger(path), EvidenceLedger(path)]
    try:
        archives = [HypothesisArchive(hypotheses(), ledger=ledger) for ledger in ledgers]
        lineages = [HypothesisLineage(archive) for archive in archives]
        lineages[0].record_transformation(
            ["H_A"], "H_B", "derive", {"v": 1}, {"v": 2},
            transformation_id="first",
        )
        with pytest.raises(LedgerConflictError, match="stale"):
            lineages[1].record_transformation(
                ["H_A"], "H_B", "derive", {"v": 1}, {"v": 3},
                transformation_id="stale",
            )
        refreshed = HypothesisLineage(
            HypothesisArchive(hypotheses(), ledger=ledgers[1])
        )
        assert len(refreshed.transformations) == 1
    finally:
        for ledger in ledgers:
            ledger.close()


def test_lineage_records_deeply_freeze_nested_provenance():
    from scientia_x import HypothesisLineage

    archive = HypothesisArchive(hypotheses())
    lineage = HypothesisLineage(archive)
    record = lineage.record_transformation(
        ["H_A"], "H_B", "rewrite", {"x": 1}, {"x": 2},
        metadata={"nested": {"step": 1}}, transformation_id="immutable-transform",
    )
    with pytest.raises(TypeError):
        record.metadata["nested"]["step"] = 2

    claim = lineage.record_equivalence_claim(
        "H_A", "H_B", "normal-form",
        {"proof": ["x+x", "2*x"]}, claim_id="immutable-claim",
    )
    with pytest.raises(TypeError):
        claim.certificate["proof"][0] = "changed"


def test_lineage_replays_immutable_event_payload_containers(tmp_path):
    from scientia_x import HypothesisLineage

    path = tmp_path / "lineage-frozen-payload.sqlite3"
    ledger = EvidenceLedger(path)
    archive = HypothesisArchive(hypotheses(), ledger=ledger)
    lineage = HypothesisLineage(archive)
    lineage.record_transformation(
        ["H_A"], "H_B", "rewrite", {"nested": [1, 2]}, {"nested": [2, 1]},
        metadata={"nested": {"source": "fixture"}}, transformation_id="frozen-event",
    )
    lineage.record_equivalence_claim(
        "H_A", "H_B", "independent-check-pending",
        {"steps": [{"kind": "identity", "verified": False}]},
        claim_id="frozen-certificate",
    )
    ledger.close()

    reopened = EvidenceLedger(path)
    restored = HypothesisLineage(HypothesisArchive(hypotheses(), ledger=reopened))
    assert len(restored.transformations) == 1
    assert len(restored.equivalence_claims) == 1
    assert restored.equivalence_claims[0].status == "UNVERIFIED"
    reopened.close()


def test_wildcard_ledger_expectation_rejects_interleaved_event_types():
    ledger = EvidenceLedger()
    try:
        first = ledger.append("scientia_x.model_observation", {"n": 1})
        ledger.append("scientia_x.external_proposal", {"candidate": "x"})
        with pytest.raises(LedgerConflictError, match="stale"):
            ledger.append(
                "scientia_x.model_observation",
                {"n": 2},
                expected_latest=("*", first.event_hash),
            )
        latest_hash = ledger.events[-1].event_hash
        accepted = ledger.append(
            "scientia_x.model_observation",
            {"n": 2},
            expected_latest=("*", latest_hash),
        )
        assert accepted.sequence == 3
    finally:
        ledger.close()
