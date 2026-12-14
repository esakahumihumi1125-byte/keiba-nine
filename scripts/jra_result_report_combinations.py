"""Cross-check trifecta glyphs against the podium in legacy JRA PDFs."""
from hashlib import sha256
from io import BytesIO
import re
import unicodedata

# Numeric outlines observed across the legacy 2026 JRA meeting reports.
# A new font variant must stay unresolved until checked against the podium.
OUTLINE_NUMBERS = {
    "eee0f1ad3deb1558f81c9a3806d1a1fc4443233cce819ab0c291e785f048de1f": 1,
    "2691debef22232aa80231d763d721fd67d5ead9fccb2bee600374d848e9dbcfe": 2,
    "927cd12f22e7d9de617f77b142d692f28680580fa30906453a269b882bc9f796": 3,
    "3f47ffc2a64d269b09c3d7c1d187d2ccb61492ce4dd13c15343c816d7de18e56": 4,
    "ea88685f51e223b226350b2e8a9fe4fafd4eceae350e4c195f04f6eed99370e7": 5,
    "f441e2970de9d628539b03586b447ce52b64d8fd1ff5a9d84ae8686d956a87d5": 6,
    "c93e62180ffee79de14d6e57e1d23d8fa1329604dc76f15bbb67a6f405b5ba38": 7,
    "0ff44f0241c730223e35fc60add4b02758efd8d1cdcbf09573e2bfd82c53193d": 8,
    "211cb93b5dcb6139c0b97ff1f99c2a1b11a6711dcaab612dbf3dd620e9ac4ec9": 9,
    "81d90b2e87c31da9f7237afd34ad8c15ed165e2cf6269650da96b8391496a894": 10,
    "567d0f521a3953e3d3e87133b1f998811a787df3e3072b8aa1e84a54ee9b5fa8": 11,
    "d8ce62ca62f64eafcce1417f905e9ee2c2091818065162da04e171fbe6966773": 12,
    "b14f8bb288e76fd7fdeadd6e3fbb0e14ff212f2bfe2834f7b100ec99c177501a": 13,
    "a21d31210762bff3eccc2ae59e61b2b00f76e34c5c025befcca4e99eb1fea9c0": 14,
    "0367e91db9fa6d24da764e1f92d1e8c738a58546854816973eaedcdfc7f29e21": 15,
    "ffdbd2cedbec1bcfb125b7829dedc016f60eb9bc438c6638e2c6f4d25bc72745": 16,
    "8c7b39005c912056bf89ec54ed1c0b25abd9216b1ce5b5ddee3461944c9f8416": 17,
    "0641b7e05678f662b5f6c468332edb5aba9d781dcebca9f8fd7ee4bb85da8577": 18,
}


def _compact(text):
    return "".join(unicodedata.normalize("NFKC", text).split())


def _font_codes(pdf, xref):
    from fontTools.cffLib import CFFFontSet
    from fontTools.pens.recordingPen import RecordingPen

    kind, encoding = pdf.xref_get_key(xref, "Encoding")
    if kind != "xref":
        return {}
    entries = re.search(r"/Differences\s*\[\s*2\s*((?:/[\w.]+\s*)+)\]",
                        pdf.xref_object(int(encoding.split()[0])))
    if entries is None:
        return {}
    cff = CFFFontSet()
    cff.decompile(BytesIO(pdf.extract_font(xref)[3]), None)
    glyphs = cff[cff.fontNames[0]].CharStrings
    table = {}
    for code, glyph in enumerate(re.findall(r"/([\w.]+)", entries[1]), 2):
        pen = RecordingPen()
        glyphs[glyph].draw(pen)
        table[code] = OUTLINE_NUMBERS.get(sha256(repr(pen.value).encode()).hexdigest())
    return table


def _verified_candidates(tickets, expected, amounts, expected_amounts):
    if (len(tickets) != len(expected)
            or amounts != expected_amounts
            or len(amounts) != len(tickets)
            or set(tickets) != expected
            or any(len(ticket) != 3 or len(set(ticket)) != 3
                   or any(type(n) is not int or not 1 <= n <= 18 for n in ticket)
                   for ticket in tickets)):
        return None
    return [{"ticket": list(ticket), "payoutYen": amount}
            for ticket, amount in zip(tickets, amounts)]


def _dead_heat_rows(order, marks, expected_count):
    """Return the finishing rows marked as tied with their previous row."""
    if (not 1 <= expected_count == len(marks)
            or len({number for _, number in order}) != len(order)):
        return None
    matched = set()
    for mark_y in marks:
        rows = [i for i, (row_y, _) in enumerate(order)
                if abs(row_y - mark_y) < 1.7]
        if len(rows) != 1 or rows[0] == 0 or rows[0] in matched:
            return None
        matched.add(rows[0])
    return matched


def _expected_trifectas(order, tied_rows):
    if len(order) < 3:
        return set()
    first, second, third = (number for _, number in order[:3])
    podium = (first, second, third)
    upper_ties = tied_rows & {1, 2, 3}
    if not upper_ties:
        return {podium}
    # Only a two-horse tie affecting the podium is supported.
    if upper_ties == {1}:
        return {podium, (second, first, third)}
    if upper_ties == {2}:
        return {podium, (first, third, second)}
    if upper_ties == {3} and 4 not in tied_rows and len(order) >= 4:
        return {podium, (first, second, order[3][1])}
    return set()


def _payout_yen(spans, x, y, tolerance):
    paid = sorted(
        (s["bbox"][0], _compact(s["text"])) for s in spans
        if x + 70 < s["bbox"][0] < x + 175 and abs(s["bbox"][1] - y) < tolerance
        and "FutoGo" in s["font"]
    )
    amount = "".join(value for _, value in paid)
    if re.fullmatch(r"(?:[1-9][0-9]{0,2}(?:,[0-9]{3})+|[1-9][0-9]{2})円", amount):
        return int(amount[:-1].replace(",", ""))
    return None


def _matches_refund_runner(spans, order, number_x, payout_y, candidate):
    # JRA's layout places this marker on the nonstarter's own row.
    # Keep separate stewards' notes and other columns out of the match.
    marks = [s["bbox"][1] for s in spans
             if 298 < s["bbox"][0] - number_x < 330
             and s["bbox"][1] < payout_y
             and _compact(s["text"]) == "(" + candidate["status"] + ")"]
    if len(marks) != 1 or len({number for _, number in order}) != len(order):
        return False
    matching = [(i, number) for i, (y, number) in enumerate(order)
                if abs(y - marks[0]) < 1.7]
    return (len(matching) == 1 and matching[0][0] >= 3
            and matching[0][1] == candidate["number"])


def _check_column(pdf, fonts, cache, spans, row):
    tie_count = row.get("deadHeatNoticeCount", 0)
    refund = row.get("trifectaRefundCandidate")
    expected_amounts = row["trifectaPayoutAmountsYen"]
    if (len(expected_amounts) not in (1, 2)
            or (row.get("trifectaRefundedVotes") is not None and refund is None)
            or (row["specialHandlingPossible"] and not (tie_count or refund))):
        return None
    labels = [s for s in spans if _compact(s["text"]) == "3連単"]
    if len(labels) != 1:
        return None
    x, y = labels[0]["bbox"][:2]
    symbols = sorted(
        (s for s in spans if abs(s["bbox"][0] - x - 28) < 2
         and abs(s["bbox"][1] - y) < 3 and "EdiF" in s["font"]),
        key=lambda s: s["bbox"][1])
    if (len(symbols) != len(expected_amounts)
            or any(len(symbol["text"]) != 3 for symbol in symbols)):
        return None
    if len(symbols) == 2 and symbols[1]["bbox"][1] - symbols[0]["bbox"][1] < 3:
        return None
    number_x = 28 if x < 420 else 438.4
    order = sorted(
        (s["bbox"][1], int(_compact(s["text"]))) for s in spans
        if abs(s["bbox"][0] - number_x) < 1.2 and s["bbox"][1] < y
        and "FutoMin" in s["font"] and re.fullmatch(r"[1-9]|1[0-8]", _compact(s["text"]))
    )
    if refund and not _matches_refund_runner(spans, order, number_x, y, refund):
        return None
    tied_rows = set()
    if tie_count:
        marks = [s["bbox"][1] for s in spans
                 if abs(s["bbox"][0] - number_x - 329) < 2
                 and s["bbox"][1] < y and _compact(s["text"]) == "同着"]
        tied_rows = _dead_heat_rows(order, marks, tie_count)
        if tied_rows is None:
            return None
    expected = _expected_trifectas(order, tied_rows)
    if len(expected) != len(symbols):
        return None

    tickets, amounts = [], []
    for symbol in symbols:
        refs = fonts.get(symbol["font"], set())
        if len(refs) != 1:
            return None
        xref = next(iter(refs))
        if xref not in cache:
            cache[xref] = _font_codes(pdf, xref)
        tickets.append(tuple(cache[xref].get(ord(c)) for c in symbol["text"]))
        # Preserve the single-row layout. With two rows, pair each amount
        # to its symbol's baseline, so an amount cannot be transferred.
        if len(symbols) == 1:
            amounts.append(_payout_yen(spans, x, y, 3))
        else:
            amounts.append(_payout_yen(spans, x, symbol["bbox"][1], 1.5))
    return _verified_candidates(tickets, expected, amounts, expected_amounts)


def add_legacy_trifecta_candidates(data, report):
    """Add read-only candidates after the other parser verified day and venue."""
    import fitz

    with fitz.open(stream=data) as pdf:
        if len(pdf) not in (6, 7) or len(report["races"]) != 12:
            return
        cache = {}
        for page_index, page in enumerate(pdf):
            if page_index >= 6:
                break
            if abs(page.rect.width - 842) > 2 or abs(page.rect.height - 595) > 2:
                continue
            columns = ([], [])
            headings = ([], [])
            for block in page.get_text("dict", flags=fitz.TEXTFLAGS_TEXT)["blocks"]:
                for line in block.get("lines", []):
                    spans = line["spans"]
                    if spans and line["bbox"][1] < 120:
                        heading = re.fullmatch(r"第([1-9]|1[0-2])競走",
                                               _compact("".join(s["text"] for s in spans)))
                        if heading:
                            headings[spans[0]["bbox"][0] >= 420].append(int(heading[1]))
                    for span in spans:
                        columns[span["bbox"][0] >= 420].append(span)
            fonts = {}
            for font in page.get_fonts():
                fonts.setdefault(font[3].split("+")[-1], set()).add(font[0])
            for side, spans in enumerate(columns):
                row = report["races"][page_index * 2 + side]
                row["trifectaTicketCandidate"] = None
                # Page position alone cannot bind the second parser's
                # payout and podium to the first parser's race.
                if headings[side] != [row["race"]] or row["prestartComparisonCutoff"] is None:
                    continue
                candidates = _check_column(pdf, fonts, cache, spans, row)
                if candidates:
                    if len(candidates) == 1:
                        row["trifectaTicketCandidate"] = candidates[0]
                    else:
                        row["trifectaTicketCandidates"] = candidates
                    refund = row.get("trifectaRefundCandidate")
                    if refund:
                        row["trifectaRefundHorseNumber"] = refund["number"]
                    if row.get("deadHeatNoticeCount") or refund:
                        row["specialHandlingPossible"] = False
