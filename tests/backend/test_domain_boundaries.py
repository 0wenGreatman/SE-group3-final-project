"""Verify back-end rules against the same boundary cases as domain-boundaries.test.js."""

from datetime import datetime
import json
from pathlib import Path

import pytest

from app import domain

CASES = json.loads((Path(__file__).parents[1] / "fixtures/domain-boundaries.json").read_text(encoding="utf-8"))


def verify_fields(call, fields):
    if fields:
        with pytest.raises(domain.Problem) as error:
            call()
        assert error.value.status == 422
        assert sorted(error.value.fields) == fields
        return error.value.fields
    return call()


@pytest.mark.parametrize("name,changes,fields", CASES["registrations"])
def test_ut05_registration(name, changes, fields, monkeypatch):
    password = "Synthetic QA fixture password!"
    monkeypatch.setattr(domain, "now", lambda: datetime.fromisoformat(CASES["registrationClock"]))
    values = dict(name=" 測試會員 ", nickname="𠮷" * changes.get("nicknameCodePoints", 2),
                  email="qa@example.com", birthday="2000-01-01", password=password, confirmPassword=password, gender="OTHER")
    values.update({key: value for key, value in changes.items() if key != "nicknameCodePoints"})
    result = verify_fields(lambda: domain.registration_values(domain.RegistrationInput(**values)), fields)
    if not fields:
        assert result["real_name"] == "測試會員"
        assert result["birth_date"].isoformat() == values["birthday"]
    elif "birthday" in fields:
        assert "年滿 18 歲" in result["birthday"]


@pytest.mark.parametrize("name,publish,changes,fields", CASES["publication"])
def test_ut05_publication(name, publish, changes, fields):
    values = {**(CASES["event"] if publish else {}), **changes}
    result = verify_fields(
        lambda: domain.event_values(domain.EventInput(**values), publish,
                                    {"CAT-001", "CAT-002", "CAT-003", "CAT-004"}), fields,
    )
    if not fields:
        assert result[0]["title"] == values["title"].strip()
    elif "regEndAt" in fields:
        assert "至少 90 分鐘" in result["regEndAt"]


@pytest.mark.parametrize("name,at,status,closed_early,expected", CASES["phases"])
def test_ut06_event_phase(name, at, status, closed_early, expected):
    timestamps = {db: datetime.fromisoformat(CASES["event"][ui]) for db, ui in
                  (("start_at", "startAt"), ("end_at", "endAt"),
                   ("registration_start_at", "regStartAt"), ("registration_end_at", "regEndAt"))}
    instant = datetime.fromisoformat(at)
    event = dict(**timestamps, status=status, registration_closed_early_at=instant if closed_early else None,
                 published_at=timestamps["registration_start_at"])
    assert domain.event_status(event, at=instant) == expected


@pytest.mark.parametrize("name,rating,length,fields", CASES["reviews"])
def test_ut08_share_boundaries(name, rating, length, fields):
    values = domain.ShareInput(rating=rating, text="𠮷" * length)
    verify_fields(lambda: domain.share_values(values), fields)
