"""Phase 5 step 4: news categorisation.

The categories are the ones the brief names. A headline that matches nothing
must land in "other" with low confidence rather than being forced into the
nearest category.
"""

from app.news.classify import (
    CATEGORIES,
    CATEGORY_LABELS,
    classify,
    classify_many,
    score_categories,
)


def category_of(text: str) -> str:
    return classify(text).category


# --------------------------------------------------------------------------- #
# Vocabulary
# --------------------------------------------------------------------------- #
def test_every_category_the_brief_lists_exists():
    for expected in (
        "earnings", "revenue_profit", "orders_contracts", "expansion", "ma",
        "fundraising", "debt", "management", "promoter", "regulatory", "legal",
        "governance", "product", "sector", "macro", "other",
    ):
        assert expected in CATEGORIES


def test_every_category_has_a_human_label():
    for category in CATEGORIES:
        assert CATEGORY_LABELS[category]


# --------------------------------------------------------------------------- #
# Classification
# --------------------------------------------------------------------------- #
def test_results_headlines_are_earnings_or_profit_updates():
    assert category_of("TestCo Q2 results: net profit rises 18% to Rs 450 crore") in {
        "earnings",
        "revenue_profit",
    }


def test_an_order_win_is_an_order_not_an_earnings_item():
    assert category_of("TestCo bags Rs 1,200 crore order from NHAI") == "orders_contracts"


def test_an_acquisition_is_classified_as_ma():
    assert category_of("TestCo to acquire rival firm in an all-cash deal") == "ma"


def test_a_qip_is_fundraising():
    assert category_of("TestCo board approves raising Rs 2,000 crore via QIP") == "fundraising"


def test_a_debt_repayment_is_a_debt_item():
    assert category_of("TestCo repays Rs 500 crore of debt ahead of schedule") == "debt"


def test_a_ceo_change_is_a_management_item():
    assert category_of("TestCo appoints new chief executive officer") == "management"


def test_a_promoter_stake_sale_is_a_promoter_item():
    assert category_of("TestCo promoters sell 2% stake in a block deal") == "promoter"


def test_a_regulator_notice_is_regulatory():
    assert category_of("SEBI issues show-cause notice to TestCo over disclosure lapses") == "regulatory"


def test_a_court_ruling_is_a_legal_item():
    assert category_of("Delhi High Court quashes tax demand against TestCo") == "legal"


def test_a_new_plant_is_expansion():
    assert category_of("TestCo to set up a new plant in Gujarat") == "expansion"


def test_a_launch_is_a_product_item():
    assert category_of("TestCo launches a new electric scooter platform") == "product"


def test_a_rate_decision_is_macro():
    assert category_of("RBI keeps the repo rate unchanged at 6.5%") == "macro"


def test_industry_wide_news_is_sector_news():
    assert category_of("Cement sector volumes expected to grow 8% this fiscal") == "sector"


# --------------------------------------------------------------------------- #
# Refusals and confidence
# --------------------------------------------------------------------------- #
def test_an_unmatched_headline_falls_to_other_with_low_confidence():
    result = classify("Something entirely unrelated about the weather")
    assert result.category == "other"
    assert result.confidence == "low"
    assert result.score == 0.0


def test_empty_text_does_not_raise():
    assert classify("").category == "other"


def test_a_classification_names_the_words_that_decided_it():
    result = classify("TestCo bags Rs 1,200 crore order from NHAI")
    assert result.matched, "the matched phrases are the audit trail"
    assert result.detail


def test_a_close_second_category_is_reported_as_the_runner_up():
    result = classify("SEBI issues show-cause notice to TestCo over disclosure lapses")
    assert result.runner_up is not None
    assert result.runner_up_score > 0


def test_score_categories_returns_a_score_per_matched_category():
    scores = score_categories("TestCo bags Rs 1,200 crore order from NHAI")
    assert scores["orders_contracts"][0] > 0
    assert scores["orders_contracts"][1], "matched phrases must travel with the score"


def test_classify_many_preserves_order():
    results = classify_many(
        [
            "TestCo appoints new chief executive officer",
            "TestCo bags Rs 1,200 crore order from NHAI",
        ]
    )
    assert [r.category for r in results] == ["management", "orders_contracts"]
