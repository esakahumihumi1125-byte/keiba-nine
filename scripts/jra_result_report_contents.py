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
PAYOUT = re.compile(r"(?m)^払戻金・\s*給付金[^\S\n]*$")
PAY_MARK = re.compile(r"(?m)(?:^|[ \t])3連単[ \t]+")
PAYOUT_END = re.compile(r"(?m)^(?:票数|5重勝)")
PAYOUT_VALUE = r"(?:[1-9][0-9]{0,2}(?:,[0-9]{3})+|[1-9][0-9]{2})"
PAYOUT_TOKEN = re.compile(r"[\x02-\x08\x0e-\x1f]+|" + PAYOUT_VALUE + r"円")
SPECIAL = re.compile(r"返還|取消|除外|同着|不成立|発売中止|特払")
MAX_FILE_BYTES = 2_000_000


class ResultReportContentsError(ValueError):
    pass


def _trifecta_amounts(chunk):
    heading = PAYOUT.search(chunk)
    if heading is None:
        return []
    payout = PAYOUT_END.split(chunk[heading.end():], maxsplit=1)[0]
    market = PAY_MARK.search(payout)
    if market is None:
        return []
    cells = payout[market.end():]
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
    for text in pages:
        text = unicodedata.normalize("NFKC", text).replace("\r", "")
        headers = list(HEADER.finditer(text))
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
            if len(times) != 1:
                raise ResultReportContentsError("Missing or ambiguous PDF post time")
            hour, minute = map(int, times[0])
            races.append({
                "race": int(race), "displayedPostTime": f"{hour:02d}:{minute:02d}",
                "trifectaPayoutAmountsYen": _trifecta_amounts(block),
                "specialHandlingPossible": bool(SPECIAL.search(block)),
            })
    if len(races) != 12:
        raise ResultReportContentsError("Incomplete PDF meeting")
    return {
        "date": day, "track": track, "races": races,
        "ticketCombinationsVerified": False, "refundsVerified": False,
        "settlementReady": False,
    }


def read_result_report_pdf(path, day, track):
    """Decode a bounded local PDF. PDFium is needed only for the offline tool."""
    import pypdfium2

    with Path(path).open("rb") as source:
        data = source.read(MAX_FILE_BYTES + 1)
    if len(data) > MAX_FILE_BYTES or not data.startswith(b"%PDF-"):
        raise ResultReportContentsError("Invalid PDF size or header")
    with pypdfium2.PdfDocument(data) as pdf:
        if not 1 <= len(pdf) <= 12:
            raise ResultReportContentsError("Unexpected report page count")
        return parse_result_report_pages(
            (page.get_textpage().get_text_bounded() for page in pdf), day, track)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("pdf")
    cli.add_argument("date")
    cli.add_argument("track", choices=VENUES)
    args = cli.parse_args()
    print(json.dumps(read_result_report_pdf(args.pdf, args.date, args.track),
                     ensure_ascii=False, indent=2))
