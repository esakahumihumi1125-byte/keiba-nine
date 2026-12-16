"""Bounded read-only JRA WIN5 announced schedule, never a prediction."""
from datetime import date, datetime, timedelta, timezone
from html.parser import HTMLParser
from urllib.request import Request, build_opener
from threading import Lock
from time import monotonic
import re

from jra_advance_programme_reference import _NoRedirect, VENUES
from jra_official_result_probe import decode_jra_html

URL = "https://www.jra.go.jp/kouza/win5/info/racelist.html"
JST = timezone(timedelta(hours=9))
MAX_BYTES = 750000
_CACHE = {}
_LOCK = Lock()


class Win5ScheduleError(ValueError):
    pass


class _Table(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.headings, self.tables = [], []
        self.heading = self.table = self.row = self.cell = None
        self.skip = []

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript", "svg"):
            self.skip.append(tag)
        if self.skip:
            return
        if tag == "h2":
            self.heading = []
        elif tag == "table":
            if self.table is not None:
                raise Win5ScheduleError("Nested table")
            self.table = []
        elif tag == "tr" and self.table is not None:
            self.row = []
        elif tag in ("td", "th") and self.row is not None:
            self.cell = []
        elif tag == "br" and self.cell is not None:
            self.cell.append(" ")

    def handle_data(self, data):
        if not self.skip:
            if self.heading is not None:
                self.heading.append(data)
            if self.cell is not None:
                self.cell.append(data)

    def handle_endtag(self, tag):
        if self.skip:
            if tag == self.skip[-1]:
                self.skip.pop()
            return
        if tag == "h2" and self.heading is not None:
            self.headings.append(" ".join("".join(self.heading).split()))
            self.heading = None
        elif tag in ("td", "th") and self.cell is not None:
            self.row.append(" ".join("".join(self.cell).split()))
            self.cell = None
        elif tag == "tr" and self.row is not None:
            self.table.append(self.row)
            self.row = None
        elif tag == "table" and self.table is not None:
            self.tables.append(self.table)
            self.table = None


def parse_schedule(html, today):
    if type(html) is not str or len(html) > MAX_BYTES or type(today) is not date:
        raise Win5ScheduleError("Invalid schedule input")
    p = _Table()
    p.feed(html)
    p.close()
    headings = [m for h in p.headings if (m := re.fullmatch(
        r"(20\d{2})年\s*(\d{1,2})月\s*(\d{1,2})日（[^）]+）までのWIN5対象レース", h))]
    if len(headings) != 1:
        raise Win5ScheduleError("Schedule horizon missing")
    try:
        end = date(*map(int, headings[0].groups()))
    except ValueError:
        raise Win5ScheduleError("Invalid horizon") from None
    if not today <= end <= today + timedelta(days=90):
        raise Win5ScheduleError("Schedule stale")
    tables = [t for t in p.tables if t and len(t[0]) == 7
              and t[0][0] == "月日" and t[0][1] == "発売締切時刻"
              and t[0][2:] == [str(n)+"レース" for n in range(1, 6)]]
    if len(tables) != 1 or not 2 <= len(tables[0]) <= 61:
        raise Win5ScheduleError("Schedule table missing")
    days = []
    for row in tables[0][1:]:
        if len(row) != 7:
            raise Win5ScheduleError("Schedule row ambiguous")
        label = re.fullmatch(r"(\d{1,2})月\s*(\d{1,2})日（(?:祝日・)?([月火水木金土日])曜）", row[0])
        if not label:
            raise Win5ScheduleError("Invalid schedule date")
        month, day = map(int, label.groups()[:2])
        year = end.year - int((month, day) > (end.month, end.day))
        try:
            selected = date(year, month, day)
        except ValueError:
            raise Win5ScheduleError("Invalid date") from None
        if (not end-timedelta(days=90) <= selected <= end or
                "月火水木金土日"[selected.weekday()] != label[3] or
                (days and selected.isoformat() <= days[-1]["date"])):
            raise Win5ScheduleError("Inconsistent date sequence")
        races = []
        for cell in row[2:]:
            race = re.fullmatch(r"(札幌|函館|福島|新潟|東京|中山|中京|京都|阪神|小倉)\s*([1-9]|1[0-2])R", cell)
            if not race or race[1] not in VENUES:
                raise Win5ScheduleError("Invalid race coordinate")
            races.append({"track": race[1], "race": int(race[2])})
        if len({(r["track"], r["race"]) for r in races}) != 5:
            raise Win5ScheduleError("Duplicate target")
        # The public advance list can omit cutoff or use changing times.
        # Do not derive a deadline from the calendar or authorize purchases.
        deadline = None
        cutoff = re.fullmatch(r"([01]?\d|2[0-3])(?:時|:)([0-5]\d)分?", row[1])
        if cutoff:
            deadline = f"{int(cutoff[1]):02d}:{cutoff[2]}"
        days.append({"date": selected.isoformat(), "races": races,
                     "announcedDeadline": deadline})
    if days[-1]["date"] != end.isoformat():
        raise Win5ScheduleError("Incomplete announced list")
    return [d for d in days if d["date"] >= today.isoformat()]


def _read():
    req = Request(URL, headers={"Accept": "text/html",
        "User-Agent": "ARC-RACE-Owner/1.0 (schedule reference)"})
    with build_opener(_NoRedirect).open(req, timeout=5) as res:
        if res.geturl() != URL or "text/html" not in res.headers.get("Content-Type", "").lower():
            raise Win5ScheduleError("Unexpected source")
        raw = res.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise Win5ScheduleError("Oversize schedule")
        return decode_jra_html(raw, res.headers.get_content_charset())


def announced_schedules(*, today=None, fetch_html=None):
    """Cache the complete upcoming published list, including both weekend days."""
    today = today or datetime.now(JST).date()
    def load():
        try:
            return parse_schedule((fetch_html or _read)(), today)
        except Exception:
            return []
    if fetch_html is not None:
        return load()
    with _LOCK:
        now = monotonic()
        if _CACHE.get("day") != today or now >= _CACHE.get("until", 0):
            _CACHE.update(day=today, until=now+1800, value=load())
        return _CACHE["value"]


def next_schedule(*, today=None, fetch_html=None):
    days = announced_schedules(today=today, fetch_html=fetch_html)
    return days[0] if days else None
