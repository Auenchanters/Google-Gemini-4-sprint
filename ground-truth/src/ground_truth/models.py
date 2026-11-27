"""Game domain models: the hidden case, the suspects and their emotional state.

These double as Gemini response schemas, so every field carries a description
that the model reads as an instruction.
"""

from typing import Literal, Self

from pydantic import BaseModel, Field, model_validator

METER_MIN = 0
METER_MAX = 100
SUSPECT_COUNT = 3

Tactic = Literal["good_cop", "bad_cop", "bluff", "silence"]


class TimelineEvent(BaseModel):
    """One moment of the crime night. Only the Case Architect sees all of them."""

    minute: int = Field(ge=0, description="Minutes after the timeline starts.")
    location: str = Field(min_length=1, description="Where it happened.")
    actors: list[str] = Field(
        min_length=1, description="Suspect ids or names of people taking part."
    )
    action: str = Field(min_length=1, description="What happened, in one sentence.")
    witnessed_by: list[str] = Field(default_factory=list, description="Suspect ids who saw it.")


class Suspect(BaseModel):
    """A person of interest, including what they hide."""

    suspect_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    role: str = Field(
        min_length=1, description="Relationship to the victim, e.g. business partner."
    )
    personality: str = Field(min_length=1, description="How they talk and react under pressure.")
    secret: str = Field(
        min_length=1, description="Something they hide that is unrelated to the murder."
    )
    alibi: str = Field(min_length=1, description="The story they will tell about where they were.")


class Case(BaseModel):
    """The ground truth for one game. Never sent to the browser."""

    title: str = Field(min_length=1)
    city: str = Field(
        min_length=1,
        description="A fictional rain-soaked noir city, not tied to any real country.",
    )
    setting: str = Field(
        min_length=1,
        description="The specific place, e.g. a tenement block or a startup office.",
    )
    victim: str = Field(min_length=1)
    culprit_id: str = Field(min_length=1, description="suspect_id of the person who did it.")
    suspects: list[Suspect] = Field(min_length=SUSPECT_COUNT, max_length=SUSPECT_COUNT)
    timeline: list[TimelineEvent] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_suspect_references(self) -> Self:
        """Ensure suspect ids are unique and culprit_id refers to one of the suspects."""
        ids = [s.suspect_id for s in self.suspects]
        if len(set(ids)) != len(ids):
            raise ValueError("suspect_id values must be unique")
        if self.culprit_id not in ids:
            raise ValueError(f"culprit_id {self.culprit_id!r} must match one of the suspects")
        return self


class Meters(BaseModel):
    """A suspect's hidden emotional state; it shapes every reply."""

    stress: int = Field(default=20, ge=METER_MIN, le=METER_MAX)
    trust: int = Field(default=50, ge=METER_MIN, le=METER_MAX)
    fear: int = Field(default=20, ge=METER_MIN, le=METER_MAX)
