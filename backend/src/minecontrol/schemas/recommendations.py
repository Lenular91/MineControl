from pydantic import BaseModel, Field

from minecontrol.services.recommendations import (
    Reason,
    Recommendation,
    RecommendationCode,
    Target,
)


class RecommendationResponse(BaseModel):
    code: RecommendationCode
    reason: Reason
    target: Target = Field(
        description="server: send changes to PATCH /servers/{id}; "
        "properties: to PUT /servers/{id}/properties"
    )
    changes: dict[str, int | str] = Field(description="What applying it sends, as is")
    current: dict[str, int | str] = Field(description="The values it would replace")

    @classmethod
    def build(cls, recommendation: Recommendation) -> "RecommendationResponse":
        return cls(
            code=recommendation.code,
            reason=recommendation.reason,
            target=recommendation.target,
            changes=dict(recommendation.changes),
            current=dict(recommendation.current),
        )


class RecommendationsResponse(BaseModel):
    """Settings worth changing; none is applied without the user (ADR 0021)."""

    server_id: str
    lagging: bool = Field(description="The last run lagged, or the last TPS measure was low")
    items: list[RecommendationResponse]
