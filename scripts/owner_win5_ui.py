"""Private WIN5 display shell; no unverified targets, new provider calls or storage changes."""
HTML = "<!doctype html><html lang=\"ja\"><head><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width,initial-scale=1,viewport-fit=cover\"><meta name=\"theme-color\" content=\"#09172b\"><meta name=\"apple-mobile-web-app-capable\" content=\"yes\"><title>ARC RACE｜WIN5</title><link rel=\"stylesheet\" href=\"/owner-win5.css\"></head><body><main><header class=\"arc-owner-brand\"><div><strong>ARC RACE</strong><small>OWNER</small></div><svg class=\"arc-horse-mark\" viewBox=\"0 0 144 100\" aria-hidden=\"true\" focusable=\"false\"><path d=\"M9 83C26 25 69 7 113 18M17 88C40 46 72 28 116 32\" fill=\"none\" stroke=\"#59baff\" stroke-width=\"4\" stroke-linecap=\"round\"/><path d=\"M75 54Q90 49 100 37L108 23L114 34L124 27L127 47L139 58Q143 64 136 72L123 76Q117 76 111 70L100 68Q94 77 93 90M100 37Q83 37 65 49Q78 48 90 44M94 43Q77 46 57 61Q78 59 88 53\" fill=\"none\" stroke=\"#a8dfff\" stroke-width=\"3.8\" stroke-linejoin=\"round\" stroke-linecap=\"round\"/><circle cx=\"126\" cy=\"57\" r=\"2\" fill=\"#fff\"/></svg><span>WIN5</span></header><div class=\"date-strip\">開催日・公式締切：未確認</div><section><h1>WIN5</h1><p class=\"status\" role=\"status\">自動予想は未配信です。JRA公式の対象5レース・締切が未確認のため、候補は表示していません。</p><table><thead><tr><th>対象</th><th>レース</th><th>1着候補</th></tr></thead><tbody><tr><th scope=\"row\">WIN 1</th><td>未確定</td><td>—</td></tr><tr><th scope=\"row\">WIN 2</th><td>未確定</td><td>—</td></tr><tr><th scope=\"row\">WIN 3</th><td>未確定</td><td>—</td></tr><tr><th scope=\"row\">WIN 4</th><td>未確定</td><td>—</td></tr><tr><th scope=\"row\">WIN 5</th><td>未確定</td><td>—</td></tr></tbody></table><div class=\"totals\"><div><small>合計点数</small><strong>—</strong></div><div><small>仮想金額</small><strong>—</strong></div></div><p class=\"muted\">購入機能はありません。 <a href=\"https://www.jra.go.jp/kouza/win5/info/racelist.html\" rel=\"noopener noreferrer\">JRA対象レース一覧</a></p></section><details><summary>以前のWIN5記録・管理</summary><p>旧画面の保存記録は別のサイトの端末内にあります。自動移行・削除はしていません。</p><a href=\"https://esakahumihumi1125-byte.github.io/keiba-nine/keiba-nine-beta51-feed-record.html#win5\" rel=\"noopener noreferrer\">旧WIN5記録を開く</a></details></main></body></html>"
CSS = "*{box-sizing:border-box}html{color-scheme:dark}body{margin:0;background:#09172b;color:#edf4ff;font:15px/1.6 system-ui,sans-serif}main{max-width:740px;margin:auto;padding:12px 13px 100px}a{color:#9bcfff}.arc-owner-brand{display:flex;align-items:center;gap:4px;padding:9px 8px;background:#0c1d32;border:1px solid #385675;border-radius:12px}.arc-owner-brand strong{display:block;white-space:nowrap;font:italic 800 clamp(23px,6.7vw,33px)/1.1 Georgia,serif;color:#75c2ff;letter-spacing:.025em}.arc-owner-brand small{display:block;letter-spacing:.18em;color:#a1c9eb;font-size:11px}.arc-horse-mark{width:65px;height:47px;min-width:32px;flex:0 1 65px;filter:drop-shadow(0 0 5px #287bc6)}.arc-owner-brand>span{margin-left:auto;color:#91d0ff;border:1px solid #385675;border-radius:6px;padding:3px 7px;font-size:12px;font-weight:800}.date-strip,section,details{background:#0e243a;border:1px solid #385675;border-radius:12px;padding:12px;margin:10px 0}.date-strip{font-size:14px;font-weight:750}h1{font-size:21px;margin:0 0 5px}p{margin:7px 0}.status,.muted,details p{font-size:13px;color:#bdcfe2}table{width:100%;border-collapse:collapse;margin:12px 0}th,td{text-align:left;padding:12px 5px;border-bottom:1px solid #385675}thead th{color:#a4c8e9;font-size:12px}tbody th{color:#78bfff}td{font-variant-numeric:tabular-nums}.totals{display:grid;grid-template-columns:1fr 1fr;gap:8px}.totals>div{background:#0a192b;padding:10px;border:1px solid #385675;border-radius:8px}.totals small{display:block;color:#a8bfd6}.totals strong{font-size:24px;color:#d8edff}summary{cursor:pointer;font-weight:700;color:#a4c8e9}"


def with_announced_schedule(page, schedule):
    """Only render strict date/track/race data from the server parser."""
    if schedule is None:
        return page
    from html import escape
    day = escape(schedule["date"])
    deadline = escape(schedule["announcedDeadline"] or "未確認")
    page = page.replace("開催日・公式締切：未確認",
                        f"対象日：{day} ／ 公表締切：{deadline}", 1)
    page = page.replace("自動予想は未配信です。JRA公式の対象5レース・締切が未確認のため、候補は表示していません。",
                        "JRA公表の対象レース予定です（変更あり）。正式な締切・出走馬・自動予想は未確認です。", 1)
    for r in schedule["races"]:
        page = page.replace("<td>未確定</td>",
                            f'<td>{escape(r["track"])} {int(r["race"])}R</td>', 1)
    return page


def with_schedule_days(page, schedules, selected=None):
    """Show only dates on the official list; never substitute an unknown date."""
    from html import escape
    if not schedules:
        return page
    from datetime import date
    dates = [item["date"] for item in schedules]
    chosen = selected if selected is not None else dates[0]
    schedule = next((item for item in schedules if item["date"] == chosen), None)
    page = with_announced_schedule(page, schedule)
    if schedule is None:
        page = page.replace("開催日・公式締切：未確認",
                            "選択日のWIN5対象レース：未確認", 1)
    links = []
    for day in dates:
        d = date.fromisoformat(day)
        label = f"{d.month}/{d.day}（{'月火水木金土日'[d.weekday()]}）"
        active = ' aria-current="date"' if day == chosen else ""
        links.append(f'<a href="/owner-win5?date={escape(day)}"{active}>{label}</a>')
    strip = '<nav class="win5-days" aria-label="WIN5発売予定日">' + "".join(links) + '</nav>'
    return page.replace("<section><h1>WIN5</h1>", strip + "<section><h1>WIN5</h1>", 1)


CSS += ".win5-days{display:flex;gap:6px;overflow-x:auto;padding:4px 0 8px}.win5-days a{flex:0 0 auto;padding:7px 10px;background:#0e243a;border:1px solid #385675;border-radius:8px;text-decoration:none;white-space:nowrap;font-weight:700}.win5-days a[aria-current=date]{background:#1762a4;border-color:#6dbdff;color:white}"
