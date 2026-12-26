"""Model output contracts (docs/07). The JSON schema constrains the model; Pydantic enforces the bounds."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class _Output(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class InvestigatorVerdict(_Output):
    verdict: Literal["benign", "suspicious", "confirmed_threat"]
    confidence: float = Field(ge=0, le=1)
    rationale: str = Field(max_length=4000)
    cited_evidence_ids: list[str] = Field(max_length=100)
    recommended_next_action: str = Field(max_length=500)


class SkepticReview(_Output):
    verdict: Literal["concur", "challenge"]
    blind_spots: list[str] = Field(max_length=20)
    injection_assessment: Literal["clean", "suspected", "unknown"]
    adjusted_risk_score: int = Field(ge=0, le=100)
    rationale: str = Field(max_length=4000)


def _schema(**properties) -> dict:
    return {"type": "object", "properties": properties, "required": list(properties), "additionalProperties": False}


_TEXT = {"type": "string"}
_TEXTS = {"type": "array", "items": _TEXT}

INVESTIGATOR_SCHEMA = _schema(
    verdict={"type": "string", "enum": ["benign", "suspicious", "confirmed_threat"]},
    confidence={"type": "number"}, rationale=_TEXT, cited_evidence_ids=_TEXTS, recommended_next_action=_TEXT)

SKEPTIC_SCHEMA = _schema(
    verdict={"type": "string", "enum": ["concur", "challenge"]}, blind_spots=_TEXTS,
    injection_assessment={"type": "string", "enum": ["clean", "suspected", "unknown"]},
    adjusted_risk_score={"type": "integer"}, rationale=_TEXT)
