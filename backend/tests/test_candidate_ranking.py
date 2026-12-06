"""Phase 6 section 13: multi-stock comparison and ranking."""

from app.decision.ranking import (
    COMPARISON_ROWS,
    RECOMMENDABLE,
    RankedCandidate,
    compare_candidates,
)


def candidate(symbol, **kw):
    base = dict(
        decision="CANDIDATE", opportunity_score=60.0, risk_reward=2.0,
        critic_verdict="CAUTION", setup="Pullback", setup_status="TRIGGERED",
        setup_quality="high", affordable=True, shares_affordable=10,
    )
    base.update(kw)
    return RankedCandidate(symbol=symbol, **base)


def test_a_stronger_decision_class_outranks_a_higher_score():
    # The headline requirement: not a sort by one number.
    weak_but_high_scoring = candidate(
        "A.NS", decision="REJECTED", opportunity_score=92.0, risk_reward=6.0,
        critic_verdict="FAIL", blocking_reasons=["Critic: imminent event"],
    )
    strong = candidate("B.NS", decision="STRONG_CANDIDATE", opportunity_score=68.0,
                       critic_verdict="PASS")
    result = compare_candidates([weak_but_high_scoring, strong])
    assert [c.symbol for c in result.ranked] == ["B.NS", "A.NS"]
    assert result.recommendation == "B.NS"


def test_ranks_are_assigned_in_order():
    result = compare_candidates([candidate("A.NS"), candidate("B.NS", opportunity_score=70.0)])
    assert [c.rank for c in result.ranked] == [1, 2]
    assert result.ranked[0].symbol == "B.NS"


def test_the_critic_verdict_breaks_a_tie_before_the_score_does():
    passing = candidate("A.NS", critic_verdict="PASS", opportunity_score=60.0)
    cautioned = candidate("B.NS", critic_verdict="CAUTION", opportunity_score=60.0)
    result = compare_candidates([cautioned, passing])
    assert result.ranked[0].symbol == "A.NS"


def test_every_candidate_explains_its_position():
    result = compare_candidates([candidate("A.NS"), candidate("B.NS", opportunity_score=75.0)])
    for item in result.ranked:
        assert item.why
    assert "Ranks above" in result.ranked[0].why


def test_the_explanation_names_the_dimension_it_won_on():
    result = compare_candidates([
        candidate("A.NS", opportunity_score=50.0, risk_reward=1.6),
        candidate("B.NS", opportunity_score=75.0, risk_reward=3.2),
    ])
    assert "opportunity evidence" in result.ranked[0].why or "ratio" in result.ranked[0].why


def test_only_candidate_and_strong_candidate_can_be_recommended():
    assert set(RECOMMENDABLE) == {"STRONG_CANDIDATE", "CANDIDATE"}


def test_all_weak_candidates_produce_no_trade():
    result = compare_candidates([
        candidate("A.NS", decision="NO_TRADE"),
        candidate("B.NS", decision="REJECTED"),
        candidate("C.NS", decision="WATCHLIST"),
    ])
    assert result.no_trade is True
    assert result.recommendation is None
    assert "NO TRADE" in result.recommendation_reason
    assert "least bad" in result.recommendation_reason


def test_a_runner_up_is_named_when_there_is_one():
    result = compare_candidates([
        candidate("A.NS", decision="STRONG_CANDIDATE", critic_verdict="PASS"),
        candidate("B.NS", decision="CANDIDATE"),
    ])
    assert result.recommendation == "A.NS"
    assert result.runner_up == "B.NS"


def test_a_single_recommendable_candidate_has_no_runner_up():
    result = compare_candidates([
        candidate("A.NS", decision="CANDIDATE"),
        candidate("B.NS", decision="REJECTED"),
    ])
    assert result.runner_up is None
    assert "No other candidate" in result.recommendation_reason


def test_a_symbol_that_failed_is_reported_rather_than_dropped():
    result = compare_candidates([
        candidate("A.NS"),
        RankedCandidate(symbol="B.NS", error="provider returned no rows"),
    ])
    assert result.errors["B.NS"] == "provider returned no rows"
    assert "B.NS" in result.symbols
    assert all(c.rank is not None for c in result.ranked)


def test_comparison_rows_cover_every_declared_dimension():
    result = compare_candidates([candidate("A.NS"), candidate("B.NS")])
    assert [r["key"] for r in result.rows] == [key for key, *_ in COMPARISON_ROWS]
    for row in result.rows:
        assert set(row["values"]) == {"A.NS", "B.NS"}


def test_an_unaffordable_candidate_is_marked_and_explained():
    result = compare_candidates([
        candidate("A.NS", affordable=False, shares_affordable=0),
        candidate("B.NS"),
    ])
    unaffordable = next(c for c in result.ranked if c.symbol == "A.NS")
    assert "Not affordable" in unaffordable.why


def test_conflicting_signals_appear_in_the_explanation():
    result = compare_candidates([
        candidate("A.NS", conflicts=["Rising price on unconvincing volume"]),
    ])
    assert "Conflicting signals" in result.ranked[0].why


def test_the_disclaimer_refuses_to_call_the_winner_a_good_trade():
    result = compare_candidates([candidate("A.NS")])
    assert "not the same as being a good trade" in result.disclaimer


def test_comparing_nothing_is_no_trade_not_an_error():
    result = compare_candidates([])
    assert result.candidates == []
    assert result.no_trade is True
    assert result.recommendation is None
