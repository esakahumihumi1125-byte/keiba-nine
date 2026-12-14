"""Read JRA meeting-report facts from a local, already downloaded PDF."""
import argparse
from datetime import date
import json
from pathlib import Path
import re
import unicodedata

from jra_result_report_links import VENUES

HEADER = re.compile(
    r"(?m)^([^\n]*?)\((20[0-9]{2})年\s*([1-9][0-9]?)(" + "|".join(VENUES) +
    r")\)\s*第([1-9][0-9]?)日\s*第([1-9][0-9]?)競走"
)
RACE_DATE = re.compile(r"[0-9]{5}\s*([0-9]{1,2})月\s*([0-9]{1,2})日")
POST = re.compile(r"(?m)^発走\s*([01]?[0-9]|2[0-3])時\s*([0-5][0-9])分(?:\s|\()")
POST_CHANGE_TAG = re.compile(r"〔\s*発走時刻の変更\s*〕")
POST_CHANGE = re.compile(
    r"発走時刻を\s*([01]?[0-9]|2[0-3])時\s*([0-5][0-9])分に変更。")
POST_DELAY = re.compile(r"発走時刻\s*([1-9][0-9]?)分遅延。")
PAYOUT = re.compile(r"(?m)^払戻金・\s*給付金[^\S\n]*$")
PAY_MARK = re.compile(r"(?m)(?:^|[ \t])3連単[ \t]+")
PAYOUT_END = re.compile(r"(?m)^(?:票数|5重勝)")
PAYOUT_VALUE = r"(?:[1-9][0-9]{0,2}(?:,[0-9]{3})+|[1-9][0-9]{2})"
PAYOUT_TOKEN = re.compile(r"[\x02-\x08\x0e-\x1f]+|" + PAYOUT_VALUE + r"円")
SPECIAL = re.compile(r"返還|取消|除外|同着|不成立|発売中止|特払")
TIME_OVER_RULE_EXEMPTION = "「タイムオーバーによる出走制限」の適用を除外"
REFUND_VOTES = re.compile(r"(?m)^3連単票数\s+差引計\s*[0-9]+\s*\(返還計\s*([0-9]+)\)")
NONSTARTER_STATUS = r"出走取消|競走除外|発走除外"
NONSTARTER_ROW = re.compile(
    rf"(?m)^[1-8][ \t]+([1-9]|1[0-8])[ \t]+([^ \t\n]+)[^\n]+"
    rf"[ \t]+\(({NONSTARTER_STATUS})\)[ \t]*$")
NONSTARTER_NOTICE = re.compile(
    rf"(?m)^〔(?P<status>{NONSTARTER_STATUS})〕[ \t]+"
    r"(?P<name>[^ \t\n]+?)号は、[^\n]+?(?P=status)。[ \t]*$")
# JRA meeting reports can exceed 2 MB. Keep the offline read bounded.
MAX_FILE_BYTES = 4 * 1024 * 1024


class ResultReportContentsError(ValueError):
    pass


def _comparison_timing(block, displayed):
    """Use the earliest time for signatures and the latest for result review."""
    if "発走時刻" not in block:
        return displayed, displayed, "no_adjustment_notice"
    notes = POST_CHANGE_TAG.sub("", block)
    changes = [f"{int(hour):02d}:{minute}" for hour, minute in POST_CHANGE.findall(notes)]
    delays = POST_DELAY.findall(notes)
    unexplained = POST_DELAY.sub("", POST_CHANGE.sub("", notes))
    if ("発走時刻" in unexplained or len(delays) > 1
            or len(POST_CHANGE_TAG.findall(block)) > len(changes)):
        return None, None, "unresolved_adjustment"
    earliest = min(displayed, *changes) if changes else displayed
    latest = max(displayed, *changes) if changes else displayed
    if delays:
        hour, minute = map(int, latest.split(":"))
        # When the delay notice does not state a base, wait until the
        # latest stated start plus the reported delay.
        hour, minute = divmod(hour * 60 + minute + int(delays[0]), 60)
        if hour >= 24:
            return None, None, "unresolved_adjustment"
        latest = f"{hour:02d}:{minute:02d}"
    return earliest, latest, "recognized_adjustment"


def _trifecta_amounts(chunk):
    headings = list(PAYOUT.finditer(chunk))
    if len(headings) != 1:
        return []
    payout = PAYOUT_END.split(chunk[headings[0].end():], maxsplit=1)[0]
    markets = list(PAY_MARK.finditer(payout))
    if len(markets) != 1:
        return []
    cells = payout[markets[0].end():]
    tokens = PAYOUT_TOKEN.findall(cells)
    if PAYOUT_TOKEN.sub("", cells).strip():
        return []
    amounts = [int(token[:-1].replace(",", "")) for token in tokens if token.endswith("円")]
    glyph_count = sum(len(token) for token in tokens if not token.endswith("円"))
    if not 1 <= len(amounts) <= 18 or glyph_count != 3 * len(amounts):
        return []
    if any(not 100 <= amount <= 1_000_000_000 for amount in amounts):
        return []
    return amounts


def _single_refund_candidate(block, votes):
    if votes is None or votes <= 0:
        return None
    runners = NONSTARTER_ROW.findall(block)
    notices = NONSTARTER_NOTICE.findall(block)
    if len(runners) != 1 or len(notices) != 1:
        return None
    number, name, status = runners[0]
    if notices[0] != (status, name):
        return None
    remaining = NONSTARTER_NOTICE.sub("", NONSTARTER_ROW.sub("", block))
    remaining = re.sub(r"\(返還計[ \t]*[0-9]+\)", "", remaining)
    if SPECIAL.search(remaining):
        return None
    return {"number": int(number), "status": status}


def parse_result_report_pages(pages, day, track):
    """Bind all 12 races to the expected date and venue before sharing facts."""
    try:
        selected = date.fromisoformat(day)
    except (TypeError, ValueError):
        raise ResultReportContentsError("Invalid report date") from None
    if selected.isoformat() != day or track not in VENUES:
        raise ResultReportContentsError("Invalid report identity")
    races = []
    meeting = None
    undecoded_pages = 0
    for text in pages:
        text = unicodedata.normalize("NFKC", text).replace("\r", "")
        headers = list(HEADER.finditer(text))
        if not headers and text.count("\ufffd") >= 20:
            undecoded_pages += 1
        for i, header in enumerate(headers):
            prefix = text[max(0, header.start() - 100):header.start()] + header[1]
            dates = list(RACE_DATE.finditer(prefix))
            year, cycle, venue, meeting_day, race = header.groups()[1:]
            if (not dates or tuple(map(int, dates[-1].groups())) != (selected.month, selected.day)
                    or int(year) != selected.year or venue != track
                    or int(race) != len(races) + 1 or int(race) > 12):
                raise ResultReportContentsError("Inconsistent PDF race identity")
            if meeting is not None and meeting != (cycle, meeting_day):
                raise ResultReportContentsError("Inconsistent meeting in PDF")
            meeting = (cycle, meeting_day)
            end = headers[i + 1].start() if i + 1 < len(headers) else len(text)
            block = text[header.end():end]
            times = POST.findall(block)
            if len(times) == 1:
                hour, minute = map(int, times[0])
                displayed = f"{hour:02d}:{minute:02d}"
                cutoff, not_before, timing = _comparison_timing(block, displayed)
            else:
                displayed = cutoff = not_before = None
                timing = "unresolved_displayed_post"
            refunds = REFUND_VOTES.findall(block)
            # Exemption from a future eligibility rule is unrelated to payouts.
            special_text = block.replace(TIME_OVER_RULE_EXEMPTION, "")
            special = SPECIAL.findall(special_text)
            row = {
                "race": int(race), "displayedPostTime": displayed,
                "prestartComparisonCutoff": cutoff, "comparisonNotBefore": not_before,
                "postTimeNoticeStatus": timing,
                "trifectaPayoutAmountsYen": _trifecta_amounts(block),
                "trifectaRefundedVotes": int(refunds[0]) if len(refunds) == 1 else None,
                "specialHandlingPossible": bool(special),
            }
            if special and set(special) == {"同着"}:
                row["deadHeatNoticeCount"] = len(special)
            refund_candidate = _single_refund_candidate(
                special_text, row["trifectaRefundedVotes"])
            if refund_candidate:
                row["trifectaRefundCandidate"] = refund_candidate
            races.append(row)
    if len(races) != 12 and undecoded_pages:
        raise ResultReportContentsError("PDF race text could not be decoded")
    if len(races) != 12:
        raise ResultReportContentsError("Incomplete PDF meeting")
    return {
        "date": day, "track": track, "races": races,
        "ticketCombinationsVerified": False, "refundsVerified": False,
        "settlementReady": False,
    }


def read_result_report_pdf(path, day, track, *, verify_combinations=False):
    """Decode a bounded local PDF. PDFium is needed only for the offline tool."""
    import pypdfium2

    with Path(path).open("rb") as source:
        data = source.read(MAX_FILE_BYTES + 1)
    if len(data) > MAX_FILE_BYTES:
        raise ResultReportContentsError("PDF report exceeds the 4 MiB size limit")
    if not data.startswith(b"%PDF-"):
        raise ResultReportContentsError("Invalid PDF header")
    try:
        with pypdfium2.PdfDocument(data) as pdf:
            if not 1 <= len(pdf) <= 12:
                raise ResultReportContentsError("Unexpected report page count")
            report = parse_result_report_pages(
                (page.get_textpage().get_text_bounded() for page in pdf), day, track)
    except pypdfium2.PdfiumError:
        raise ResultReportContentsError("PDF race text could not be decoded") from None
    if verify_combinations:
        import fitz
        from jra_result_report_combinations import add_legacy_trifecta_candidates

        try:
            add_legacy_trifecta_candidates(data, report)
        except fitz.FileDataError:
            raise ResultReportContentsError("PDF ticket combinations could not be decoded") from None
    return report


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("pdf")
    cli.add_argument("date")
    cli.add_argument("track", choices=VENUES)
    cli.add_argument("--verify-combinations", action="store_true")
    args = cli.parse_args()
    print(json.dumps(read_result_report_pdf(args.pdf, args.date, args.track,
                                            verify_combinations=args.verify_combinations),
                     ensure_ascii=False, indent=2))
