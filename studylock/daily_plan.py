"""Local daily goals, weekly study windows, session history and end-of-day reflection."""

from __future__ import annotations

import datetime as dt
import json
import os
import uuid
from pathlib import Path
from typing import Any

APP_DIR = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "StudyLock"
DAILY_PLAN_FILE = APP_DIR / "daily_plan.json"
DAY_NAMES = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
DEFAULT_SCHEDULE = {
    "enabled": False,
    "days": [0, 1, 2, 3, 4, 5],
    "start_time": "08:00",
    "end_time": "22:00",
    "setup_prompted": False,
}


def _today(value: dt.date | None = None) -> str:
    return (value or dt.date.today()).isoformat()


def _empty_data() -> dict[str, Any]:
    return {
        "schema": 1,
        "schedule": dict(DEFAULT_SCHEDULE),
        "days": {},
        "sessions": [],
    }


def _read_data() -> dict[str, Any]:
    try:
        data = json.loads(DAILY_PLAN_FILE.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return _empty_data()
        data.setdefault("schedule", dict(DEFAULT_SCHEDULE))
        data.setdefault("days", {})
        data.setdefault("sessions", [])
        if not isinstance(data["schedule"], dict):
            data["schedule"] = dict(DEFAULT_SCHEDULE)
        if not isinstance(data["days"], dict):
            data["days"] = {}
        if not isinstance(data["sessions"], list):
            data["sessions"] = []
        return data
    except (OSError, ValueError, TypeError):
        return _empty_data()


def _write_data(data: dict[str, Any]) -> None:
    APP_DIR.mkdir(parents=True, exist_ok=True)
    temp = DAILY_PLAN_FILE.with_suffix(".tmp")
    temp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    temp.replace(DAILY_PLAN_FILE)


def _normalise_goals(goals: list[str]) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    seen: set[str] = set()
    for raw in goals:
        text = " ".join(str(raw).split()).strip()
        key = text.casefold()
        if not text or key in seen:
            continue
        seen.add(key)
        result.append({
            "id": uuid.uuid4().hex,
            "text": text[:240],
            "completed": False,
            "created_at": dt.datetime.now().isoformat(timespec="minutes"),
            "completed_at": None,
        })
    return result[:20]


def get_weekly_schedule() -> dict[str, Any]:
    data = _read_data()
    schedule = dict(DEFAULT_SCHEDULE)
    schedule.update(data.get("schedule") or {})
    try:
        days = sorted({int(day) for day in schedule.get("days", []) if 0 <= int(day) <= 6})
    except (TypeError, ValueError):
        days = list(DEFAULT_SCHEDULE["days"])
    schedule["days"] = days
    schedule["setup_prompted"] = bool(schedule.get("setup_prompted", False))
    return schedule


def mark_weekly_schedule_prompted() -> dict[str, Any]:
    """Remember that first-run weekly routine setup was shown or deliberately skipped."""
    data = _read_data()
    schedule = dict(DEFAULT_SCHEDULE)
    schedule.update(data.get("schedule") or {})
    schedule["setup_prompted"] = True
    data["schedule"] = schedule
    _write_data(data)
    return get_weekly_schedule()


def _valid_time(value: str, label: str) -> str:
    try:
        parsed = dt.datetime.strptime(str(value), "%H:%M")
    except ValueError as exc:
        raise ValueError(f"{label} must use 24-hour HH:MM format.") from exc
    return parsed.strftime("%H:%M")


def save_weekly_schedule(
    *,
    enabled: bool,
    days: list[int],
    start_time: str,
    end_time: str,
) -> dict[str, Any]:
    normal_days = sorted({int(day) for day in days if 0 <= int(day) <= 6})
    start = _valid_time(start_time, "Study start time")
    end = _valid_time(end_time, "Study end time")
    if enabled and not normal_days:
        raise ValueError("Choose at least one study day, or turn the schedule off.")
    if enabled and end <= start:
        raise ValueError("Study end time must be later than the start time on the same day.")
    old_schedule = get_weekly_schedule()
    schedule = {
        "enabled": bool(enabled),
        "days": normal_days,
        "start_time": start,
        "end_time": end,
        "setup_prompted": True,
    }
    data = _read_data()
    data["schedule"] = schedule
    _write_data(data)
    return schedule


def get_daily_plan(day: dt.date | None = None) -> dict[str, Any]:
    key = _today(day)
    raw = _read_data().get("days", {}).get(key, {})
    if not isinstance(raw, dict):
        raw = {}
    plan = dict(raw)
    plan.setdefault("date", key)
    plan.setdefault("goals", [])
    plan.setdefault("accountability_partner", "")
    plan.setdefault("missed_goal_plan", "")
    plan.setdefault("checkin_at", None)
    plan.setdefault("reviewed_at", None)
    plan.setdefault("reflection", "")
    plan.setdefault("tomorrow_first_step", "")
    plan.setdefault("review_skipped", False)
    return plan


def save_daily_goals(
    goals: list[str],
    *,
    accountability_partner: str = "",
    missed_goal_plan: str = "",
    day: dt.date | None = None,
) -> dict[str, Any]:
    key = _today(day)
    data = _read_data()
    days = data.setdefault("days", {})
    previous = days.get(key, {}) if isinstance(days.get(key, {}), dict) else {}
    old_by_text = {
        str(item.get("text", "")).strip().casefold(): item
        for item in previous.get("goals", [])
        if isinstance(item, dict)
    }
    normalised = _normalise_goals(goals)
    for item in normalised:
        old = old_by_text.get(item["text"].casefold())
        if old:
            item["id"] = str(old.get("id") or item["id"])
            item["completed"] = bool(old.get("completed", False))
            item["completed_at"] = old.get("completed_at")
            item["created_at"] = old.get("created_at") or item["created_at"]
    plan = {
        **previous,
        "date": key,
        "goals": normalised,
        "accountability_partner": str(accountability_partner).strip()[:120],
        "missed_goal_plan": str(missed_goal_plan).strip()[:1000],
        "checkin_at": previous.get("checkin_at") or dt.datetime.now().isoformat(timespec="seconds"),
        "review_skipped": False,
    }
    days[key] = plan
    _write_data(data)
    return plan


def mark_daily_checkin_skipped(day: dt.date | None = None) -> dict[str, Any]:
    key = _today(day)
    data = _read_data()
    days = data.setdefault("days", {})
    plan = days.get(key, {}) if isinstance(days.get(key, {}), dict) else {}
    plan.setdefault("goals", [])
    plan.update({
        "date": key,
        "checkin_at": plan.get("checkin_at") or dt.datetime.now().isoformat(timespec="seconds"),
        "checkin_skipped": True,
    })
    days[key] = plan
    _write_data(data)
    return get_daily_plan(day)


def add_daily_goal(text: str, day: dt.date | None = None) -> dict[str, Any] | None:
    clean = " ".join(str(text).split()).strip()
    if not clean:
        return None
    plan = get_daily_plan(day)
    if any(str(item.get("text", "")).casefold() == clean.casefold() for item in plan["goals"]):
        return None
    if len(plan["goals"]) >= 20:
        raise ValueError("A daily plan can contain at most 20 tasks.")
    item = {
        "id": uuid.uuid4().hex,
        "text": clean[:240],
        "completed": False,
        "created_at": dt.datetime.now().isoformat(timespec="minutes"),
        "completed_at": None,
    }
    data = _read_data()
    data.setdefault("days", {}).setdefault(_today(day), plan).setdefault("goals", []).append(item)
    _write_data(data)
    return item


def set_goal_completed(
    goal_id: str,
    completed: bool,
    day: dt.date | None = None,
) -> dict[str, Any] | None:
    key = _today(day)
    data = _read_data()
    plan = data.setdefault("days", {}).get(key)
    if not isinstance(plan, dict):
        return None
    for item in plan.get("goals", []):
        if isinstance(item, dict) and item.get("id") == goal_id:
            item["completed"] = bool(completed)
            item["completed_at"] = (
                dt.datetime.now().isoformat(timespec="seconds") if completed else None
            )
            _write_data(data)
            return dict(item)
    return None


def save_day_review(
    *,
    reflection: str = "",
    tomorrow_first_step: str = "",
    skipped: bool = False,
    day: dt.date | None = None,
) -> dict[str, Any]:
    key = _today(day)
    data = _read_data()
    plan = data.setdefault("days", {}).setdefault(key, {
        "date": key,
        "goals": [],
        "checkin_at": dt.datetime.now().isoformat(timespec="seconds"),
        "accountability_partner": "",
        "missed_goal_plan": "",
    })
    plan["reflection"] = str(reflection).strip()[:2000]
    plan["tomorrow_first_step"] = str(tomorrow_first_step).strip()[:1000]
    plan["reviewed_at"] = dt.datetime.now().isoformat(timespec="seconds")
    plan["review_skipped"] = bool(skipped)
    _write_data(data)
    return get_daily_plan(day)


def record_daily_session(
    *,
    block_name: str,
    minutes: int,
    held: bool,
    phone_breaches: int = 0,
    day: dt.date | None = None,
    started_at: dt.datetime | float | None = None,
    ended_at: dt.datetime | None = None,
) -> dict[str, Any]:
    end = ended_at or dt.datetime.now()
    if isinstance(started_at, dt.datetime):
        start = started_at
    elif started_at is not None:
        start = dt.datetime.fromtimestamp(float(started_at))
    else:
        start = end - dt.timedelta(minutes=max(0, int(minutes)))
    key = _today(day or end.date())
    item = {
        "id": uuid.uuid4().hex,
        "date": key,
        "block_name": str(block_name or "Study block").strip()[:240],
        "minutes": max(0, int(minutes)),
        "held": bool(held),
        "phone_breaches": max(0, int(phone_breaches)),
        "started_at": start.isoformat(timespec="seconds"),
        "ended_at": end.isoformat(timespec="seconds"),
    }
    data = _read_data()
    sessions = data.setdefault("sessions", [])
    sessions.append(item)
    data["sessions"] = sessions[-2000:]
    _write_data(data)
    return item


def daily_summary(day: dt.date | None = None) -> dict[str, Any]:
    key = _today(day)
    data = _read_data()
    plan = get_daily_plan(day)
    sessions = [
        item for item in data.get("sessions", [])
        if isinstance(item, dict) and item.get("date") == key
    ]
    minutes = sum(max(0, int(item.get("minutes", 0))) for item in sessions)
    return {
        "date": key,
        "focus_minutes": minutes,
        "sessions": len(sessions),
        "sessions_held": sum(1 for item in sessions if item.get("held")),
        "goals_total": len(plan["goals"]),
        "goals_completed": sum(1 for item in plan["goals"] if item.get("completed")),
        "goals": plan["goals"],
    }


def load_daily_sessions(day: dt.date | None = None) -> list[dict[str, Any]]:
    """Return the local session log for one date, newest session first."""
    key = _today(day)
    data = _read_data()
    items = [
        dict(item)
        for item in data.get("sessions", [])
        if isinstance(item, dict) and item.get("date") == key
    ]
    items.sort(key=lambda item: str(item.get("started_at") or item.get("ended_at") or ""), reverse=True)
    return items


def weekly_summary(day: dt.date | None = None) -> dict[str, Any]:
    current = day or dt.date.today()
    monday = current - dt.timedelta(days=current.weekday())
    sunday = monday + dt.timedelta(days=6)
    data = _read_data()
    sessions = []
    for item in data.get("sessions", []):
        if not isinstance(item, dict):
            continue
        try:
            session_day = dt.date.fromisoformat(str(item.get("date", "")))
        except ValueError:
            continue
        if monday <= session_day <= sunday:
            sessions.append(item)
    return {
        "week_start": monday.isoformat(),
        "week_end": sunday.isoformat(),
        "focus_minutes": sum(max(0, int(item.get("minutes", 0))) for item in sessions),
        "sessions": len(sessions),
        "sessions_held": sum(1 for item in sessions if item.get("held")),
    }


def pending_review_days(today: dt.date | None = None) -> list[dt.date]:
    """Return older study days that have goals/check-ins but no saved end-of-day review."""
    current = today or dt.date.today()
    data = _read_data()
    pending: list[dt.date] = []
    for key, plan in data.get("days", {}).items():
        if not isinstance(plan, dict) or not plan.get("checkin_at") or plan.get("reviewed_at"):
            continue
        if plan.get("checkin_skipped") and not plan.get("goals"):
            continue
        try:
            day = dt.date.fromisoformat(str(key))
        except ValueError:
            continue
        if day < current:
            pending.append(day)
    return sorted(pending)


def reminder_due(now: dt.datetime | None = None) -> str | None:
    """Return 'start' or 'end' when a configured weekly reminder is due."""
    current = now or dt.datetime.now()
    schedule = get_weekly_schedule()
    if not schedule["enabled"] or current.weekday() not in schedule["days"]:
        return None
    plan = get_daily_plan(current.date())
    current_hm = current.strftime("%H:%M")
    if current_hm >= schedule["end_time"] and not plan.get("reviewed_at"):
        return "end"
    if current_hm >= schedule["start_time"] and not plan.get("checkin_at"):
        return "start"
    return None
