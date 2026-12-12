"""Discover dated links in JRA's public annual results PDF index."""
from datetime import date, datetime, timedelta
from html.parser import HTMLParser
import re
from urllib.error import HTTPError
from urllib.parse import urljoin
from urllib.request import Request, build_opener

from jra_official_result_probe import JST, _NoRedirect, decode_jra_html

BASE = "https://www.jra.go.jp/datafile/seiseki/report/"
MAX_BYTES = 500_000
VENUES = dict(zip(
    ("札幌", "函館", "福島", "新潟", "東京", "中山", "中京", "京都", "阪神", "小倉"),
    ("sapporo", "hakodate", "fukushima", "niigata", "tokyo", "nakayama",
     "chukyo", "kyoto", "hanshin", "kokura"),
))
MEETING = re.compile(r"([1-9][0-9]?)回(" + "|".join(VENUES) +
                     r")([1-9][0-9]?)日（PDF[：:][^）]+）")


class ResultReportError(ValueError):
    pass


class _ResultReportIndex(HTMLParser):
    def __init__(self, day):
        super().__init__(convert_charrefs=True)
        self.day = day
        self.matches_day = False
        self.tag = None
        self.parts = []
        self.href = None
        self.links = {}

    def handle_starttag(self, tag, attrs):
        if tag in ("h2", "h3", "h4", "a"):
            self.tag = tag
            self.parts = []
            self.href = dict(attrs).get("href")

    def handle_data(self, data):
        if self.tag:
            self.parts.append(data)

    def handle_endtag(self, tag):
        if self.tag != tag:
            return
        self.tag = None
        label = "".join("".join(self.parts).split())
        if tag != "a":
            self.matches_day = (
                tag == "h3" and label.startswith(f"{self.day.month}月{self.day.day}日（"))
            return
        match = MEETING.fullmatch(label)
        if not self.matches_day or not match:
            return
        meeting, track, meeting_day = match.groups()
        year = self.day.year
        path = f"{year}/{year}-{meeting}{VENUES[track]}{meeting_day}.pdf"
        if self.href not in (path, urljoin(BASE, path)):
            raise ResultReportError("Inconsistent result report link")
        if track in self.links:
            raise ResultReportError("Duplicate result report link")
        self.links[track] = {"track": track, "url": urljoin(BASE, self.href)}


def discover_result_report_links(day, *, today=None, opener=None):
    """Read the index once on request. Never follow its PDF links."""
    try:
        selected = date.fromisoformat(day)
    except (TypeError, ValueError):
        raise ResultReportError("Invalid result report day") from None
    today = datetime.now(JST).date() if today is None else today
    if selected.isoformat() != day or not today - timedelta(days=365) <= selected <= today:
        raise ResultReportError("Invalid result report day")
    url = f"{BASE}{selected.year}.html"
    request = Request(url, headers={
        "Accept": "text/html",
        "User-Agent": "ARC-RACE-Owner/1.0 (annual result report link lookup)",
    })
    reader = opener or build_opener(_NoRedirect)
    parser = _ResultReportIndex(selected)
    try:
        with reader.open(request, timeout=7) as response:
            if (response.geturl() != url
                    or "text/html" not in response.headers.get("Content-Type", "").lower()):
                raise ResultReportError("Unexpected result report index")
            body = response.read(MAX_BYTES + 1)
            if not 0 < len(body) <= MAX_BYTES:
                raise ResultReportError("Invalid result report index size")
            parser.feed(decode_jra_html(body, response.headers.get_content_charset()))
            parser.close()
    except HTTPError as exc:
        if exc.code in (403, 429):
            raise ResultReportError("Result report access denied") from None
        raise ResultReportError("Result report index unavailable") from None
    except (OSError, ValueError):
        raise ResultReportError("Result report index unavailable") from None
    return {
        "date": day, "indexUrl": url, "links": list(parser.links.values()),
        "pdfContentsRead": False, "settlementReady": False,
    }
