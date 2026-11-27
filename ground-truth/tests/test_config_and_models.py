from pathlib import Path

import pytest
from pydantic import ValidationError

from ground_truth.config import DEFAULT_MODEL, DEFAULT_STORE_BACKEND, load_settings
from ground_truth.models import Case, Meters, Suspect, TimelineEvent


def test_settings_default_to_one_model_memory_store_and_no_key() -> None:
    settings = load_settings({})
    assert settings.gemini_api_key is None
    assert settings.model == DEFAULT_MODEL == "gemini-4-neon"
    assert settings.store_backend == DEFAULT_STORE_BACKEND == "memory"
    assert load_settings({"GT_STORE": "auto"}).store_backend == "memory"
    assert load_settings({"GT_STORE": "firestore"}).store_backend == "firestore"


def test_deploy_script_keeps_cpu_unthrottled_for_background_director() -> None:
    deploy_ps1 = Path(__file__).resolve().parents[1] / "scripts" / "deploy.ps1"
    content = deploy_ps1.read_text(encoding="utf-8")
    assert "--no-cpu-throttling" in content
    assert "GT_STORE=$Store" in content


def test_settings_treat_blank_env_values_as_defaults() -> None:
    settings = load_settings({"GEMINI_API_KEY": "   ", "GT_MODEL": "  "})
    assert settings.gemini_api_key is None
    assert settings.model == DEFAULT_MODEL


def test_settings_read_env_and_hide_key() -> None:
    settings = load_settings({"GEMINI_API_KEY": "fake-key-123", "GT_MODEL": "a"})
    assert settings.gemini_api_key is not None
    assert settings.gemini_api_key.get_secret_value() == "fake-key-123"
    assert "fake-key-123" not in repr(settings)
    assert settings.model == "a"


def make_suspect(suspect_id: str) -> Suspect:
    return Suspect(
        suspect_id=suspect_id,
        name=f"Suspect {suspect_id}",
        role="neighbour",
        personality="nervous",
        secret="owes money",
        alibi="was at the all-night diner",
    )


def make_case(suspect_count: int) -> Case:
    return Case(
        title="Death in the tenement",
        city="Port Ashford",
        setting="Harbour Street tenement",
        victim="Mr Vale",
        culprit_id="s1",
        suspects=[make_suspect(f"s{i}") for i in range(suspect_count)],
        timeline=[TimelineEvent(minute=0, location="stairwell", actors=["s1"], action="argues")],
    )


def test_case_requires_exactly_three_suspects() -> None:
    assert len(make_case(3).suspects) == 3
    with pytest.raises(ValidationError):
        make_case(2)


def test_case_rejects_unknown_culprit_id() -> None:
    with pytest.raises(ValidationError, match="culprit_id"):
        Case(
            title="Death in the tenement",
            city="Port Ashford",
            setting="Harbour Street tenement",
            victim="Mr Vale",
            culprit_id="s99",
            suspects=[make_suspect(f"s{i}") for i in range(3)],
            timeline=[
                TimelineEvent(minute=0, location="stairwell", actors=["s1"], action="argues")
            ],
        )


def test_case_rejects_duplicate_suspect_ids() -> None:
    with pytest.raises(ValidationError, match="unique"):
        Case(
            title="Death in the tenement",
            city="Port Ashford",
            setting="Harbour Street tenement",
            victim="Mr Vale",
            culprit_id="s0",
            suspects=[make_suspect("s0"), make_suspect("s0"), make_suspect("s1")],
            timeline=[
                TimelineEvent(minute=0, location="stairwell", actors=["s0"], action="argues")
            ],
        )


def test_case_rejects_empty_required_strings_and_actors() -> None:
    with pytest.raises(ValidationError):
        Case(
            title="",
            city="Port Ashford",
            setting="Harbour Street tenement",
            victim="Mr Vale",
            culprit_id="s0",
            suspects=[make_suspect(f"s{i}") for i in range(3)],
            timeline=[
                TimelineEvent(minute=0, location="stairwell", actors=["s0"], action="argues")
            ],
        )
    with pytest.raises(ValidationError):
        TimelineEvent(minute=0, location="stairwell", actors=[], action="argues")


def test_case_rejects_non_chronological_timeline_and_duplicate_evidence() -> None:
    from ground_truth.models import EvidenceItem

    with pytest.raises(ValidationError, match="chronological"):
        Case(
            title="T",
            city="Port Ashford",
            setting="Harbour",
            victim="Mr Vale",
            culprit_id="s0",
            suspects=[make_suspect(f"s{i}") for i in range(3)],
            timeline=[
                TimelineEvent(minute=30, location="hall", actors=["s0"], action="flees"),
                TimelineEvent(minute=10, location="hall", actors=["s0"], action="arrives"),
            ],
        )
    with pytest.raises(ValidationError, match="evidence_id"):
        Case(
            title="T",
            city="Port Ashford",
            setting="Harbour",
            victim="Mr Vale",
            culprit_id="s0",
            suspects=[make_suspect(f"s{i}") for i in range(3)],
            timeline=[TimelineEvent(minute=0, location="hall", actors=["s0"], action="arrives")],
            evidence=[
                EvidenceItem(evidence_id="ev1", title="A", description="Desc A"),
                EvidenceItem(evidence_id="ev1", title="B", description="Desc B"),
            ],
        )


@pytest.mark.parametrize("value", [-1, 101])
def test_meters_stay_within_bounds(value: int) -> None:
    with pytest.raises(ValidationError):
        Meters(stress=value)
