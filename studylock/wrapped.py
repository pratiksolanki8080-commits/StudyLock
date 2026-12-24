"""Local, aggregate-only weekly reports. No session text enters the renderer."""
from dataclasses import dataclass
from datetime import date, timedelta
from PIL import Image, ImageDraw, ImageFont

from studylock.daily_plan import _read_data


@dataclass(frozen=True)
class Week:
    monday: date
    minutes: tuple[int, ...]
    completed: int
    alerts: int
    streak: int
    goals: int
    done: int
    history: tuple[int, ...]
    through: date

    @property
    def total(self):
        return sum(self.minutes)

    @property
    def best(self):
        if not self.total:
            return "No sessions yet"
        return ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")[
            self.minutes.index(max(self.minutes))]


def weekly_report(today=None, previous=False, data=None):
    today = today or date.today()
    start = today - timedelta(days=today.weekday() + (7 if previous else 0))
    end = min(start + timedelta(days=6), today)
    data = _read_data() if data is None else data
    totals = {}
    held = alerts = goals = done = 0
    for row in data.get("sessions", []):
        if not isinstance(row, dict):
            continue
        try:
            day = date.fromisoformat(row["date"])
            minutes = max(0, int(row["minutes"]))
            count = max(0, int(row.get("phone_breaches", 0)))
        except (TypeError, ValueError, KeyError, OverflowError):
            continue
        if day > end:
            continue
        totals[day] = totals.get(day, 0) + minutes
        if day >= start:
            held += row.get("held") is True
            alerts += count
    streak = 0
    cursor = end
    if cursor == today and not totals.get(cursor):
        cursor -= timedelta(days=1)
    while totals.get(cursor):
        streak += 1
        cursor -= timedelta(days=1)
    for offset in range((end - start).days + 1):
        plan = data.get("days", {}).get((start + timedelta(days=offset)).isoformat(), {})
        items = plan.get("goals") if isinstance(plan, dict) else None
        if isinstance(items, list):
            for item in items:
                if isinstance(item, dict):
                    goals += 1
                    done += item.get("completed") is True
    history = tuple(totals.get(start + timedelta(days=i), 0) for i in range(-77, 7))
    return Week(start, history[-7:], held, alerts, streak, goals, done, history, end)


def render_card(week, sample=False):
    """Return a shareable PNG canvas with no usernames, identifiers or note text."""
    card = Image.new("RGB", (1080, 1080), "#0A1712")
    draw = ImageDraw.Draw(card)
    cream, green, gold, muted = "#F6F4E9", "#ACE4BC", "#F2C470", "#B3C9BD"

    def label(x, y, text, size, color=cream, bold=False, anchor="lt", limit=950):
        for filename in (("segoeuib.ttf", "DejaVuSans-Bold.ttf") if bold else
                         ("segoeui.ttf", "DejaVuSans.ttf")):
            try:
                font = ImageFont.truetype(filename, size)
                break
            except OSError:
                font = None
        if font is None:
            font = ImageFont.load_default(size=size)
        while draw.textlength(text, font=font) > limit and size > 12:
            size -= 2
            font = font.font_variant(size=size)
        draw.text((x, y), text, font=font, fill=color, anchor=anchor)

    label(65, 62, "STUDYLOCK   /   WRAPPED", 27, green, True)
    label(1015, 62, week.monday.strftime("%d %b") + " - " + week.through.strftime("%d %b %Y"),
          25, muted, anchor="rt", limit=450)
    draw.line((65, 122, 1015, 122), fill="#385447", width=2)
    label(64, 164, f"{week.total // 60}h {week.total % 60:02d}m", 115, cream, True, limit=690)
    label(68, 308, "Focus time", 34, muted)
    label(1015, 176, str(week.streak), 78, gold, True, "rt", 218)
    label(1015, 281, "day streak", 27, muted, anchor="rt")
    draw.rounded_rectangle((64, 393, 1016, 750), 35, "#162C22")
    peak = max(week.minutes)
    for i, value in enumerate(week.minutes):
        x = 150 + i * 130
        y = 660 - round(175 * value / max(1, peak))
        color = gold if value == peak and peak else green
        if week.monday + timedelta(days=i) <= week.through:
            label(x, y - 45, f"{value}m", 24, color, True, "mt", 118)
            draw.rounded_rectangle((x - 37, y - 5, x + 37, 661), 8, color if value else "#527060")
        label(x, 689, ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")[i], 24, muted, anchor="mt")
    for x, value, name in [(68, week.completed, "Blocks finished"),
                           (400, f"{week.done}/{week.goals}" if week.goals else "-", "Tasks done"),
                           (735, week.alerts, "Phone alerts")]:
        label(x, 815, str(value), 61, cream, True, limit=270)
        label(x, 902, name, 27, muted)
    draw.line((65, 975, 1015, 975), fill="#385447", width=2)
    label(65, 1010, ("Best day   /   " + week.best) if week.total else "Ready for your first block", 24, green)
    label(1015, 1010, "SAMPLE DATA" if sample else "StudyLock", 24, gold, True, "rt")
    return card


def seed_demo():
    """Call only inside the isolated demo workspace."""
    from studylock.daily_plan import record_daily_session, add_daily_goal, set_goal_completed
    today = date.today()
    for n in range(84):
        day = today - timedelta(days=n)
        if n > 5 and n % 5 == 1:
            continue
        record_daily_session(block_name="Practice", minutes=25 + (n * 37) % 100, held=True,
                             phone_breaches=int(n % 3 == 1), day=day)
    for title in ("Review yesterday's notes", "Solve 10 practice problems", "Recall key formulas"):
        goal = add_daily_goal(title)
        if goal and title.startswith("Review"):
            set_goal_completed(goal["id"], True)
