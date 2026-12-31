"""Usage rules: never invent a value, and stop at the right limits."""

import io
import json
import sys
from datetime import datetime

import pytest
import statusline
import usage

NOW = 1_800_000_000.0


def data(five=None, week=None, saved=NOW, five_reset=NOW + 3600):
    return {
        "saved_at": saved,
        "five_hour": {"used_percentage": five, "resets_at": five_reset},
        "seven_day": {"used_percentage": week, "resets_at": NOW + 86400},
    }


@pytest.mark.parametrize(
    ("five", "week", "code"),
    [
        (0, 0, 0),
        (79.9, 10, 0),
        (80, 10, 10),
        (89.9, 10, 10),
        (90, 10, 20),
        (50, 99, 0),
        (50, 100, 30),
        (None, 10, 40),
    ],
)
def test_limits(five, week, code):
    assert usage.decide(data(five, week), NOW)[0] == code


def test_old_missing_or_reset_values_are_unknown():
    assert usage.decide(None, NOW)[0] == 40
    assert usage.decide(data(10, 10, saved=NOW - 601), NOW)[0] == 40
    assert usage.decide(data(95, 10, five_reset=NOW - 1), NOW)[0] == 40


@pytest.mark.parametrize("value", [NOW + 60, (NOW + 60) * 1000])
def test_wakes_two_minutes_after_the_reset(value):
    assert usage.wake_time(data(95, five_reset=value), NOW) == NOW + 180


def test_reads_iso_times():
    assert usage.reset_time("2027-01-15T08:00:00Z") == NOW


@pytest.mark.parametrize("missing", [None, {"five_hour": None}, data(95, five_reset=None)])
def test_fallback_is_the_next_2_52(missing):
    evening = datetime(2026, 12, 30, 22, 0).timestamp()
    assert datetime.fromtimestamp(usage.wake_time(missing, evening)) == datetime(2026, 12, 31, 2, 52)
    night = datetime(2026, 12, 31, 1, 0).timestamp()
    assert datetime.fromtimestamp(usage.wake_time(missing, night)) == datetime(2026, 12, 31, 2, 52)


@pytest.mark.parametrize(
    "text", ["", "not json", "[]", "{}", '{"rate_limits": null}', '{"rate_limits": {"five_hour": 5}}']
)
def test_status_line_survives_missing_values(text, tmp_path, monkeypatch, capsys):
    target = tmp_path / "usage.json"
    target.write_text("old")
    monkeypatch.setattr(statusline.save, "__defaults__", (target,))
    monkeypatch.setattr(sys, "stdin", io.StringIO(text))
    statusline.main()
    assert capsys.readouterr().out == "Montara | usage: 5h ? | week ?\n"
    assert target.read_text() == "old"


def test_status_line_saves_real_values(tmp_path):
    limits = statusline.read_limits({"rate_limits": {"five_hour": {"used_percentage": 42.5, "resets_at": 7}}})
    assert statusline.save(limits, tmp_path / "u.json")
    saved = json.loads((tmp_path / "u.json").read_text())
    assert saved["five_hour"] == {"used_percentage": 42.5, "resets_at": 7}
    assert saved["seven_day"]["used_percentage"] is None and saved["saved_at"] > 0
