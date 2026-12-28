"""Read-only JRA official results page *candidate extraction* for owner use.

No feed authorization assumed. Parsing visible JRA HTML is NOT an official
settlement attestation; this importer never calls the independent result signer,
updates ROI, returns raw pages or makes betting decisions. A future vetted
source adapter must prove finality, refunds, special payouts and consent first.

One explicit safe public HTTPS request only; no bulk scraping or redirects
to arbitrary hosts. Unexpected layouts/ambiguity fail CLOSED.
"""
import re
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError
from urllib.parse import urlsplit

from keiba_100yen_review import _date, ReviewInputError, VENUES
from jra_result_podium_guard import podium_payout_consistency, PodiumConsistencyError
from owner_official_settlement_replay import (
    _source_url, SettlementReplayError
)

VERSION = "owner-jra-public-result-probe-1"
MAX_BYTES = 600_000
MAX_TEXT = 140_000
LABELS = ("単勝", "複勝", "枠連", "ワイド", "馬連", "馬単", "3連複", "3連単")
JST = timezone(timedelta(hours=9))
TICKET = re.compile(r"(?<!\d)(\d{1,2})[-‐‑–—－→](\d{1,2})[-‐‑–—－→](\d{1,2})(?!\d)")
YEN = re.compile(r"(?<![\d.,+−－-])([0-9]{1,3}(?:,[0-9]{3})+|[0-9]{2,10})\s*円")


class JraPublicProbeError(ValueError):
    """Safe diagnostic: no source body, URL or race identifiers included."""


class JraSourceAccessDenied(JraPublicProbeError):
    """The fixed official host refused this server request."""


class JraRefundReviewRequired(JraPublicProbeError):
    """Refund-sensitive page with optional, cross-checked reference payouts."""

    def __init__(self, message, nonstarters=(), refund_numbers=(), trifecta_candidates=None,
                 *, displayed_post_time=None):
        super().__init__(message)
        self.nonstarters = nonstarters
        self.refund_numbers = refund_numbers
        self.trifecta_candidates = trifecta_candidates
        self.displayed_post_time = displayed_post_time


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, msg, headers, newurl):
        raise JraPublicProbeError("Unexpected official page redirect")


class _Visible(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.skip = 0
        self.in_cell = None
        self.row = None
        self.rows = []
        self.table_ranges = []
        self.table_starts = []
        self.cell_start = None

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript"):
            self.skip += 1
            return
        if self.skip:
            return
        if tag in ("br", "hr"):
            self.parts.append("\n")
        if tag == "img" and not self.table_starts:
            label = (dict(attrs).get("alt") or "").strip()
            if re.fullmatch(r"(?:[1-9]|1[0-2])レース", label):
                # The official meeting header may print its race number only
                # as an image label. Leave table cells and other images alone.
                self.parts.extend(("\n", label, "\n"))
        if tag == "table":
            self.table_starts.append(len(self.rows))
        if tag == "tr":
            self.row = []
        if tag in ("th", "td") and self.row is not None:
            self.cell_start = len(self.parts)
            self.in_cell = tag

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript"):
            self.skip = max(0, self.skip - 1)
            return
        if self.skip:
            return
        if tag in ("td", "th") and self.row is not None and self.in_cell == tag:
            value = "".join(self.parts[self.cell_start:]).strip()
            self.row.append(re.sub(r"[\t\r ]+", " ", value))
            self.in_cell = None
        if tag == "tr" and self.row is not None:
            self.rows.append(self.row)
            self.row = None
        if tag == "table" and self.table_starts:
            self.table_ranges.append((self.table_starts.pop(), len(self.rows)))
        if tag in ("td", "th", "tr", "p", "li", "h1", "h2",
                   "h3", "h4", "section", "div"):
            self.parts.append("\n")

    @property
    def visible(self):
        return re.sub(r"\n{3,}", "\n\n", "".join(self.parts))


def _nonstarter_numbers(page):
    """Read only explicit cancellation/exclusion cells in a unique runner table."""
    candidates = []
    for start, end in page.table_ranges:
        for pos in range(start, end):
            cells = ["".join(cell.split()) for cell in page.rows[pos]]
            if cells.count("着順") == cells.count("馬番") == 1:
                candidates.append((pos + 1, end, cells.index("着順"), cells.index("馬番")))
    if len(candidates) != 1:
        return ()
    start, end, place_col, horse_col = candidates[0]
    seen, nonstarters = set(), []
    for row in page.rows[start:end]:
        if len(row) <= max(place_col, horse_col):
            return ()
        number = row[horse_col].strip()
        if not re.fullmatch(r"[1-9]|1[0-8]", number) or number in seen:
            return ()
        seen.add(number)
        if row[place_col].strip() in ("取消", "除外", "出走取消", "競走除外", "発走除外"):
            nonstarters.append(int(number))
    return tuple(sorted(nonstarters))


def _research_finisher_roster(page, trifecta, podium):
    """Return a set projection, never names or finish order.

    The optional study needs *every* uniquely ranked finisher in one table.
    A tied rank, cancellation, incomplete layout or duplicate number holds
    research only; the existing candidate payout path remains unchanged.
    """
    if podium["podiumShape"] != "single_third_place" or len(trifecta) != 1:
        return None
    headers = []
    for start, end in page.table_ranges:
        for pos in range(start, end):
            cells = ["".join(cell.split()) for cell in page.rows[pos]]
            if "着順" in cells and "馬番" in cells:
                if cells.count("着順") != 1 or cells.count("馬番") != 1:
                    return None
                headers.append((pos + 1, end, cells.index("着順"), cells.index("馬番")))
    if len(headers) != 1:
        return None
    start, end, placing, horse = headers[0]
    if not 4 <= end - start <= 18:
        return None
    numbers = []
    for rank, row in enumerate(page.rows[start:end], 1):
        if len(row) <= max(placing, horse):
            return None
        place = "".join(row[placing].split())
        number = "".join(row[horse].split())
        if place != str(rank) or not re.fullmatch(r"[1-9]|1[0-8]", number):
            return None
        n = int(number)
        if n in numbers:
            return None
        numbers.append(n)
    if numbers[:3] != trifecta[0]["ticket"]:
        return None
    # 18-bit set, not the ordered result or identifiers from paid data.
    return {"runnerCount": len(numbers),
            "horseNumberMask": sum(1 << (n - 1) for n in numbers)}


def _refund_numbers(payout_section, nonstarters):
    """Require the refund announcement and finishing table to agree."""
    labels = re.findall(r"^\s*返還[^\S\n]*$", payout_section, re.MULTILINE)
    if not nonstarters or len(labels) != 1 or payout_section.count("返還馬番") != 1:
        return ()
    match = re.search(
        r"^\s*返還[^\S\n]*\n\s*返還馬番[ \u3000]+"
        r"((?:(?:[1-9]|1[0-8])番[ \u3000]*)+)"
        r"(?:返還(?:同枠|枠番)[ \u3000]+(?:[1-8]枠[ \u3000]*)+)?[^\S\n]*$",
        payout_section, re.MULTILINE,
    )
    if not match:
        return ()
    numbers = tuple(sorted(int(number) for number in re.findall(r"[0-9]+", match[1])))
    return numbers if numbers == nonstarters else ()


def _safe_identity(date, track, race, url):
    try:
        _date(date)
        if (track not in VENUES or type(race) is not int or
                not 1 <= race <= 12):
            raise ValueError()
        _source_url(url, date.replace("-", ""), track, race)
        parsed = urlsplit(url)
        if parsed.hostname not in ("www.jra.go.jp", "jra.jp", "app.jra.jp", "sp.jra.jp"):
            raise ValueError()
    except (ReviewInputError, SettlementReplayError, TypeError,
            ValueError, AttributeError):
        raise JraPublicProbeError("Invalid official result identity") from None
    return parsed


def _validate_ticket(kind, numbers):
    triple = tuple(int(i) for i in numbers)
    if any(not 1 <= i <= 18 for i in triple) or len(set(triple)) != 3:
        raise JraPublicProbeError("Invalid official ticket combination")
    return tuple(sorted(triple)) if kind == "3連複" else triple


def _extract_block(section, kind):
    marker = re.search(r"(?:^|\n)\s*(?:[*・]\s*)?"+re.escape(kind)+r"\s*(?=\n|$)", section)
    if marker is None:
        raise JraPublicProbeError("Required result payout heading unavailable")
    after = section[marker.end():]
    # Stop at the next type. A missing terminator for trifecta is
    # accepted only when the standard post-table caution text follows.
    terminator = re.search(
        r"(?:^|\n)\s*(?:[*・]\s*)?(?:"
        + "|".join(re.escape(k) for k in LABELS if k != kind)
        + r"|勝馬の紹介|競走中の出来事|勝馬投票に|JRAプラス10)"
        + r"\s*(?=\n|$)", after)
    if terminator:
        after = after[:terminator.start()]
    return after


def _payouts(section, kind):
    content = _extract_block(section, kind)
    if len(content) > 8000:
        raise JraPublicProbeError("Payout section too large")
    # Each official-style ticket line must be followed by its exact
    # 100-yen payout before the next ticket. Popularity values are ignored.
    matches = list(TICKET.finditer(content))
    if not 1 <= len(matches) <= 18:
        raise JraPublicProbeError("Payout combination count unavailable")
    out, seen = [], set()
    for i, match in enumerate(matches):
        bound = matches[i+1].start() if i+1 < len(matches) else len(content)
        until_next = content[match.end():bound]
        amounts = YEN.findall(until_next)
        if len(amounts) != 1 or until_next.count("円") != 1:
            raise JraPublicProbeError("Ambiguous amount for ticket")
        ticket = _validate_ticket(kind, match.groups())
        if ticket in seen:
            raise JraPublicProbeError("Duplicate winning combination")
        seen.add(ticket)
        yen = int(amounts[0].replace(",", ""))
        if not 100 <= yen <= 1_000_000_000:
            raise JraPublicProbeError("Invalid official payout")
        out.append({"ticket": list(ticket), "payoutYen": yen})
    return out


def _checked_payouts(section, rows):
    trifecta = _payouts(section, "3連単")
    trio = _payouts(section, "3連複")
    try:
        podium = podium_payout_consistency(rows, trifecta, trio)
    except PodiumConsistencyError:
        raise JraPublicProbeError(
            "Finishing table and payouts could not be independently reconciled"
        ) from None
    return trifecta, trio, podium


def parse_public_result_candidate(html, url, date, track, race):
    """Extract candidate payouts from known JRA page; NEVER certify results.

    Parsing is limited to a clearly dated and track-labelled page containing
    both explicit 3連複 and 3連単 payout sections. Refunds, special payouts or
    changed layouts are deferred rather than incorrectly settled.
    """
    _safe_identity(date, track, race, url)
    if not isinstance(html, str) or not html or len(html) > MAX_BYTES:
        raise JraPublicProbeError("Invalid official HTML body")
    p = _Visible()
    try:
        p.feed(html)
        p.close()
    except Exception:
        raise JraPublicProbeError("Unrecognized official page structure") from None
    visible = p.visible
    if len(visible) > MAX_TEXT:
        raise JraPublicProbeError("Official visible page too large")
    y, m, d = [int(i) for i in date.split("-")]
    # Header is required near the results table (do not trust menu links).
    meeting = re.search(
        rf"{y}\s*年\s*{m}\s*月\s*{d}\s*日[\s\S]{{0,90}}?"
        rf"{re.escape(track)}",
        visible
    )
    race_label = (re.search(r"(?<!\d)([1-9]|1[0-2])\s*(?:レース|R)(?![A-Za-z0-9])",
                            visible[meeting.end():meeting.end() + 58])
                  if meeting else None)
    if (not race_label or race_label.start() > 50 or int(race_label[1]) != race
            or "レース結果" not in visible[:meeting.end()]):
        raise JraPublicProbeError("Official race identity not found")
    header_end = meeting.end() + race_label.end()
    # Navigation itself contains 払戻金. Only the payout heading after
    # the visible race results and their runner table is admissible.
    standings = visible.find("着順", header_end)
    payout_heading = re.compile(r"^[^\S\n]*払戻金[^\S\n]*$", re.MULTILINE)
    heading = payout_heading.search(visible, standings) if standings >= 0 else None
    if heading is None:
        raise JraPublicProbeError("Official result table not identified")
    race_details = visible[meeting.end():standings]
    displayed_post_time = None
    # The header may only show the scheduled time, while the stewards'
    # notes below the finishing table announce a change or delay. The
    # existing candidate contract has one time for both signing and
    # review, so do not use that time if the page has a second reference.
    if visible[meeting.end():].count("発走時刻") == 1:
        time = re.search(
            r"発走時刻\s*[:：]\s*([01]?[0-9]|2[0-3])\s*時\s*([0-5]?[0-9])\s*分",
            race_details,
        )
        if time:
            displayed_post_time = f"{int(time[1]):02d}:{int(time[2]):02d}"
    section = visible[heading.end():]
    payout_section = re.split(
        r"(?m)^[^\S\n]*(?:(?:[・*][^\S\n]*)?勝馬投票に(?:的中|関)"
        r"|勝馬の紹介|競走中の出来事)", section, maxsplit=1
    )[0]
    if payout_heading.search(payout_section):
        raise JraPublicProbeError("Ambiguous official payout heading")
    # Refund notices can also appear in the finishing table, before payouts.
    # A bare cancellation/exclusion cell is sufficient to defer the race;
    # a normal race with a horse that started but did not finish is distinct.
    before_payouts = visible[header_end:heading.start()]
    special = ("不成立", "発売中止", "特払い", "全額返還")
    refund_markers = ("返還", "出走取消", "競走除外", "発走除外") + special
    if (any(marker in before_payouts or marker in payout_section
            for marker in refund_markers)
            or re.search(r"^[^\S\n]*(?:取消|除外)[^\S\n]*$", before_payouts, re.MULTILINE)):
        nonstarters = _nonstarter_numbers(p)
        refund_numbers = () if any(
            marker in before_payouts or marker in payout_section for marker in special
        ) else _refund_numbers(payout_section, nonstarters)
        refund_trifecta = None
        if refund_numbers:
            payout_rows = re.split(r"(?m)^[^\S\n]*返還[^\S\n]*$",
                                   payout_section, maxsplit=1)[0]
            try:
                trip, trio, _ = _checked_payouts(payout_rows, p.rows)
            except JraPublicProbeError:
                pass
            else:
                if all(set(refund_numbers).isdisjoint(row["ticket"]) for row in trip + trio):
                    refund_trifecta = trip
        raise JraRefundReviewRequired("Refund/special settlement needs manual source review",
                                      nonstarters, refund_numbers, refund_trifecta,
                                      displayed_post_time=displayed_post_time)
    trifecta, trio, podium = _checked_payouts(payout_section, p.rows)
    return {
        "version": VERSION, "date": date, "track": track, "race": race,
        "displayedPostTime": displayed_post_time,
        "trifectaCandidates": trifecta, "trioCandidates": trio,
        "payoutMatchesDisplayedPodium": podium["payoutMatchesDisplayedPodium"],
        "podiumShape": podium["podiumShape"],
        "researchRosterCandidate": _research_finisher_roster(p, trifecta, podium),
        "matchingTrifectaCount": podium["matchingTrifectaCount"],
        "matchingTrioCount": podium["matchingTrioCount"],
        "sourceHostAllowlisted": True,
        "visibleRaceIdentityMatched": True,
        "payoutLayoutParsed": True, "podiumChecked": True,
        "officialJraVerified": False, "sourceAuthenticityAttested": False,
        "finalityVerified": False, "refundsVerified": False,
        "settlementReady": False, "officialRoiPercent": None,
        "actualPurchase": False, "researchOnly": True,
        "sourceReadCount": 0, "changesExistingReceipts": False,
        "changesExistingRoi": False,
        "note": "JRA公式形式の結果候補を読取。確定・返還・独立出典の認証前なので収支には算入しません。",
    }


def decode_jra_html(data, http_charset):
    """Decode modern and legacy JRA charset declarations."""
    encoding = http_charset
    if not encoding:
        for tag in re.findall(rb"<meta\b[^>]{1,512}>", data[:4096], re.I):
            charset = re.search(rb"""\bcharset\s*=\s*["']?([a-zA-Z0-9_-]+)""", tag, re.I)
            if charset:
                encoding = charset[1].decode("ascii")
                break
    encoding = (encoding or "utf-8").lower()
    if encoding not in ("utf-8", "shift_jis", "shift-jis", "cp932"):
        raise JraPublicProbeError("Unsupported official page encoding")
    return data.decode(encoding)


def probe_official_result_page(url, date, track, race, *, opener=None):
    """One explicit owner-server read only, no retries/bulk or browser input.

    A source URL needs to be obtained separately from an authenticated JRA
    official result index. Do not synthesize links or call from public routes.
    """
    _safe_identity(date, track, race, url)
    try:
        from datetime import date as calendar
        race_day = calendar.fromisoformat(date)
        today = datetime.now(JST).date()
    except (ValueError, TypeError):
        raise JraPublicProbeError("Invalid result date") from None
    # A race can publish its result on the SAME JST calendar day.
    # Allow that day's opt-in read; the parser still requires a visible
    # result/payout table, and this candidate is NEVER official settlement.
    # Future dates and pages older than one year remain blocked.
    if not today - timedelta(days=365) <= race_day <= today:
        raise JraPublicProbeError("Official result probing date out of range")
    request = Request(url, headers={
        "Accept": "text/html",
        "User-Agent": "KEIBA-NINE-Owner/1.0 (single official results page verification probe)"
    })
    client = opener or build_opener(_NoRedirect)
    try:
        with client.open(request, timeout=7) as response:
            if response.geturl() != url:
                raise JraPublicProbeError("Official URL changed in transit")
            content_type = response.headers.get("Content-Type", "")
            if "text/html" not in content_type.lower():
                raise JraPublicProbeError("Unexpected official response type")
            data = response.read(MAX_BYTES + 1)
            if len(data) > MAX_BYTES:
                raise JraPublicProbeError("Official response over size limit")
            html = decode_jra_html(data, response.headers.get_content_charset())
    except JraPublicProbeError:
        raise
    except HTTPError as exc:
        if exc.code in (403, 429):
            raise JraSourceAccessDenied(
                "Official result source denied server access") from None
        raise JraPublicProbeError("Official result page unavailable") from None
    except Exception:
        raise JraPublicProbeError("Official result page unavailable") from None
    result = parse_public_result_candidate(html, url, date, track, race)
    result["sourceReadCount"] = 1
    return result
