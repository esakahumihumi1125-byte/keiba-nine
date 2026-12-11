"""Build a device-local entry memo for the owner to review in JRA net voting."""

HTML = """<details id="mPatPrep" class="bulk-box">
<summary>即PAT入力用メモ</summary>
<p class="muted">JRAで開催日・競馬場・レース・取消馬を確認し、点数と合計金額が一致してから確定してください。</p>
<p id="mPatStatus" class="muted" role="status"></p>
<label for="mPatMemo">入力用の買い目・点数・金額</label>
<textarea id="mPatMemo" rows="7" readonly spellcheck="false"></textarea>
<button id="mPatCopy" class="secondary" type="button" disabled>入力用メモをコピー</button>
<a href="https://jra.jp/" target="_blank" rel="noopener noreferrer">JRAネット投票を開く</a>
</details>"""

JS = r"""
;(function () {
 'use strict';
 const memo = $('mPatMemo'), status = $('mPatStatus'), copy = $('mPatCopy');
 if (!memo || !status || !copy) return;

 function updatePatMemo() {
   const race = readForm();
   const today = new Date(Date.now() + 9 * 60 * 60 * 1000).toISOString().slice(0, 10);
   const tickets = ticketsFor(first, second, third);
   memo.value = '';
   copy.disabled = true;
   if (!race || tickets.length < 1 || tickets.length > LIMIT) {
     status.textContent = 'レースを選び、3連単を1〜48点で作成してください。';
     return;
   }
   if (race.date < today) {
     status.textContent = '過去開催日の下書きです。';
     return;
   }
   if (!scratchStatus()) {
     status.textContent = '取消・除外の馬番メモと買い目を確認してください。';
     return;
   }
   memo.value = [
     race.date + ' ' + race.track + race.race + 'R｜3連単・フォーメーション',
     '1着：' + sorted(first).join('、'),
     '2着：' + sorted(second).join('、'),
     '3着：' + sorted(third).join('、'),
     tickets.length + '点 × 100円 ＝ ' + toYen(tickets.length * 100),
     '',
     '買い目（1着→2着→3着）',
     ...tickets.map(ticket => ticket.replaceAll('-', '→'))
   ].join('\n');
   copy.disabled = false;
   status.textContent = '入力用メモを作成しました。JRAで発売状況・締切を確認してください。';
 }

 const renderDraft = render;
 render = function () {
   renderDraft();
   updatePatMemo();
 };
 copy.onclick = async () => {
   updatePatMemo();
   const current = memo.value;
   if (!current) return;
   try {
     await navigator.clipboard.writeText(current);
     if (memo.value === current) status.textContent = '入力用メモをコピーしました。';
   } catch (_) {
     if (memo.value === current) {
       memo.focus();
       memo.select();
       status.textContent = '選択した入力用メモをコピーしてください。';
     }
   }
 };
 updatePatMemo();
})();
"""
