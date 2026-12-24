"""Owner-private, authored ChatGPT comparison input. Not a model API or score.

A separately authored prior lesson and independent race-specific analysis may
challenge one first-place candidate. Never modify forecasts, receipts or stakes.
"""
import json
import re
from datetime import date, datetime
from zoneinfo import ZoneInfo

SCHEMA = "arc-owner-chat-alpha-v1"
PREFIX = "KEIBA_OWNER_CHAT_ALPHA_"
TRACKS = ("札幌","函館","福島","新潟","東京","中山","中京","京都","阪神","小倉")
FACTORS = ("training","recent","course_distance","pace","ground","pedigree",
           "draw_weight","jockey_trainer","rotation","body_weight")
CLOCK = re.compile(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]")
JST = ZoneInfo("Asia/Tokyo")


class ChatAlphaError(ValueError):
    pass


def _day(s):
    if not isinstance(s,str) or not re.fullmatch(r"20[0-9]{2}-[0-9]{2}-[0-9]{2}",s):
        raise ChatAlphaError("Invalid date")
    try:
        return date.fromisoformat(s)
    except ValueError:
        raise ChatAlphaError("Invalid date") from None


def _text(s):
    return (isinstance(s,str) and 1 <= len(s) <= 160
            and s.strip() == s and not any(ord(c) < 32 or c in "<>" for c in s)
            and not any(x in s.casefold() for x in ("http", "オッズ", "人気")))


def _numbers(a, field):
    return (isinstance(a,list) and 1 <= len(a) <= field
            and all(type(n) is int and 1 <= n <= field for n in a)
            and len(set(a)) == len(a))


def _tickets(first, second, third):
    return {(a,b,c) for a in first for b in second for c in third if len({a,b,c}) == 3}


def configured(settings):
    return (settings.get("KEIBA_RENDER_PRIVATE_ONLY") == "1"
            and settings.get("KEIBA_RENDER_PREVIEW_ONLY") != "1"
            and settings.get("GITHUB_ACTIONS") != "true"
            and any(isinstance(k,str) and re.fullmatch(PREFIX+r"20[0-9]{6}",k)
                    for k in settings))


def load_chat_alpha(settings, selected, *, now):
    """Exact-day, prestart-only projection. No external requests or persistence.

    Authored timestamps/lessons are not cryptographic proof. The live clock
    still excludes started races. Results and empirical efficacy stay unverified.
    """
    day = _day(selected)
    if not isinstance(now,datetime) or now.tzinfo is None or now.utcoffset() is None:
        raise ChatAlphaError("Invalid clock")
    local = now.astimezone(JST)
    if not 0 <= (day-local.date()).days <= 2:
        raise ChatAlphaError("Invalid comparison date")
    key = PREFIX + day.strftime("%Y%m%d")
    if not configured(settings) or key not in settings:
        return None
    try:
        raw = settings[key]
        if not isinstance(raw,str) or not 0 < len(raw.encode("utf-8")) <= 40000:
            raise ChatAlphaError("Invalid comparison size")
        data = json.loads(raw)
        if (type(data) is not dict or set(data) != {"schema","date","races"}
                or data["schema"] != SCHEMA or data["date"] != selected
                or not isinstance(data["races"],list) or len(data["races"]) > 36):
            raise ChatAlphaError("Invalid comparison set")
        seen, out = set(), []
        for r in data["races"]:
            if (type(r) is not dict or set(r) != {
                    "track","race","time","field","stage","observedAt","authoredAt",
                    "basis","promote","demote","factor","reason","reviewThrough","lesson"}
                    or r["track"] not in TRACKS or type(r["race"]) is not int
                    or not 1 <= r["race"] <= 12 or type(r["field"]) is not int
                    or not 3 <= r["field"] <= 18 or not isinstance(r["time"],str)
                    or not CLOCK.fullmatch(r["time"]) or r["stage"] not in ("preday","paddock")
                    or r["factor"] not in FACTORS or not _text(r["reason"]) or not _text(r["lesson"])
                    or _day(r["reviewThrough"]) >= day):
                raise ChatAlphaError("Invalid comparison row")
            coord = (r["track"],r["race"])
            if coord in seen:
                raise ChatAlphaError("Duplicate comparison race")
            seen.add(coord)
            if len({track for track,_ in seen}) > 3:
                raise ChatAlphaError("Too many venues")
            off = datetime.fromisoformat(selected+"T"+r["time"]+":00+09:00")
            if not isinstance(r["authoredAt"],str) or not re.fullmatch(
                    r"20[0-9]{2}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}\+09:00",r["authoredAt"]):
                raise ChatAlphaError("Invalid analysis time")
            authored = datetime.fromisoformat(r["authoredAt"])
            if (authored > local or authored >= off or not 0 <= (day-authored.date()).days <= 2
                    or _day(r["reviewThrough"]) >= authored.date()):
                raise ChatAlphaError("Analysis timing mismatch")
            if r["stage"] == "preday":
                if r["observedAt"] is not None:
                    raise ChatAlphaError("Invalid preday comparison")
            else:
                if not isinstance(r["observedAt"],str) or not CLOCK.fullmatch(r["observedAt"]):
                    raise ChatAlphaError("Invalid paddock time")
                observation = datetime.fromisoformat(selected+"T"+r["observedAt"]+":00+09:00")
                if not observation <= authored < off or not 2 <= (off-observation).total_seconds()/60 <= 30:
                    raise ChatAlphaError("Invalid paddock timing")
            b = r["basis"]
            if (type(b) is not dict or set(b) != {"first","second","third","points"}
                    or not all(_numbers(b[k],r["field"]) for k in ("first","second","third"))
                    or type(b["points"]) is not int or not 1 <= b["points"] <= 48
                    or type(r["promote"]) is not int or type(r["demote"]) is not int
                    or r["demote"] not in b["first"]
                    or r["promote"] in b["first"] or r["promote"] not in b["second"]
                    or any(n not in b["third"] for n in b["first"]+b["second"])):
                raise ChatAlphaError("Invalid comparison basis")
            before = _tickets(b["first"],b["second"],b["third"])
            first = [r["promote"] if n == r["demote"] else n for n in b["first"]]
            after = _tickets(first,b["second"],b["third"])
            if len(before) != b["points"] or len(after) != len(before) or before == after:
                raise ChatAlphaError("Comparison changes budget or no difference")
            if local < off:
                out.append({**r,"alternative":{"first":first,"second":b["second"][:],
                                               "third":b["third"][:],"points":b["points"]},
                            "changedTickets":len(after-before)})
    except (ValueError,TypeError,KeyError,UnicodeError,OverflowError):
        raise ChatAlphaError("Invalid authored comparison") from None
    return {"schema":SCHEMA,"date":selected,"races":out,"raceCount":len(out),
            "referenceOnly":True,"pastLessonVerified":False,"predictionReady":False,
            "formalScoreReady":False,"resultComparisonReady":False,
            "actualPurchase":False,"existingReceiptsChanged":False}
