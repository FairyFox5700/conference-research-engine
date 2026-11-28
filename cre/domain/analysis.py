from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

TopicCategory = Literal[
    "established", "growing", "emerging", "underrepresented", "saturated", "declining"
]


class TopicHistory(BaseModel):
    topic_id: str
    counts_by_year: dict[int, int]
    total_sessions_by_year: dict[int, int]
    current_relevance_bp: int = Field(ge=0, le=10_000)


class TopicClassification(BaseModel):
    topic_id: str
    category: TopicCategory
    explanation: str
    latest_history_share_bp: int
    current_relevance_bp: int


def _latest_share_bp(history: TopicHistory) -> int:
    if not history.total_sessions_by_year:
        return 0
    year = max(history.total_sessions_by_year)
    total = history.total_sessions_by_year.get(year, 0)
    if total <= 0:
        return 0
    return min(10_000, history.counts_by_year.get(year, 0) * 10_000 // total)


def classify_topic(history: TopicHistory) -> TopicClassification:
    years = sorted(history.total_sessions_by_year)
    counts = [history.counts_by_year.get(year, 0) for year in years]
    latest = counts[-1] if counts else 0
    previous = counts[-2] if len(counts) > 1 else 0
    appearances = sum(count > 0 for count in counts)
    share = _latest_share_bp(history)
    current = history.current_relevance_bp

    if appearances == 0 and current >= 5_000:
        category: TopicCategory = "underrepresented"
        reason = "No verified historical sessions, despite strong current relevance."
    elif latest < previous and current < 4_000:
        category = "declining"
        reason = "Historical session frequency and current relevance are both decreasing."
    elif share >= 3_000 and current <= share:
        category = "saturated"
        reason = "Recent programme coverage is already high relative to current relevance."
    elif latest > previous and current >= 5_000:
        category = "growing"
        reason = "Recent programme frequency increased and current relevance remains strong."
    elif appearances == 1 and current >= 5_000:
        category = "emerging"
        reason = "The topic is new to the programme and has strong current relevance."
    else:
        category = "established"
        reason = (
            "The topic has recurring historical coverage without a decisive directional signal."
        )

    return TopicClassification(
        topic_id=history.topic_id,
        category=category,
        explanation=reason,
        latest_history_share_bp=share,
        current_relevance_bp=current,
    )


def gap_score_bp(history: TopicHistory) -> int:
    share = _latest_share_bp(history)
    return history.current_relevance_bp * (10_000 - share) // 10_000


class RecommendationDimensions(BaseModel):
    conference_relevance_bp: int = Field(ge=0, le=10_000)
    current_industry_relevance_bp: int = Field(ge=0, le=10_000)
    originality_bp: int = Field(ge=0, le=10_000)
    technical_depth_bp: int = Field(ge=0, le=10_000)
    audience_value_bp: int = Field(ge=0, le=10_000)
    user_expertise_fit_bp: int = Field(ge=0, le=10_000)


class ScoredRecommendation(BaseModel):
    rec_id: str
    topic_id: str
    score_bp: int = Field(ge=0, le=10_000)
    score_breakdown_bp: dict[str, int]
    dimensions: RecommendationDimensions


_WEIGHTS = {
    "conference_relevance": 25,
    "current_industry_relevance": 20,
    "originality": 20,
    "technical_depth": 15,
    "audience_value": 10,
    "user_expertise_fit": 10,
}


def score_recommendation(
    rec_id: str, topic_id: str, dimensions: RecommendationDimensions
) -> ScoredRecommendation:
    values = {
        "conference_relevance": dimensions.conference_relevance_bp,
        "current_industry_relevance": dimensions.current_industry_relevance_bp,
        "originality": dimensions.originality_bp,
        "technical_depth": dimensions.technical_depth_bp,
        "audience_value": dimensions.audience_value_bp,
        "user_expertise_fit": dimensions.user_expertise_fit_bp,
    }
    breakdown = {name: values[name] * weight // 100 for name, weight in _WEIGHTS.items()}
    return ScoredRecommendation(
        rec_id=rec_id,
        topic_id=topic_id,
        score_bp=sum(breakdown.values()),
        score_breakdown_bp=breakdown,
        dimensions=dimensions,
    )


def rank_recommendations(
    recommendations: list[ScoredRecommendation],
) -> list[ScoredRecommendation]:
    return sorted(recommendations, key=lambda item: (-item.score_bp, item.topic_id, item.rec_id))
