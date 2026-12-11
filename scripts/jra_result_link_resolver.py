"""Bounded JRA first-party result link discovery. Never guess CNAME checksums.

Read only explicit links / literal doAction targets published by JRA.
This is link discovery, not finality or refund certification.
"""
import re
from datetime import date, datetime, timedelta
from html.parser import HTMLParser
from urllib.parse import parse_qs, urlencode, urljoin, urlsplit
from urllib.error import HTTPError
from urllib.request import Request, build_opener

from jra_official_result_probe import (
    JST, _NoRedirect, _safe_identity, JraPublicProbeError, JraSourceAccessDenied, decode_jra_html,
)
from owner_official_settlement_replay import OFFICIAL_HOSTS, OFFICIAL_CNAME, OFFICIAL_TRACK_CODES

HOME = "https://www.jra.go.jp/"
PATH = "/JRADB/accessS.html"
MAX_BYTES = 1_000_000
TOKEN = re.compile(r"(?:pw|sw)01s[a-z]{2}[0-9]{2,32}/[0-9a-fA-F]{2}\Z")
ACTION = re.compile(
    r"""^\s*(?:javascript:\s*)?(?:return\s+)?doAction\(\s*(['"])/JRADB/accessS\.html\1\s*,\s*(['"])([a-z0-9]+/[0-9a-fA-F]{2})\2\s*\)\s*;?\s*(?:return false;?)?\s*$"""
)


class ResultLinkError(JraPublicProbeError):
    """Fixed diagnostic; no remote text or URL."""


class _Links(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links = []
        self.anchor = None
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript"):
            self.skip += 1
        if tag == "a" and not self.skip:
            self.anchor = (dict(attrs), [])
        if tag == "img" and self.anchor is not None and not self.skip:
            self.anchor[1].append(dict(attrs).get("alt") or "")

    def handle_data(self, data):
        if self.anchor is not None and not self.skip:
            self.anchor[1].append(data[:200])

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript"):
            self.skip = max(0, self.skip - 1)
        if tag == "a" and self.anchor is not None:
            attrs, parts = self.anchor
            self.anchor = None
            if len(self.links) < 4000:
                self.links.append((" ".join("".join(parts).split())[:150], attrs))


def _url(attrs, origin):
    href = attrs.get("href") or ""
    action = ACTION.fullmatch(attrs.get("onclick") or "") or ACTION.fullmatch(href)
    if action:
        href = PATH + "?" + urlencode({"CNAME": action[3]})
    try:
        u = urlsplit(urljoin(origin, href))
        if (u.scheme != "https" or u.hostname not in OFFICIAL_HOSTS
                or u.username is not None or u.password is not None
                or u.port not in (None, 443) or u.path != PATH or u.fragment):
            return None
        qs = parse_qs(u.query, keep_blank_values=True)
        if set(qs) != {"CNAME"} or len(qs["CNAME"]) != 1:
            return None
        token = qs["CNAME"][0]
        if not TOKEN.fullmatch(token):
            return None
        # Canonicalize equivalent literal / and encoded %2F links.
        return "https://" + u.hostname + PATH + "?" + urlencode({"CNAME": token}), token
    except (TypeError, ValueError):
        return None


def _links(html, origin):
    if not isinstance(html, str) or len(html) > MAX_BYTES:
        raise ResultLinkError("Unsupported result index")
    p = _Links()
    try:
        p.feed(html)
        p.close()
    except Exception:
        raise ResultLinkError("Unsupported result index") from None
    result = []
    for label, attrs in p.links:
        link = _url(attrs, origin)
        if link:
            result.append((label, *link))
    return result


def _fetch(url):
    if url != HOME and _url({"href": url}, HOME) is None:
        raise ResultLinkError("Unexpected official index target")
    # JRADB posts a published menu token to accessS.html to list results.
    target, query = (url, None) if url == HOME else url.split("?", 1)
    req = Request(target, data=query.encode("ascii") if query else None, headers={"Accept": "text/html",
                               "User-Agent": "ARC-RACE-Owner/1.0 (public result link review)"})
    try:
        with build_opener(_NoRedirect).open(req, timeout=7) as response:
            if response.geturl() != target or "text/html" not in response.headers.get("Content-Type", "").lower():
                raise ResultLinkError("Unexpected official index response")
            raw = response.read(MAX_BYTES + 1)
            if len(raw) > MAX_BYTES:
                raise ResultLinkError("Official index too large")
            return decode_jra_html(raw, response.headers.get_content_charset())
    except ResultLinkError:
        raise
    except HTTPError as exc:
        if exc.code in (403, 429):
            raise JraSourceAccessDenied("Official result index denied server access") from None
        raise ResultLinkError("Official index unavailable") from None
    except Exception:
        raise ResultLinkError("Official index unavailable") from None


def resolve_result_link(day, track, race, *, today=None, fetch_html=None):
    """At most four index reads. Follow only explicit, uniquely scoped links.

    No automatic retries, unbounded crawling, third-party queries or
    fabricated tokens. Missing results remain pending.
    """
    try:
        requested = date.fromisoformat(day)
        now = today if today is not None else datetime.now(JST).date()
        if (requested.isoformat() != day or type(now) is not date
                or not now - timedelta(days=7) <= requested <= now
                or track not in OFFICIAL_TRACK_CODES or type(race) is not int
                or not 1 <= race <= 12):
            raise ValueError()
    except (TypeError, ValueError):
        raise ResultLinkError("Invalid result target") from None
    get = fetch_html or _fetch
    code, compact = OFFICIAL_TRACK_CODES[track], day.replace("-", "")
    visited = set()
    current = HOME
    for _ in range(4):
        visited.add(current)
        links = _links(get(current), current)
        exact, meeting, back, menu = set(), set(), set(), set()
        for label, url, token in links:
            if url in visited:
                continue
            match = OFFICIAL_CNAME.fullmatch(token)
            if match:
                venue, year, _, _, r, stamp = match.groups()
                if (venue, year, stamp) != (code, day[:4], compact):
                    continue
                if int(r) == race:
                    try:
                        _safe_identity(day, track, race, url)
                    except JraPublicProbeError:
                        continue
                    exact.add(url)
                elif re.fullmatch(r"(?:[1-9]|1[0-2])回" + re.escape(track) + r"(?:[1-9]|1[0-2])日", label):
                    meeting.add(url)
            elif current == HOME and label == "レース結果":
                menu.add(url)
            elif current != HOME and re.fullmatch(r"(?:[1-9]|1[0-2])回" + re.escape(track) + r"(?:[1-9]|1[0-2])日", label) and compact in token:
                meeting.add(url)
            elif current != HOME and label in ("レース選択へ戻る", "レース選択へ"):
                back.add(url)
        if exact:
            # Prefer desktop standard result route over venue-switch route
            # only when the single distinct standard URL exists.
            standard = {u for u in exact if "01sde01" in u}
            chosen = standard or exact
            if len(chosen) != 1:
                raise ResultLinkError("Ambiguous official result links")
            return next(iter(chosen))
        options = meeting or back or menu
        if len(options) != 1:
            break
        current = next(iter(options))
    raise ResultLinkError("Published result link not found")


def resolve_day_result_links(day, races, *, today=None, fetch_html=None):
    """Resolve selected races with a shared, request-local index cache.

    Maximum eight unique public index reads for the entire selected day.
    This does not read payout pages for every race, sign results, store
    forecasts or certify a settlement. Unresolved races remain explicit.
    """
    try:
        requested = date.fromisoformat(day)
        now = today if today is not None else datetime.now(JST).date()
        if (requested.isoformat() != day or type(now) is not date
                or not now - timedelta(days=7) <= requested <= now
                or not isinstance(races, list) or not 1 <= len(races) <= 36):
            raise ValueError()
        keys = []
        for row in races:
            if (not isinstance(row, dict) or set(row) != {"track", "race"}
                    or not isinstance(row["track"], str)
                    or row["track"] not in OFFICIAL_TRACK_CODES
                    or type(row["race"]) is not int or not 1 <= row["race"] <= 12):
                raise ValueError()
            keys.append((row["track"], row["race"]))
        if len(set(keys)) != len(keys) or len({track for track, _ in keys}) > 3:
            raise ValueError()
    except (TypeError, ValueError):
        raise ResultLinkError("Invalid day result targets") from None

    get = fetch_html or _fetch
    cache = {}

    def shared_get(url):
        if url not in cache:
            if len(cache) >= 8:
                raise ResultLinkError("Day index read budget exhausted")
            # Mark attempted pages even if they fail: no automatic retry.
            cache[url] = None
            cache[url] = get(url)
        if cache[url] is None:
            raise ResultLinkError("Day index unavailable")
        return cache[url]

    rows = []
    denied = False
    for track, race in keys:
        url = None
        if not denied:
            try:
                url = resolve_result_link(day, track, race, today=now,
                                          fetch_html=shared_get)
            except JraSourceAccessDenied:
                denied = True
            except ResultLinkError:
                pass
        rows.append({"track": track, "race": race,
                     "status": "link_found" if url else "pending",
                     "officialResultUrl": url})
    found = sum(row["status"] == "link_found" for row in rows)
    return {
        "version": "owner-jra-day-result-links-1", "date": day,
        "raceCount": len(rows), "linksFound": found,
        "pendingRaces": len(rows) - found, "indexReadCount": len(cache),
        "officialSourceAccess": "denied" if denied else "available_or_unchecked",
        "races": rows, "officialJraVerified": False,
        "settlementReady": False, "officialRoiPercent": None,
        "newJrdbRequests": 0, "changesExistingReceipts": False,
        "researchOnly": True,
    }
