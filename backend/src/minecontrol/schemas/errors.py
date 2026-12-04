"""Single error format returned by every endpoint."""

from pydantic import BaseModel, Field


class ErrorDetail(BaseModel):
    """One invalid field of a request (validation errors only)."""

    location: list[str | int] = Field(examples=[["body", "name"]])
    message: str
    type: str


class ErrorBody(BaseModel):
    code: str = Field(description="Stable, machine-readable identifier", examples=["not_found"])
    message: str = Field(description="Human-readable explanation")
    details: list[ErrorDetail] = Field(default_factory=list)


class ErrorResponse(BaseModel):
    error: ErrorBody
