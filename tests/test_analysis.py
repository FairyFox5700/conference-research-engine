from cre.domain.analysis import (
    RecommendationDimensions,
    TopicHistory,
    classify_topic,
    gap_score_bp,
    rank_recommendations,
    score_recommendation,
)


def test_topic_classification_distinguishes_growth_gaps_and_decline() -> None:
    growing = TopicHistory(
        topic_id="agents.reliability",
        counts_by_year={2024: 1, 2025: 2, 2026: 5},
        total_sessions_by_year={2024: 20, 2025: 20, 2026: 20},
        current_relevance_bp=9000,
    )
    missing = TopicHistory(
        topic_id="agents.identity",
        counts_by_year={2024: 0, 2025: 0, 2026: 0},
        total_sessions_by_year={2024: 20, 2025: 20, 2026: 20},
        current_relevance_bp=8500,
    )
    declining = TopicHistory(
        topic_id="prompt.basics",
        counts_by_year={2024: 6, 2025: 3, 2026: 1},
        total_sessions_by_year={2024: 20, 2025: 20, 2026: 20},
        current_relevance_bp=1500,
    )

    assert classify_topic(growing).category == "growing"
    assert classify_topic(missing).category == "underrepresented"
    assert classify_topic(declining).category == "declining"
    assert gap_score_bp(missing) > gap_score_bp(growing)


def test_recommendation_scoring_uses_requested_weights_and_stable_tiebreaks() -> None:
    dimensions = RecommendationDimensions(
        conference_relevance_bp=9000,
        current_industry_relevance_bp=8000,
        originality_bp=7000,
        technical_depth_bp=6000,
        audience_value_bp=5000,
        user_expertise_fit_bp=4000,
    )
    scored = score_recommendation("rec_b", "agents.reliability", dimensions)
    assert scored.score_bp == 7050
    assert scored.score_breakdown_bp == {
        "conference_relevance": 2250,
        "current_industry_relevance": 1600,
        "originality": 1400,
        "technical_depth": 900,
        "audience_value": 500,
        "user_expertise_fit": 400,
    }

    same_score_a = score_recommendation("rec_a", "agents.identity", dimensions)
    assert [item.rec_id for item in rank_recommendations([scored, same_score_a])] == [
        "rec_a",
        "rec_b",
    ]
