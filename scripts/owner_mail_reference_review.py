"""Owner-only comparison of GAS-attested 前情 and final reference archives.

An authenticated read of the owner's GAS deployment, which checks its own
local HMAC and pre-off storage timestamps. Render does not possess that
signing key. Validate the projection again, and never accept client tickets.
JRA result-page candidates are explicitly NOT certified official settlement.
"""
import hashlib
import json
import re
from datetime import date, datetime, timedelta
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

from owner_mail_bridge import bridge_enabled, BRIDGE_URL, BRIDGE_TOKEN, TRACKS
from jra_result_link_resolver import resolve_day_result_links, ResultLinkError
from jra_official_result_probe import (
    JST, probe_official_result_page, _safe_identity, JraPublicProbeError,
    JraSourceAccessDenied, JraRefundReviewRequired,
)
from owner_research79_archive_reference import _comparison, ArchiveReviewChanged

VERSION = "arc-mail-reference-review-batch-v1"
BATCH_SIZE = 4
KINDS = {"preday": ("referencePreday", "jrdb-preday-reference-locked"),
         "final": ("referenceFinal", "jrdb-final-reference-locked")}
_STAMP = re.compile(r"20\d{2}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z")
_SIG = re.compile(r"[a-f0-9]{64}")


class MailReferenceUnavailable(ValueError):
    """Bridge not yet enabled, unreachable, or inconsistent."""


def configured(settings):
    return (settings.get("KEIBA_RENDER_PRIVATE_ONLY") == "1"
            and settings.get("KEIBA_RENDER_PREVIEW_ONLY") != "1"
            and settings.get("GITHUB_ACTIONS") != "true"
            and bridge_enabled(settings))


def _day(day, now):
    if not isinstance(day, str) or not re.fullmatch(r"20\d{2}-\d{2}-\d{2}", day):
        raise ValueError("Invalid day")
    selected = date.fromisoformat(day)
    today = now.astimezone(JST).date()
    if not today - timedelta(days=7) <= selected <= today + timedelta(days=1):
        raise ValueError("Day outside review window")
    return selected


def _stamp(value):
    if not isinstance(value, str) or not _STAMP.fullmatch(value):
        raise MailReferenceUnavailable("Invalid archive timestamp")
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(JST)
    except ValueError:
        raise MailReferenceUnavailable("Invalid archive timestamp") from None


def _numbers(values, maximum, length=None):
    return (type(values) is list and 1 <= len(values) <= 18
            and (length is None or len(values) == length)
            and all(type(n) is int and 1 <= n <= maximum for n in values)
            and len(set(values)) == len(values))


def _tickets(formation, maximum):
    if (type(formation) is not dict or set(formation) != {"first", "second", "third", "points"}
            or not all(_numbers(formation[k], maximum) for k in ("first", "second", "third"))):
        raise MailReferenceUnavailable("Invalid archived formation")
    first, second, third = (formation[k] for k in ("first", "second", "third"))
    if (len(first) not in (1, 2) or len(second) < 3 or len(third) < 3
            or first != third[:len(first)] or second != third[:len(second)]):
        raise MailReferenceUnavailable("Invalid archived candidates")
    # Same bounded formation as the original GAS capture. Do not generate
    # alternative picks or let a client change the original stake.
    expected_first, expected_second = third[:2], third[:]
    def combinations(a, b):
        return {(x, y, z) for x in a for y in b for z in third if len({x, y, z}) == 3}
    if len(combinations(expected_first, expected_second)) > 48:
        expected_second = third[:3]
    if len(combinations(expected_first, expected_second)) > 48:
        expected_first = third[:1]
    tickets = combinations(first, second)
    if (first != expected_first or second != expected_second
            or type(formation["points"]) is not int
            or not 1 <= len(tickets) <= 48 or formation["points"] != len(tickets)):
        raise MailReferenceUnavailable("Invalid archived points")
    return tickets


def _adaptive_tickets(s, original, maximum, final):
    """Validate the signed projection; never calculate a replacement after off."""
    value = s["adaptive"]
    if ("index" not in s or type(value) is not dict
            or set(value) != {"version","formation"}
            or value["version"] != "arc-mail-adaptive-v1"):
        raise MailReferenceUnavailable("Invalid adaptive receipt")
    f = value["formation"]
    if (type(f) is not dict or set(f) != {"first","second","third","points"}
            or not all(_numbers(f[k], maximum) for k in ("first","second","third"))):
        raise MailReferenceUnavailable("Invalid adaptive formation")
    a,b,c = (f[k] for k in ("first","second","third"))
    rank = {h["number"]:h["index"] for h in s["index"]["horses"]}
    order = sorted(s["formation"]["third"],key=lambda n:-rank[n])
    if (c != order or len(a) not in (1,2,3) or len(b) < max(3,len(a))
            or a != c[:len(a)] or b != c[:len(b)]
            or any(n < len(c) and rank[c[n-1]] <= rank[c[n]] for n in (len(a),len(b)))):
        raise MailReferenceUnavailable("Invalid adaptive tiers")
    if len(a)==1 and (rank[c[0]] < 90 or rank[c[0]]-rank[c[1]] < 20
            or c[0] != s["formation"]["third"][0] or (final and c[0] not in s["paddock"])):
        raise MailReferenceUnavailable("Invalid single axis")
    tickets = {(x,y,z) for x in a for y in b for z in c if len({x,y,z})==3}
    if (type(f["points"]) is not int or f["points"] != len(tickets)
            or not 1 <= len(tickets) <= 48 or tickets == original):
        raise MailReferenceUnavailable("Invalid adaptive points")
    return tickets


def validate_archive_reply(raw, stage, day, *, now):
    kind, source = KINDS[stage]
    selected = _day(day, now)
    if (type(raw) is not dict or set(raw) != {"ok","schema","kind","date","receipts"}
            or raw["ok"] is not True or raw["schema"] != "arc-race-google-archive-v1"
            or raw["kind"] != kind or raw["date"] != day
            or type(raw["receipts"]) is not list or len(raw["receipts"]) > 36):
        raise MailReferenceUnavailable("Archive not available")
    seen, records = set(), []
    final = stage == "final"
    required = {"version","date","track","race","sourceKind","lockedAt","scheduledOffAt",
                "receivedAt","field","formation","referenceOnly","formalScoreReady",
                "officialJraVerified","actualPurchase"}
    if final:
        required.add("paddock")
    for item in raw["receipts"]:
        if (type(item) is not dict or set(item) != {"snapshot","signature"}
                or not isinstance(item["signature"], str) or not _SIG.fullmatch(item["signature"])):
            raise MailReferenceUnavailable("Invalid archive receipt")
        s = item["snapshot"]
        if (type(s) is not dict or set(s) - {"index","adaptive"} != required
                or s["version"] != "arc-mail-reference-receipt-v1"
                or s["date"] != day or s["sourceKind"] != source
                or s["referenceOnly"] is not True or s["formalScoreReady"] is not False
                or s["officialJraVerified"] is not False or s["actualPurchase"] is not False
                or s["track"] not in TRACKS or type(s["race"]) is not int or not 1 <= s["race"] <= 12):
            raise MailReferenceUnavailable("Invalid archive snapshot")
        key = (s["track"], s["race"])
        if key in seen:
            raise MailReferenceUnavailable("Duplicate archived race")
        seen.add(key)
        received, locked, off = (_stamp(s[k]) for k in ("receivedAt","lockedAt","scheduledOffAt"))
        if (not received <= locked < off or locked > now or off.date() != selected
                or (final and (received.date() != selected
                    or not 120 <= (off-received).total_seconds() <= 1800))
                or (not final and (selected-received.date()).days not in (1,2))):
            raise MailReferenceUnavailable("Archive capture time differs")
        field = s["field"]
        if not (final and field is None and "index" not in s) and (
                type(field) is not int or not 3 <= field <= 18):
            raise MailReferenceUnavailable("Invalid reference field")
        tickets = _tickets(s["formation"], field or 18)
        if final and not _numbers(s["paddock"], field or 18, 3):
            raise MailReferenceUnavailable("Invalid archived paddock")
        if "index" in s:
            idx = s["index"]
            method = "final-total-midrank-percentile-v1" if final else "preday-rating-midrank-percentile-v1"
            keys = {"method","horses","receivedAt"} if final else {"method","horses"}
            expected = sorted(s["formation"]["third"])
            if (type(idx) is not dict or set(idx) != keys or idx["method"] != method
                    or type(idx["horses"]) is not list or len(idx["horses"]) != len(expected)
                    or any(type(h) is not dict or set(h) != {"number","index"}
                           or type(h["number"]) is not int or h["number"] != n
                           or type(h["index"]) is not int or not 0 <= h["index"] <= 100
                           for n,h in zip(expected,idx["horses"]))):
                raise MailReferenceUnavailable("Invalid archived index")
            if final:
                ix = _stamp(idx["receivedAt"])
                if (ix > locked or abs((ix-received).total_seconds()) > 120
                        or not 120 <= (off-ix).total_seconds() <= 1800):
                    raise MailReferenceUnavailable("Invalid final index timestamp")
        record = {"track":s["track"], "race":s["race"], "lockedAt":locked,
                  "off":off,"tickets":tickets,"signature":item["signature"]}
        if "index" in s:
            record["rankIndex"] = {h["number"]: h["index"] for h in s["index"]["horses"]}
        if final:
            record["paddock"] = tuple(s["paddock"])
        if "adaptive" in s:
            record["adaptiveTickets"] = _adaptive_tickets(s,tickets,field or 18,final)
        records.append(record)
    if len({r["track"] for r in records}) > 3:
        raise MailReferenceUnavailable("Too many archived venues")
    return records


def read_reference_archives(settings, day, *, now, opener=urlopen):
    if not configured(settings):
        raise MailReferenceUnavailable("Mail archive bridge not configured")
    reports = {}
    for stage,(kind,_) in KINDS.items():
        body = {"action":"archive_read","token":settings[BRIDGE_TOKEN],"kind":kind,"date":day}
        request = Request(settings[BRIDGE_URL], data=json.dumps(body).encode("utf-8"),
                          headers={"Content-Type":"text/plain; charset=utf-8",
                                   "Accept":"application/json"}, method="POST")
        try:
            with opener(request, timeout=8) as response:
                data = response.read(250001)
            if len(data) > 250000:
                raise MailReferenceUnavailable("Archive reply too large")
            report = json.loads(data.decode("utf-8"))
        except (HTTPError, URLError, OSError, UnicodeError, ValueError):
            raise MailReferenceUnavailable("Archive bridge unavailable") from None
        reports[stage] = validate_archive_reply(report, stage, day, now=now)
    return reports


def _coverage_reason(candidate, tickets, matched):
    """Explain a validated result against a frozen ticket set, never reconstruct picks.

    Dead heats may have several valid podium orders; don't assign an arbitrary
    failure reason when those orders imply different explanations.
    """
    if matched:
        return "hit"
    all_horses = {n for ticket in tickets for n in ticket}
    first_horses = {ticket[0] for ticket in tickets}
    reasons = set()
    for row in candidate["trifectaCandidates"]:
        podium = row["ticket"]
        if not set(podium) <= all_horses:
            reasons.add("candidate_missing")
        elif podium[0] not in first_horses:
            reasons.add("winner_missing")
        else:
            reasons.add("order_missing")
    return reasons.pop() if len(reasons) == 1 else "multiple_results"


def _pool_coverage(candidate, tickets, paddock=None):
    """Retrospective capture of the actual podium by the sealed candidate pool.

    Only an unambiguous displayed podium is counted. No missing result is a
    loss, and no post-race change to the frozen formation is made.
    """
    podiums = candidate["trifectaCandidates"]
    if len(podiums) != 1:
        return None, None
    podium = set(podiums[0]["ticket"])
    pool = {n for ticket in tickets for n in ticket}
    covered = len(podium & pool)
    outside = sorted((podium & set(paddock)) - pool) if paddock is not None else None
    return covered, outside


ALLOCATION_VERSION = "arc-same-budget-allocation-1"


def _allocation_units(tickets, rank, cap):
    """Fixed hypothetical concentration with an exact 100-yen-unit budget.

    Lexicographic archived index of first/second/third; no result or odds
    enters the allocation. A score tie across different unit counts is held
    rather than broken by a horse number or the realized result.
    """
    ordered = sorted(tickets, key=lambda t: tuple(rank[n] for n in t), reverse=True)
    units = [min(cap, max(0, len(ordered)-i*cap)) for i in range(len(ordered))]
    for i in range(1, len(ordered)):
        if (units[i-1] != units[i] and
                tuple(rank[n] for n in ordered[i-1]) == tuple(rank[n] for n in ordered[i])):
            return None
    return dict(zip(ordered, units))


def _allocation_study(tickets, rank, podiums):
    # Called only on an ordinary, already checked result. No archived plan
    # is changed; only derived counts and hypothetical returns leave memory.
    def held(reason):
        return {"version": ALLOCATION_VERSION, "status": reason,
                "cap200": None, "cap300": None}
    if len(podiums) != 1:
        return held("multiple_results")
    if rank is None or any(n not in rank for t in tickets for n in t):
        return held("missing_index")
    allocations = [_allocation_units(tickets, rank, cap) for cap in (2, 3)]
    if any(a is None for a in allocations):
        return held("rank_tie")
    result = podiums[0]
    target, payout = tuple(result["ticket"]), result["payoutYen"]
    def summary(a):
        count = a.get(target, 0)
        return {"points": sum(v > 0 for v in a.values()),
                "candidateHit": count > 0, "candidateReturnedYen": count*payout}
    return {"version": ALLOCATION_VERSION, "status": "compared",
            "cap200": summary(allocations[0]), "cap300": summary(allocations[1])}


def _validate_allocation_study(plan, *, allow_multiple=False):
    # Old GAS replies intentionally remain supported. No raw result/odds or
    # inferred allocation is accepted from an arbitrary client.
    if "allocationStudy" not in plan:
        return
    a = plan["allocationStudy"]
    held = ("missing_index", "rank_tie", "multiple_results") if allow_multiple else ("missing_index", "rank_tie")
    if (type(a) is not dict or set(a) != {"version", "status", "cap200", "cap300"}
            or a["version"] != ALLOCATION_VERSION or a["status"] not in ("compared", *held)
            or plan["status"] != "candidate_compared"):
        raise MailReferenceUnavailable("Invalid allocation study")
    if a["status"] != "compared":
        if a["cap200"] is not None or a["cap300"] is not None:
            raise MailReferenceUnavailable("Invalid held allocation")
        return
    for key, cap in (("cap200", 2), ("cap300", 3)):
        v = a[key]
        if (type(v) is not dict or set(v) != {"points", "candidateHit", "candidateReturnedYen"}
                or type(v["points"]) is not int or v["points"] != (plan["points"]+cap-1)//cap
                or type(v["candidateHit"]) is not bool or type(v["candidateReturnedYen"]) is not int
                or v["candidateReturnedYen"] < 0
                or v["candidateHit"] != (v["candidateReturnedYen"] > 0)):
            raise MailReferenceUnavailable("Invalid allocation result")
        if v["candidateHit"]:
            base = plan["candidateReturnedYen"]
            if (not plan["candidateHit"] or not base or v["candidateReturnedYen"] % base
                    or not 1 <= v["candidateReturnedYen"]//base <= cap):
                raise MailReferenceUnavailable("Inconsistent equal-budget return")
    if plan["candidateHit"]:
        base = plan["candidateReturnedYen"]
        pair = tuple(a[k]["candidateReturnedYen"]//base for k in ("cap200","cap300"))
        possible = {tuple(min(cap,max(0,plan["points"]-i*cap)) for cap in (2,3))
                    for i in range(plan["points"])}
        if pair not in possible:
            raise MailReferenceUnavailable("Inconsistent same-ticket allocation")


def review_mail_reference_batch(settings, day, offset=0, *, revision=None, now=None,
                                read=None, resolve=None, probe=None):
    """One bounded slice of a two-stage day; each public result read once."""
    now = datetime.now(JST) if now is None else now
    selected = _day(day, now)
    if type(offset) is not int or not 0 <= offset < 36 or offset % BATCH_SIZE:
        raise ValueError("Invalid review offset")
    archives = (read or read_reference_archives)(settings, day, now=now)
    indexed = {stage:{(r["track"],r["race"]):r for r in archives[stage]} for stage in KINDS}
    coords = sorted(set(indexed["preday"]) | set(indexed["final"]),
                    key=lambda k:(TRACKS.index(k[0]),k[1]))
    if len(coords) > 36 or len({k[0] for k in coords}) > 3:
        raise MailReferenceUnavailable("Too many archived races")
    digest = hashlib.sha256(json.dumps([day,[(stage,k, indexed[stage][k]["signature"])
        for stage in KINDS for k in coords if k in indexed[stage]]],
        ensure_ascii=False,separators=(",",":")).encode("utf-8")).hexdigest()
    if revision is not None and revision != digest:
        raise ArchiveReviewChanged("Reference archive changed")
    if offset and offset >= len(coords):
        raise ValueError("Invalid review offset")
    batch = coords[offset:offset+BATCH_SIZE]
    targets = [{"track":k[0],"race":k[1]} for k in batch
               if any(k in indexed[s] and indexed[s][k]["off"] < now for s in KINDS)]
    links, denied, index_reads, result_reads = {}, False, 0, 0
    if targets:
        try:
            report = (resolve or resolve_day_result_links)(day,targets,today=now.astimezone(JST).date())
            if (type(report) is not dict or report.get("date") != day
                    or report.get("raceCount") != len(targets)
                    or type(report.get("races")) is not list or len(report["races"]) != len(targets)
                    or type(report.get("indexReadCount")) is not int
                    or not 0 <= report["indexReadCount"] <= 8):
                raise ResultLinkError("Invalid result links")
            index_reads = report["indexReadCount"]
            denied = report.get("officialSourceAccess") == "denied"
            expected = {(r["track"],r["race"]) for r in targets}
            for row in report["races"]:
                k = row["track"],row["race"]
                url = row.get("officialResultUrl")
                if k not in expected or k in links:
                    raise ResultLinkError("Result link identity differs")
                if row.get("status") == "link_found" and isinstance(url,str):
                    _safe_identity(day,*k,url)
                    links[k] = url
                elif row.get("status") == "pending" and url is None:
                    links[k] = None
                else:
                    raise ResultLinkError("Invalid result link")
        except JraSourceAccessDenied:
            denied = True
            links = {}
        except (ResultLinkError,JraPublicProbeError,KeyError,TypeError,ValueError):
            links = {}
    rows = []
    for k in batch:
        row = {"track":k[0],"race":k[1]}
        eligible = {}
        for stage in KINDS:
            r = indexed[stage].get(k)
            row[stage] = None if r is None else {
                "points":len(r["tickets"]),
                "status":"result_pending" if r["off"] < now else "race_not_started",
                "candidateHit":None,"candidateReturnedYen":None,"coverageReason":None,
                "podiumCovered":None,"paddockOutsidePodium":None}
            if r is not None and "adaptiveTickets" in r:
                row[stage]["adaptive"] = {
                    "points":len(r["adaptiveTickets"]),"status":row[stage]["status"],
                    "candidateHit":None,"candidateReturnedYen":None,"coverageReason":None}
            if r is not None and r["off"] < now:
                eligible[stage] = r
        rows.append(row)
        if not eligible:
            continue
        if denied:
            for stage in eligible:
                row[stage]["status"] = "source_access_pending"
            continue
        url = links.get(k)
        if not url:
            continue
        result_reads += 1
        try:
            candidate = (probe or probe_official_result_page)(url,day,*k)
        except JraSourceAccessDenied:
            denied = True
            for stage in eligible:
                row[stage]["status"] = "source_access_pending"
            continue
        except JraRefundReviewRequired:
            for stage in eligible:
                row[stage]["status"] = "refund_pending"
            continue
        except JraPublicProbeError:
            continue
        for stage,r in eligible.items():
            try:
                matched, amount = _comparison(candidate,day,*k,r["tickets"])
                shown = candidate.get("displayedPostTime")
                if not isinstance(shown,str) or not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d",shown):
                    row[stage]["status"] = "timing_pending"
                    continue
                displayed = datetime.fromisoformat(day+"T"+shown+":00+09:00")
                if not r["lockedAt"] < displayed < now:
                    row[stage]["status"] = "timing_pending"
                    continue
                covered, outside = _pool_coverage(candidate,r["tickets"],r.get("paddock"))
                row[stage].update(status="candidate_compared",candidateHit=matched>0,
                                  candidateReturnedYen=amount,
                                  coverageReason=_coverage_reason(candidate,r["tickets"],matched),
                                  podiumCovered=covered,paddockOutsidePodium=outside,
                                  allocationStudy=_allocation_study(r["tickets"],r.get("rankIndex"),
                                      candidate["trifectaCandidates"]))
                if "adaptiveTickets" in r:
                    alt_matched, alt_amount = _comparison(candidate,day,*k,r["adaptiveTickets"])
                    row[stage]["adaptive"].update(status="candidate_compared",
                        candidateHit=alt_matched>0,candidateReturnedYen=alt_amount,
                         coverageReason=_coverage_reason(candidate,r["adaptiveTickets"],alt_matched),
                        allocationStudy=_allocation_study(r["adaptiveTickets"],r.get("rankIndex"),
                            candidate["trifectaCandidates"]))
            except (JraPublicProbeError,ValueError,TypeError):
                continue
    # A pending or unavailable official source affects both sealed plans.
    for row in rows:
        for stage in KINDS:
            p = row[stage]
            if p and "adaptive" in p and p["status"] != "candidate_compared":
                p["adaptive"]["status"] = p["status"]
    return {"version":VERSION,"date":day,"offset":offset,"archiveRevision":digest,
        "archiveRaceCount":len(coords),"savedCounts":{s:len(indexed[s]) for s in KINDS},
        "nextOffset":offset+len(batch) if offset+len(batch)<len(coords) else None,
        "races":rows,"sourceAccess":"denied" if denied else "available_or_unchecked",
        "indexReadCount":index_reads,"resultReadAttempts":result_reads,
        "researchOnly":True,"officialJraVerified":False,"settlementReady":False,
        "actualPurchase":False,"changesExistingReceipts":False,"newJrdbRequests":0}


ALLOCATION_READINESS_SCHEMA = "arc-allocation-readiness-v1"


def _mail_sync_summary(value, now):
    # Older GAS revisions omit the heartbeat. Never infer trigger installation
    # or mail arrival from the existing successful-poll timestamp.
    if "mailLastCheck" not in value:
        return "legacy", None
    stamp = value["mailLastCheck"]
    if stamp is None:
        return "not_observed", None
    if (type(stamp) is not str
            or not re.fullmatch(r"20\d{2}-\d{2}-\d{2} (?:09|1[0-6]):[0-5]\d", stamp)):
        return "unconfirmed", None
    try:
        seen = datetime.strptime(stamp, "%Y-%m-%d %H:%M").replace(tzinfo=JST)
        current = now.astimezone(JST)
        age = current - seen
    except (ValueError, TypeError, OverflowError):
        return "unconfirmed", None
    if age < timedelta(0):
        return "unconfirmed", None
    if not 9 <= current.hour < 17:
        return "outside_window", stamp
    if age <= timedelta(minutes=5):
        return "recent", stamp
    return "stale", stamp


def read_allocation_readiness(settings, *, now=None, opener=urlopen):
    """Check the existing owner deployment and opt-in via a single private POST.

    No mail/Sheets/provider read or write, and never disclose credentials,
    deployment URL, response text, or individual records.
    """
    def report(status, requests, confirmed=False, mail_status=None, last_check=None):
        return {"version": ALLOCATION_READINESS_SCHEMA, "status": status,
                "mailSyncStatus": mail_status or ("not_configured" if not requests else "unconfirmed"),
                "mailLastCheck": last_check,
                "allocationVersion": ALLOCATION_VERSION if confirmed else None,
                "resultMailEnabled": (status == "ready") if confirmed else None,
                "bridgeRequests": requests, "gmailReads": 0 if confirmed or not requests else None,
                "archiveReads": 0 if confirmed or not requests else None,
                "writes": 0 if confirmed or not requests else None,
                "newJrdbRequests": 0, "researchOnly": True, "actualPurchase": False}
    if not configured(settings):
        return report("not_configured", 0)
    payload = {"action": "allocation_readiness", "token": settings[BRIDGE_TOKEN]}
    request = Request(settings[BRIDGE_URL], data=json.dumps(payload).encode("utf-8"),
                      headers={"Content-Type": "text/plain; charset=utf-8",
                               "Accept": "application/json"}, method="POST")
    try:
        with opener(request, timeout=8) as response:
            raw = response.read(4001)
        if len(raw) > 4000:
            raise ValueError()
        value = json.loads(raw.decode("utf-8"))
        required = {"ok", "schema", "allocationVersion", "resultMailEnabled", "gmailReads", "archiveReads", "writes"}
        if (type(value) is not dict or set(value) - {"mailLastCheck"} != required
                or value["ok"] is not True or value["schema"] != ALLOCATION_READINESS_SCHEMA
                or value["allocationVersion"] != ALLOCATION_VERSION
                or type(value["resultMailEnabled"]) is not bool
                or any(type(value[k]) is not int or value[k] != 0 for k in
                       ("gmailReads", "archiveReads", "writes"))):
            raise ValueError()
    except (HTTPError, URLError, OSError, UnicodeError, ValueError, TypeError, RecursionError):
        # A legacy revision, disabled connection, malformed answer or network
        # failure cannot be distinguished safely. Never claim confirmation.
        return report("unconfirmed", 1)
    mail_status, last_check = _mail_sync_summary(value, now or datetime.now(JST))
    return report("ready" if value["resultMailEnabled"] else "review_disabled", 1, True,
                  mail_status, last_check)


RESULT_MAIL_SCHEMA = "arc-mail-result-comparison-v1"

def read_mail_result_comparison(settings, day, *, now=None, opener=urlopen):
    """Explicit opt-in, full-day comparison calculated inside owner's GAS.
    This is not JRA settlement. No raw result, provider metrics or tickets.
    """
    now = now or datetime.now(JST)
    if not isinstance(day,str) or not re.fullmatch(r"20\d{2}-\d{2}-\d{2}",day):
        raise ValueError("Invalid review day")
    selected = date.fromisoformat(day)
    today = now.astimezone(JST).date()
    if not today-timedelta(days=366) <= selected <= today:
        raise ValueError("Invalid result mail date")
    if not configured(settings):
        raise MailReferenceUnavailable("Mail bridge unavailable")
    payload={"action":"mail_result_review","token":settings[BRIDGE_TOKEN],"date":day}
    request=Request(settings[BRIDGE_URL], data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type":"text/plain; charset=utf-8","Accept":"application/json"},method="POST")
    try:
        with opener(request, timeout=18) as response:
            data=response.read(80001)
        if len(data)>80000:
            raise ValueError()
        report=json.loads(data.decode("utf-8"))
    except (HTTPError,URLError,OSError,UnicodeError,ValueError):
        raise MailReferenceUnavailable("Result mail review unavailable") from None
    if (type(report) is not dict or set(report)!={"ok","schema","date","source","savedCounts","races"}
            or report["ok"] is not True or report["schema"]!=RESULT_MAIL_SCHEMA
            or report["date"]!=day or report["source"]!="jrdb_result_mail"
            or type(report["races"]) is not list or len(report["races"])>36
            or type(report["savedCounts"]) is not dict or set(report["savedCounts"])!=set(KINDS)):
        raise MailReferenceUnavailable("Result mail review not enabled or invalid")
    seen=set()
    counts={s:0 for s in KINDS}
    def validate_plan(p,outer=False):
        keys={"points","status","candidateHit","candidateReturnedYen"}
        # Older GAS deployments return only the original fields. New ones
        # may add a coarse category, never raw finish order or source data.
        allowed=keys | {"coverageReason","allocationStudy"} | ({"adaptive"} if outer else set())
        if (type(p) is not dict or not keys <= set(p) <= allowed
                or type(p["points"]) is not int or not 1<=p["points"]<=48
                or p["status"] not in ("candidate_compared","result_pending")):
            raise MailReferenceUnavailable("Invalid result mail plan")
        hit,returned=p["candidateHit"],p["candidateReturnedYen"]
        compared=p["status"]=="candidate_compared"
        if compared:
            if (type(hit) is not bool or type(returned) is not int or
                    not 0<=returned<=1_000_000_000 or returned%10 or
                    (hit and returned<100) or (not hit and returned!=0)):
                raise MailReferenceUnavailable("Invalid result mail amounts")
        elif hit is not None or returned is not None:
            raise MailReferenceUnavailable("Uncompared mail result")
        if "coverageReason" in p:
            reason=p["coverageReason"]
            allowed_reasons=("hit",) if hit is True else (
                "candidate_missing","winner_missing","order_missing")
            if ((compared and reason not in allowed_reasons)
                    or (not compared and reason is not None)):
                raise MailReferenceUnavailable("Invalid result mail coverage reason")
        _validate_allocation_study(p)
        if outer:
            if "adaptive" in p:
                validate_plan(p["adaptive"])
                if p["adaptive"]["status"]!=p["status"]:
                    raise MailReferenceUnavailable("Inconsistent result mail stage")
                if compared and hit and p["adaptive"]["candidateHit"] and returned!=p["adaptive"]["candidateReturnedYen"]:
                    raise MailReferenceUnavailable("Inconsistent result mail payout")
    for row in report["races"]:
        if (type(row) is not dict or set(row)!={"track","race","preday","final"}
                or row["track"] not in TRACKS or type(row["race"]) is not int or
                not 1<=row["race"]<=12 or (row["track"],row["race"]) in seen or
                all(row[s] is None for s in KINDS)):
            raise MailReferenceUnavailable("Invalid result mail race")
        seen.add((row["track"],row["race"]))
        hits=[]
        for stage in KINDS:
            p=row[stage]
            if p is None:
                continue
            counts[stage]+=1
            validate_plan(p,True)
            for plan in [p]+([p["adaptive"]] if "adaptive" in p else []):
                if plan["candidateHit"] is True:
                    hits.append(plan["candidateReturnedYen"])
        if len(set(hits))>1:
            raise MailReferenceUnavailable("Inconsistent race payout")
    if (len({k[0] for k in seen})>3 or any(type(report["savedCounts"][s]) is not int or
            report["savedCounts"][s]!=counts[s] for s in KINDS)):
        raise MailReferenceUnavailable("Invalid result mail totals")
    report["races"].sort(key=lambda r:(TRACKS.index(r["track"]),r["race"]))
    return {"version":RESULT_MAIL_SCHEMA,"date":day,"source":"jrdb_result_mail",
        "races":report["races"],"savedCounts":counts,
        "researchOnly":True,"officialJraVerified":False,"settlementReady":False,
        "actualPurchase":False,"changesExistingReceipts":False,"newJrdbRequests":0}
