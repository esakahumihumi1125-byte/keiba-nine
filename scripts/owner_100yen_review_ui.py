"""Owner-only, read-only frozen 100-yen hypothetical review page.

Only derived statistics leave the server; no source rows, paid provider data,
purchase records, credentials or snapshots are saved by this UI.
"""
try:
    from .arc_owner_brand import horse_mark
except ImportError:  # Direct scripts-path imports in the private service.
    from arc_owner_brand import horse_mark

HTML = """<!doctype html><html lang="ja"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#09172b">
<title>ARC RACE｜100円仮想収支</title>
<link rel="stylesheet" href="/owner-100yen-review.css?v=20270102-factor-joint-daily"></head><body><main>
<header class="arc-owner-brand"><div><strong>ARC RACE</strong><small>OWNER</small></div>__ARC_OWNER_HORSE_MARK__<span>結果</span></header>
<div class="arc-date-strip"><label for="day">開催日</label><input id="day" type="date"><button id="load" type="button">表示</button><a class="arc-result-win5" href="/owner-win5">WIN5</a></div><p id="status" class="muted" role="status">開催日を選んで確認してください。</p>
<p class="arc-review-state">仮想収支（実購入ではありません）・未確認結果は集計対象外</p><p id="arcMailHeroStatus" class="muted arc-reference-hero-note" role="status"></p><section class="arc-total" id="arcReferenceHero" hidden>__ARC_OWNER_HERO_HORSE__<h2>本日の参考仮想収支</h2>
<div class="arc-reference-hero-controls"><label for="arcHeroPlan">集計対象</label><select id="arcHeroPlan"><option value="final-adaptive">直前・ARC可変案優先</option><option value="final-original">直前・JRDB原案</option><option value="preday-adaptive">前情・ARC可変案優先</option><option value="preday-original">前情・JRDB原案</option></select></div>
<div id="arcReferenceHeroSummary" class="summary"></div><p class="muted" id="arcReferenceHeroCoverage"></p><p class="muted arc-reference-hero-note">正式収支：未確定。参考値は確定・返還未確認。保存済み可変案がなければ同段階の原案を使用。</p><button type="button" id="arcReferenceHeroRefresh">参考照合を更新</button></section>
<section class="arc-total" id="arcOfficialHero">__ARC_OWNER_HERO_HORSE__<h2>本日の仮想収支</h2>
<div id="summary" class="summary"></div><p class="muted" id="coverage"></p><button type="button" id="arcOfficialHeroRefresh">保存済み参考予想を照合</button></section>
<button type="button" id="arcMailResultReview" class="arc-result-mail-button">JRDB成績メールで照合</button><section class="arc-race-results" aria-label="各レース"><div id="arcResultTracks" class="arc-result-tracks" role="group" aria-label="結果の競馬場を選ぶ"></div><div id="arcResultRacePicker" class="arc-result-race-picker" hidden><label for="arcResultRace">選択R</label><select id="arcResultRace"><option value="">全R</option></select></div><div id="races"></div></section><section class="arc-paddock-effect arc-method-analysis" id="arcMethodAnalysis" aria-labelledby="arcMethodHeading"><h2 id="arcMethodHeading">予想方法の比較</h2><div class="arc-method-controls"><button type="button" id="arcAnalysisDay" aria-pressed="true">選択日</button><button type="button" id="arcAnalysisWeek" aria-pressed="false">直近7日間</button><button type="button" id="arcAnalysisExtend" hidden disabled>次の7日を追加</button><button type="button" id="arcAnalysisExtend28" hidden disabled>次の28日を追加</button></div><div class="arc-method-filter"><label for="arcAnalysisTarget">目標期間</label><select id="arcAnalysisTarget"><option value="28">28日間</option><option value="90">90日間</option><option value="180">180日間</option><option value="365">365日間</option></select></div><p id="arcAnalysisRangeCoverage" class="muted" role="status">選択日を含む過去の日数。7日ずつ、または最大28日ずつ手動で取得します。</p><div class="arc-method-filter"><label for="arcAnalysisCohort">比較対象</label><select id="arcAnalysisCohort"><option value="paired">両段階を照合できた同一R</option><option value="strict">両段階に可変案がある同一R</option></select></div><p id="arcAnalysisStatus" role="status" class="muted">結果照合後、同じレースで比較できます。</p><div id="arcAnalysisTable"></div><p id="arcAnalysisNotes" class="muted"></p><details class="arc-failure-details" id="arcAllocationStudy"><summary>三連単・同額配分の比較（研究）</summary><div id="arcAllocationRows"></div><details id="arcAllocationLocalArchive" class="arc-failure-details"><summary>日別研究の端末保存・累計</summary><p class="muted">本人が保存を押したときだけ、過去の比較可能日の日別集計（件数・仮想金額）のみこの端末に保存します。馬番・買い目・結果原文・指数・認証情報は保存しません。同じ開催日は初回の集計を維持し、公式収支とは別です。端末変更・ブラウザデータ削除で消える場合があり、取得途中の画面そのものは復元しません。</p><button type="button" id="arcAllocationArchiveSave" disabled>取得済み日別集計を端末に保存</button><p id="arcAllocationArchiveStatus" class="muted" role="status">端末保存状況を確認中。</p><div id="arcAllocationArchiveRows"></div></details><p><a href="/owner-gmail-setup#allocationSetup">成績メール用GASの新版を確認</a></p><p class="muted">発走前の保存済み評価順（1着→2着→3着）だけで、固定組合せの上位から200円・300円を配分。元の点数×100円と各案の投資額は同じ。残額がある場合は100円または200円。配分境界の同点・指数なし・複数結果候補は保留。購入・配点・記録は変更しません。</p><p class="muted">同じ組合せを各100円でバラ買いしても結果は同一です。集中案は元の組合せの一部なので、的中率は元案を上回りません。回収率の優劣は実データで未検証です。</p></details><h3>敗因の自動集計</h3><div id="arcFailureBreakdown"></div><p class="muted">方式ごとの全保存Rを個別集計（上の同一R比較とは別）。ARCは可変案がないRでは原案を使用。未照合は不的中に含めません。</p><h3>原案→可変案の検証</h3><div id="arcChangeDiagnostics"></div><p class="muted">発走前に可変案が固定された同じRのみ。前情・直前は別集計。</p><h3>前情→直前の成績変動</h3><div id="arcStageTransitions"></div><p class="muted">上の同一R・期間・比較対象と同じ集計。直前の総合情報反映による結果の差であり、個別馬の点数・パドック単独の効果は判定できません。両段階不的中の分類は同じ・異なる・複数結果候補または未分類（分類確認不能）に分けます。分類が変わっても精度改善とは断定しません。</p><details class="arc-failure-details" id="arcStageTransitionDetails" hidden><summary>直前で変わったレース一覧</summary><div class="arc-method-filter"><label for="arcStageTransitionMethod">方式</label><select id="arcStageTransitionMethod"><option value="arc">ARC（可変案優先）</option><option value="jrdb">JRDB原案</option></select></div><div class="arc-method-filter"><label for="arcStageTransitionFilter">変動</label><select id="arcStageTransitionFilter"><option value="gained">外れ→的中</option><option value="lost">的中→外れ</option><option value="both_hit">両段階的中</option><option value="both_miss">両段階不的中</option><option value="coverage_resolved">候補馬漏れ解消</option><option value="coverage_lost">新たな候補馬漏れ</option><option value="all">全同一R</option></select></div><div class="arc-method-filter"><label for="arcStageCauseFilter">分類の変化</label><select id="arcStageCauseFilter" disabled><option value="all">すべて</option></select></div><p class="muted" id="arcStageTransitionStatus" role="status"></p><div id="arcStageTransitionRows"></div></details><details class="arc-failure-details" id="arcFailureDetails"><summary>分類別・レース一覧</summary><div class="arc-method-filter"><label for="arcFailureStage">段階</label><select id="arcFailureStage"><option value="final">直前</option><option value="preday">前情</option></select></div><div class="arc-method-filter"><label for="arcFailureFilter">分類</label><select id="arcFailureFilter"><option value="candidate_missing">ARC候補馬漏れ</option><option value="winner_missing">ARC 1着候補漏れ</option><option value="order_missing">ARC 2・3着候補漏れ</option><option value="original_only">JRDBのみ的中</option><option value="adaptive_only">ARCのみ的中</option><option value="unclassified">未分類</option><option value="all">全照合R</option></select></div><p id="arcFailureDetailStatus" class="muted" role="status"></p><div id="arcFailureDetailRows"></div></details><p class="muted">分類は候補構成と結果の差です。現在のメール固定記録は全馬10項目採点を含まないため、個別項目の良否や凡走原因は判定していません。</p><p class="muted">参考仮想収支・1点100円。予想方式は変更せず、同じRだけを比較。少数の成績から長期の優劣は判断しません。</p></section><section class="arc-paddock-effect" id="arcMailReferencePanel" data-auto-mail-reference="0" aria-labelledby="arcPaddockHeading"><h2 id="arcPaddockHeading">前情・直前の参考比較</h2><div class="arc-paddock-row"><span>前情の的中率（同一R）</span><strong id="arcMailPreHit">未集計</strong><div id="arcMailPreBar" class="arc-paddock-track" aria-hidden="true"></div></div><div class="arc-paddock-row"><span>直前の的中率（同一R）</span><strong id="arcMailFinalHit">未集計</strong><div id="arcMailFinalBar" class="arc-paddock-track" aria-hidden="true"></div></div><p id="arcMailPair" class="muted">両段階の発走前固定記録と結果が必要です。未集計は0%ではありません。</p><details id="arcMailArchiveCoverage" class="arc-failure-details" open><summary>前情・直前の保存漏れ確認</summary><p class="muted" id="arcMailArchiveCoverageStatus" role="status">固定記録の取得後に表示します。</p><div id="arcMailArchiveCoverageRows"></div></details><div id="arcMailSummary"></div><p id="arcMailStatus" class="muted" role="status">前情・直前の自動保存後に確認できます。</p><button type="button" id="arcMailReview">JRA結果ページで参考照合</button><details id="arcMailDetails" hidden><summary>レース別の参考照合</summary><div class="arc-method-filter"><label for="arcMailRaceFilter">絞り込み</label><select id="arcMailRaceFilter"><option value="all">すべて</option><option value="pending">照合保留あり</option><option value="result_pending">結果待ち</option><option value="refund_pending">返還保留</option><option value="source_access_pending">取得待ち</option><option value="timing_pending">時刻保留</option><option value="missing">片段階の固定記録未確認</option><option value="miss">不的中候補あり</option><option value="paired">前情・直前とも照合済み</option></select></div><p id="arcMailRaceStatus" class="muted" role="status"></p><div id="arcMailRows"></div></details><p class="muted">JRA結果ページまたは本人用JRDB成績メールを用いた1点100円の仮想比較です。確定・返還確認前の参考値で、正式収支とは混ぜません。直前には総合印の変更も含まれ、パドック単独の効果ではありません。</p></section>
<section id="integratedStudyPanel" class="arc-paddock-effect"><h2>10項目の研究・正式採点への進捗</h2>
<p id="integratedStudyStatus" role="status">端末の研究記録を確認します。</p>
<div id="integratedStudyRows"></div>
<p class="muted">配点は承認済み素点105を100に換算（個別丸め）。調教〜馬場は保存済み研究評価、血統〜馬体重は区分別の研究資料。件数は保存／全頭資料／比較可の順で、同じRの異なる種類を足しません。比較可はJRDB暫定照合済み・必要条件が確認できるものです。別々の取得時刻の記録を馬番構成で突き合わせるだけで、同一馬の独立確認までは行いません。正式100点・JRA公式照合・自動予想には未反映です。</p>
<details id="integratedStudyRaceDetail"><summary>選択日のR別・不足項目</summary><div id="integratedStudyRaces"></div></details>
<p id="integratedStudyPaddock" class="muted"></p>
<details id="integratedJraFactorDetails"><summary>JRA結果候補との項目別照合</summary>
<p class="muted" id="integratedJraFactorStatus" role="status">この画面内の参考比較は未実行です。</p>
<div id="integratedJraFactorRows"></div>
<p id="integratedJraFactorSavedStatus" role="status" class="muted">端末の署名付き研究分類を確認します。</p><div id="integratedJraFactorSavedRows"></div>
<p class="muted">同一馬番構成・発走時刻の候補のみ、研究評価の1着・連対・3着内件数をJRDB暫定成績と比較。サーバーで元の2記録の署名を確認した比較の分類・署名のみ、初回を端末に保存します。取得拒否や全頭照合不可は保存せず保留。保存後の署名は下の時系列検証で再確認できます。件数の一致は個々の着順・公式確定を証明しません。追加照会・正式採点への反映なし。</p>
<a href="#jraResultCandidatePanel" id="integratedJraFactorLink">JRAの結果ページを確認する</a></details>
</section>
<details class="arc-failure-details arc-factor-weight-panel" id="factorWeightPanel"><summary>10項目の配点検証（研究）</summary><p id="factorWeightStatus" role="status" class="muted">この端末の発走前研究採点と照合済み成績を確認します。</p><p class="muted">research-6の保存済みS/A/B/C評価を検証。正式仕様は承認済み素点105を100に換算した参考表示です。配点は変更しません。評価順一致率は同じRの1着馬または3着内馬とその他の馬を比べた割合（同点は半分、全同点は50%）。全頭評価・全頭照合のRのみ、各Rを同じ重みで集計します。的中率・勝率・最適配点ではありません。</p><div id="factorWeightRows"></div><p class="muted">比較件数の目安（暫定）：全頭照合30R・5開催日・評価差あり20R・後期間10R以上。到達しても配点の有効性は未確定です。前・後期間は照合済み開催日を古い順に2/3と残りに分けた記述比較で、独立検証ではありません。血統・枠斤量・馬体重の別研究は研究評価点に混ぜません。</p></details>
<details class="arc-failure-details" id="factorCalibrationPanel"><summary>10項目の時系列検証（採点校正・研究）</summary>
<p id="factorCalibrationStatus" role="status" class="muted">発走前研究評価と結果の取得時刻を確認します。</p>
<div id="factorCalibrationRows"></div>
<p class="muted">対象Rより前の開催日、かつ対象Rの発走前保存より前に照合した同じ頭数の成績のみ使用。同日・後日取得の成績は学習に使いません。評価帯ごと12頭・5R・2日以上を必要とし、頭数だけの基準で12頭分の平滑化を行う暫定方式です。</p>
<p class="muted">3着内の二乗誤差（Brier）を全頭・各R等重みで比較。小さいほど良く、改善幅は頭数基準の誤差−研究評価の誤差。10R・3日未満は誤差を表示しません。30R・5日・評価差20Rは件数目安にすぎません。過去時点の保存済みモデル予測ではなく再計算による研究です。JRDB暫定照合・保存後の署名再検証なし。正式採点・勝率・買い目や配点には不使用。</p>
</details>
<details class="arc-failure-details" id="signedCalibrationPanel"><summary>署名確認済みの時系列検証（評価項目比較・個別検証）</summary>
<p class="muted">端末内の既存研究記録を本人専用サーバーで再検証します。追加のJRDB・JRA取得、保存・変更なし。</p>
<button type="button" id="signedCalibrationVerify">保存記録の署名を確認して比較</button>
<p id="signedCalibrationStatus" role="status" class="muted">未実行。署名確認後のみ表示します。</p>
<div id="signedCalibrationRows"></div>
<p class="muted">項目間の同一R比較：固定の2・5・7項目グループごとに、全対象項目が全頭評価済みの同一Rだけを学習・比較。過去日・対象の保存前に照合・同頭数・評価帯12頭/5R/2日以上を全項目で共通に満たすことが必要。各項目の自由4段階率（12頭平滑化）による1着・3着内の二乗誤差と評価順一致度を同一Rで比較。日別の調教との比較も表示します。10R・3日未満は数値保留。グループ間の件数・誤差は直接比較できません。血統・枠斤量・馬体重は別の研究資料で、採点未実施のためこの比較外。単独の評価の区別力であり、他項目との重複・因果関係・最適配点や的中率の証明ではありません。正式採点変更なし。</p>
<p class="muted">コース・距離：既存の距離コード由来の研究評価に、同時刻・同馬番構成で署名確認できた枠斤量研究のコース条件を接続。過去日・発走前取得・同頭数かつ署名確認済みの資料のみ。芝ダートと固定距離帯、さらに競馬場・距離・回りを一致させた条件を別々に、全条件の評価帯モデルと同じRで比較。評価帯12頭・5R・2日以上、12頭平滑化、二乗誤差は10R・3日以上。内外回り・クラス・馬の能力・実際の同コース過去成績は未調整。正式採点・買い目への反映なし。</p>
<p class="muted">近走：最大直近3走の加重IDMに基づく既存の研究評価。S→A→B→Cの順が実績に合うか、過去日・事前取得・同頭数の資料で自由な4段階率と順序制約ありの率を同一の後日Rで比較します。評価帯12頭・5R・2日以上、12頭平滑化、誤差は10R・3日以上。異なる評価帯同士の1着・3着内の区別率はレース等重みで、同評価や比較不能Rを除き10R・3日以上。着差・相手関係・個々の上昇度や1走評価と複数走評価の区別はこの保存記録からはできません。正式採点・買い目に反映しません。</p>
<p class="muted">馬場：同時保存の署名付き事前馬場（良・稍重・重・不良）のみ。芝ダート・距離帯・頭数を揃え、全馬場の評価帯と同馬場の評価帯を同じ後日Rで比較。他馬場の資料も各対象評価帯で12頭・5R・2日以上必要。未確認・事後の馬場は使用しません。馬場変更・競馬場・クラス・馬の能力等は未調整で、個々の馬の道悪適性や正式採点の証明ではありません。</p>
<p class="muted">展開・脚質：評価帯別の再計算率と、全馬の1着合計を1頭・3着内合計を3頭に整合させた同じ研究モデルを比較。1着の率は3着内の率以下に制約。過去日・発走前取得・同頭数の資料のみで各評価帯12頭・5R・2日以上、12頭平滑化。二乗誤差が小さいほど良い。最高評価帯の成績は全同点Rを除外して頭数基準と比較。誤差・最高評価帯の率は各10R・3日以上で仮表示。実際のペース・脚質位置や勝率の確定ではなく、コース等未調整。正式採点・買い目には反映しません。</p>
<p class="muted">調教：既存のS/A/B/C評価とS+A・B+Cの2段階を同じRで比較。頭数だけの基準も併記。過去開催・同頭数かつ発走前に照合済みの資料限定。評価帯ごと12頭・5R・2日以上、12頭分を頭数基準に平滑化。1着・3着内の二乗誤差が小さいほど良い。4段階の改善幅は2段階の誤差−4段階の誤差。着順・馬名の追加保存なし。コース・クラス等は未調整で、正式な勝率や採点ではありません。</p>
<p class="muted">学習は署名確認済みのJRDB暫定成績（過去日・対象の保存前に取得・同頭数）のみ。JRA候補との一致分類は事後に選ぶ比較対象の条件だけに使用し、学習には用いません。対象が偏る可能性があります。一致は評価帯別件数の一致で、個々の着順や公式確定の証明ではありません。誤差は10R・3日以上で表示。正式採点・配点・予想に反映しません。</p>
</details>
<details class="arc-review-admin"><summary>集計詳細・照合・設定</summary><div class="weekend-actions">
<button id="recentSaturday" type="button">直近の土曜を確認</button>
<button id="recentSunday" type="button">直近の日曜を確認</button>
</div><div id="summaryDetail" class="summary"></div><section><h2>買い目・検証詳細</h2><div id="raceDetail"></div></section><section id="arcReferencePanel" data-auto-reference="0"><h2>固定研究記録の結果参考照合</h2>
<p class="muted">配点79点分の固定済み研究記録のみ。正式収支とは別集計です。結果が取得できない場合は保留します。</p>
<p class="muted" id="archive79Status" role="status"></p>
<button type="button" id="archive79Review">参考照合を再確認</button></section>
<p class="muted">直近の土日ボタンは日付選択と保存済み記録の再表示だけ。変則開催は日付を選んでください。新しいJRDBの有料照会や予想・購入はしません。</p>
<p class="muted">端末内だけの固定記録は、別端末・ブラウザでは見られない場合があります。<a href="/owner-backup">発走前記録のバックアップ・復元</a></p>
<nav><a href="/owner-jrdb-day-research">全R研究へ</a></nav>
<p class="notice"><strong>実購入・実際の払戻ではありません。</strong>
発走前に保存・固定された買い目のみ1点100円で仮購入した計算です。
公式結果を独立確認できないレースは「結果待ち」のまま保留し、
投資額・回収率の確定値に混ぜません。過去の買い目を後から作ったり変更したりしません。</p>
<section><h2>発走前予想の検証状況</h2>
<p id="accuracyCoverage" class="muted" role="status"></p></section>
<section><h2>競馬場別</h2><div id="venue"></div></section>
<section><h2>発走前保存の確認</h2>
<button type="button" id="archiveConnectionCheck">2項目・79点の発走前保存を確認</button>
<p class="muted" id="archiveConnectionResult" role="status"></p></section>
<div id="research79Index"></div>
<section><h2>JRDB暫定着順との参考比較（任意）</h2>
<p class="muted">発走前に固定したサーバー署名付き3連単だけを、JRDBのレース後暫定着順と比較します。押したときだけJRDB成績を最大1回取得。JRA公式の的中判定・払い戻し・100円仮想収支とは完全に別です。同着・取消・不完全資料は判定保留にします。</p>
<button id="provisionalCheck" type="button">固定3連単とJRDB暫定着順を参考照合</button>
<p id="provisionalStatus" class="muted" role="status">まだ照合していません。自動で成績APIは呼びません。</p>
<div id="provisionalRaces"></div></section>
<section id="factorOutcomePanel"><h2>項目別の採点検証（研究用）</h2>
<p class="muted">上の「固定3連単とJRDB暫定着順を参考照合」と同じ成績取得で集計します。追加JRDB照会は0回。発走前の研究採点が保存された全頭一致レースのみ。1着率・連対率・3着内率は実測頭数に対する参考値で、正式100点採点やJRA公式照合ではありません。</p>
<p id="factorOutcomeStatus" class="muted" role="status">端末の研究採点記録を確認します。</p>
<details id="factorSampleCoveragePanel" class="arc-failure-details"><summary>検証対象の偏り・照合範囲</summary>
<p class="muted">この端末に発走前保存した研究記録を分母に、全頭照合済みの件数を比較。JRA全開催数は分母に含めません。構成差は照合済みの割合から保存済みの割合を引いた値（ポイント）で、偏りの有無を断定する統計検定ではありません。</p>
<div id="factorSampleCoverageRows"></div></details>
<div id="factorOutcomeSelected"></div><div id="factorOutcomeAll"></div>
<details id="factorContributionPanel" class="arc-failure-details"><summary>評価項目を1つずつ外した比較（今回照合のみ）</summary>
<p class="muted">発走前に固定したresearch-6の研究点で、全頭評価済みの同一Rを2・5・7項目別に比較。全項目合計と単独・1項目除外を比較します。1着馬／3着内馬とその他の馬との評価順一致（各R等重み、同点は半分）。10R未満は数値保留。今回のJRDB暫定成績だけの記述比較・正式配点や最適化ではありません。旧保存成績の周辺集計から馬別結果を逆算しません。追加取得なし。この単日表示とは別に、下の匿名日別集計のみ条件を満たせば保存します。</p>
<div id="factorContributionRows"><p class="muted">次の通常照合時に結果を表示します。</p></div></details><details id="factorJointDailyPanel" class="arc-failure-details"><summary>2項目の高評価組合せ・実測成績（今回照合）</summary><p class="muted">同じJRDB暫定成績取得で、調教×近走、コース距離×展開脚質、展開脚質×馬場を集計。発走前の全頭評価があり、両方S/A・片方だけS/A・両方B/Cの3群が揃うRの実測件数と、10R以上の場合は各R等重みの割合を表示します。今回の照合分のみで将来の勝率ではありません。馬名・馬番・着順は新規保存しません。匿名の日別集計のみ下のボタンで任意保存できます。</p><div id="factorJointDailyRows"><p class="muted">次の通常照合時に結果を表示します。</p></div>
<button id="factorJointDaySave" type="button" disabled>今回の日別匿名集計を端末に保存（初回のみ）</button>
<p id="factorJointDayStatus" class="muted" role="status">通常照合後に保存できます。</p></details>
<details id="factorJointArchivePanel" class="arc-failure-details"><summary>2項目の実測成績・複数開催日比較（署名確認）</summary>
<p class="muted">任意保存した各日を署名確認後に集計します。競馬場・芝／ダート・距離帯・発走前馬場状態別も比較。新形式は出走頭数・明記クラス別も蓄積。旧形式は取得済み条件のみ。初回保存のみ・上限180日（端末容量による）。全固定Rが発走予定時刻を過ぎても未照合が残る場合があります。未照合Rは成績に含めず、暫定結果の訂正は自動反映しません。</p>
<p id="factorJointArchiveStatus" role="status" class="muted">保存記録を確認します。</p>
<button id="factorJointArchiveVerify" type="button" disabled>保存集計の署名を確認して累計比較</button>
<div id="factorJointArchiveRows"></div>
<p class="muted">組合せ・各条件ごとに3群共通10R以上、3開催日以上で各R等重みの割合を表示。発走前の同一署名資料がない距離・馬場は保留。頭数は4〜7・8〜12・13〜18頭。クラスは発走前のJRDB番組名に明記された区分のみ（JRA公式未確認）。名前だけの競走は保留。条件別は独立集計で、条件間の因果関係は示しません。研究用の記述比較で、正式採点・勝率予測・回収率ではありません。追加データ取得・サーバー保存なし。</p></details>
<details id="factorContributionArchivePanel" class="arc-failure-details"><summary>項目寄与の複数開催日比較（署名確認）</summary>
<p class="muted">通常照合で対象の全固定Rが発走予定時刻を過ぎた後、比較可能な日別集計を端末に初回のみ保存。主要5項目は競馬場・芝ダート・距離・発走前馬場状態・出走頭数・明記クラス別に単独と除外差を比較。署名確認後は開催日順の前半・後半も比較できます。未照合・未評価のRは区別します。馬名・馬番・着順・オッズは新規保存しません。対象は保存済み固定Rで、JRA全開催とは異なります。暫定結果の訂正は自動反映しません。</p>
<p id="factorContributionArchiveStatus" role="status" class="muted">保存記録を確認します。</p>
<button id="factorContributionArchiveVerify" type="button">保存集計の署名を確認して累計比較</button>
<div id="factorContributionArchiveRows"></div>
<p class="muted">同じ範囲で比較できる各Rを等重みで加算。各グループ10R・3開催日未満は数値保留。同点評価は半分一致として扱い、単独の同点率も表示します。研究6の固定配点での記述比較で、正式採点・勝率・回収率・最適配点を示しません。追加の有料データ取得やサーバー保存はありません。端末内の上限180日（端末容量による）。</p></details></section>
<section id="drawOutcomePanel"><h2>枠・斤量の同条件研究</h2>
<p class="muted">発走前の枠区分と同じレース内の相対斤量を、上の固定3連単の参考照合と同じJRDB成績で比較。追加照会0回。競馬場・芝ダート・距離・回り・馬場・頭数別に集計。クラス・馬の能力等は未調整で、正式採点・有利不利の断定ではありません。</p>
<p id="drawOutcomeStatus" class="muted" role="status">この端末の枠・斤量研究記録を確認します。</p><div id="drawOutcomeGroups"></div><details id="drawCalibrationPanel" class="arc-failure-details"><summary>枠・斤量の後日検証（署名確認）</summary>
<button id="drawCalibrationVerify" type="button">保存記録で予測誤差を比較</button>
<p id="drawCalibrationStatus" class="muted" role="status">未実行。署名確認後のみ表示します。</p>
<div id="drawCalibrationRows"></div>
<p class="muted">過去の開催日かつ対象の発走前保存より前に取得した成績のみ。競馬場・芝ダート・距離・回り・頭数が一致する資料と、さらに事前馬場が一致する資料を別々に比較します。馬場を区別しない比較は参考です。各区分に12頭・5R・2日以上、頭数基準で12頭分の平滑化。1着・3着内の二乗誤差は小さいほど良く、10R・3日未満は保留。30R・5日・評価差20Rは件数目安のみ。能力・クラス等は未調整で、正式な勝率・採点・買い目ではありません。追加照会・記録保存なし。</p>
</details></section>
<section id="bodyStudyPanel"><h2>馬体重・前走比の同条件研究</h2>
<p class="muted">発走前の馬体資料確認で保存した区分を、上の固定3連単の参考照合と同じJRDB成績で比較（追加照会0回）。競馬場・芝ダート・距離・回り・頭数別。馬場・クラス・性齢・能力・発表時刻は未調整・未確認。区分の境界は研究用で、正式採点や好走の断定ではありません。</p>
<p id="bodyStudyStatus" class="muted" role="status">この端末の馬体研究記録を確認します。</p><div id="bodyStudyGroups"></div></section>
<section id="paddockStudyPanel"><h2>パドック情報の同条件研究</h2>
<p class="muted">発走前に全出走馬の数値資料が揃ったレースだけ、同一R内の相対低値・中間・高値帯（同値は同区分）を保存し、上の固定3連単参考照合と同じJRDB成績で比較します。追加照会0回。競馬場・芝ダート・距離・回り・頭数別。指数の意味・発表時刻・馬場・クラス・馬の能力等は未確認・未調整で、高値が好走を意味するとは限りません。正式採点なし。</p>
<p id="paddockStudyStatus" class="muted" role="status">この端末のパドック研究記録を確認します。</p><div id="paddockStudyGroups"></div></section>
<section id="rotationStudyPanel"><h2>ローテーションの間隔別研究</h2>
<p class="muted">発走前に固定した前走間隔区分と完全なJRDB暫定成績を同時照合。原日付や馬IDは保存せず、追加照会0回。同条件の最低10R・30走以上で頻度を表示し、頭数だけの3着内基準も併記します。能力差・クラス・馬の反復・休養の良否は未調整。独立したJRA照合、保存後の署名再検証、正式採点は未実施。</p>
<p id="rotationStudyStatus" class="muted" role="status">この端末のローテ研究記録を確認します。</p><div id="rotationStudyGroups"></div></section>
<section id="staffCohortStudyPanel"><h2>騎手・厩舎の匿名研究記録</h2>
<p class="muted">発走前の匿名化した登録コードとJRDB暫定成績の件数のみをこの端末に保存。既存の固定3連単参考照合と共通の取得で追加照会0回。成績側の馬・騎手・調教師コードが全て一致したRと登録のみのRを区別し、不一致は保留。最低件数は10R・30走・20頭。原情報・確定着順は保存しません。独立したJRA照合・馬の能力やクラス補正・署名再検証・正式採点は未実施。</p>
<p id="staffCohortStudyStatus" class="muted" role="status">この端末の騎手・厩舎研究記録を確認します。</p><div id="staffCohortStudyGroups"></div></section>
<section id="pedigreeStudyPanel"><h2>血統の匿名研究記録</h2>
<p class="muted">発走前の匿名照合用識別子と、完全なJRDB暫定成績から得た父・母父別の件数のみをこの端末に保存します。上の固定予想参考照合と同時・追加照会0回。初回記録を維持。各同条件10R・30走・20頭以上が最低件数であり、精度保証ではありません。公式血統・成績の独立確認、保存後の署名再検証、正式採点は未実施。</p>
<p id="pedigreeStudyStatus" class="muted" role="status">この端末の血統研究記録を確認します。</p><div id="pedigreeStudyGroups"></div></section>
<section id="providerPayoffReference"><h2>JRDB払戻で100円仮想収支を参考照合</h2>
<p class="muted">発走前に保存した署名付き研究用3連単だけを、JRDBの払戻資料（/thj）と照合します。<strong>実購入・JRA公式独立確認・正式な回収率ではありません。</strong>欠損・返還・組番が読めない場合は保留にします。ここを押した時だけJRDBを最大1回照会。既存記録は変更しません。</p>
<button id="thjCheck" type="button">保存した3連単の仮想払戻を照合（1回）</button>
<p id="thjStatus" class="muted" role="status">未実行。JRDBへの払戻照会はしていません。</p>
<div id="thjSummary" class="summary"></div><p id="thjCoverage" class="muted"></p><div id="thjVenues"></div><div id="thjRaces"></div>
</section>
<details id="jraResultCandidatePanel"><summary>JRAの結果ページを1Rだけ読み取る（候補・任意）</summary>
<p class="muted">開催日・競馬場・RからJRA公式結果リンクを自動探索します。URL入力は不要です。当日または過去の公開済み結果から選択した1Rを1回確認し、<b>同じ日の署名付き発走前3連単があれば、候補の組み合わせと参考比較</b>します。固定記録がない場合はJRA形式の候補だけ表示。公式結果の最終認証・返還確認・的中証明は未完成で、仮想収支には加算しません。</p>
<label for="jraResultMode">比較する発走前固定予想</label>
<select id="jraResultMode"><option value="legacy">従来の2項目固定予想</option><option value="research79">5項目79点（この端末の固定予想）</option></select>
<p class="muted">2方式を混ぜず、選択した予想だけを比較します。</p>
<label for="jraResultTrack">競馬場</label>
<select id="jraResultTrack">
<option value="">競馬場を選択</option>
<option>札幌</option><option>函館</option><option>福島</option><option>新潟</option><option>東京</option><option>中山</option><option>中京</option><option>京都</option><option>阪神</option><option>小倉</option>
</select>
<label for="jraResultRace">レース</label><input id="jraResultRace" type="number" min="1" max="12" step="1" value="1">
<details><summary>手動URL指定（任意）</summary>
<label for="jraResultUrl">JRA公式結果ページのURL</label>
<input id="jraResultUrl" type="url" maxlength="500" inputmode="url" spellcheck="false" autocomplete="off" placeholder="https://www.jra.go.jp/JRADB/accessS.html?CNAME=...">
<button id="jraResultUseUrl" type="button">URLから競馬場・Rを設定（照会なし）</button>
<p class="muted"><a href="https://www.jra.go.jp/keiba/" target="_blank" rel="noopener noreferrer">JRA公式サイトで結果ページを探す</a>（このリンクでは自動照会しません）</p></details>
<button id="jraResultCheck" type="button">JRA結果を自動取得して固定3連単と参考照合</button>
<p id="jraResultStatus" class="muted" role="status">未実行。ここを開くだけではJRAへ照会しません。</p>
<div id="jraResultCandidates"></div>
</details>
<details><summary>JRAが公開した成績表PDFを開く</summary>
<button id="jraResultReports" type="button">選択日の掲載PDFを探す</button>
<p id="jraResultReportsStatus" class="muted" role="status"></p>
<ul id="jraResultReportLinks"></ul>
<p class="muted"><a href="https://www.jra.go.jp/datafile/seiseki/report/" target="_blank" rel="noopener noreferrer">JRAの年度別成績表一覧</a></p>
</details>
<p class="muted">表示専用です。予想・購入・記録・JRDBの原資料は変更しません。
公式結果の自動取り込みが未完成の場合、仮想回収率は未確定のまま表示されます。</p>
</details><nav class="arc-owner-bottom" aria-label="本人用メニュー"><a href="/">ホーム</a><a id="arcResultForecastLink" href="/owner-preday-forecast">予想</a><a id="arcResultCurrentLink" href="/owner-100yen-review" aria-current="page">結果</a><a href="/owner-gmail-setup">設定</a></nav>
</main><script src="/owner-100yen-review.js?v=20270103-factor-temporal" defer></script></body></html>"""

HTML = HTML.replace("__ARC_OWNER_HORSE_MARK__", horse_mark("arc-horse-mark"))
HTML = HTML.replace("__ARC_OWNER_HERO_HORSE__", horse_mark("arc-hero-horse"))

CSS = """*{box-sizing:border-box}html{color-scheme:dark}
body{background:#09172b;color:#edf4ff;margin:0;font:15px/1.6 system-ui,sans-serif}
main{max-width:760px;margin:auto;padding:16px 14px 46px}
nav{display:flex;justify-content:space-between;gap:10px}a{color:#edce87}
h1{font-size:25px;color:#edce87;margin:18px 0}
h1 small{display:block;color:#c6d6e7;font-size:13px}
h2{font-size:18px;margin:0 0 12px}
.notice{background:#322e26;color:#ffe5af;padding:12px;border:1px solid #8a794f;border-radius:12px}
section{background:#142b43;border:1px solid #496782;border-radius:14px;padding:14px;margin:14px 0}
label{display:block;font-weight:700}
input,button,select{display:block;width:100%;padding:12px;margin:8px 0;font:inherit;border-radius:9px;min-height:46px}
input{background:#092034;color:#eef4ff;border:1px solid #8297ad}select{background:#092034;color:#eef4ff;border:1px solid #8297ad}details{margin:14px 0;padding:12px;background:#142b43;border:1px solid #496782;border-radius:14px}details summary{cursor:pointer;font-weight:800;color:#edce87;min-height:40px}
button{background:#e8ca83;color:#172a3d;border:0;font-weight:800}button:disabled{opacity:.5}
.weekend-actions{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:7px}
.weekend-actions button{background:#254963;color:#eef6ff;border:1px solid #527994;font-size:13px}
.summary{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}
.stat{background:#0b2137;border:1px solid #4c6580;border-radius:9px;padding:11px}
.stat small{color:#c5d7e5;display:block;font-size:12px}
.stat strong{display:block;font-size:21px;color:#eacb83;font-variant-numeric:tabular-nums}
.muted{color:#c3d2e2;font-size:13px}.empty{padding:10px 0;color:#c4d1e1}
.table-scroll{overflow-x:auto}table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}
td,th{padding:9px 5px;border-bottom:1px solid #405d76;white-space:nowrap;text-align:right}
td:first-child,th:first-child{text-align:left}th{font-size:12px;color:#eace91}
.research-race-links a{display:inline-block;min-width:44px;line-height:44px;text-align:center}
.venue-card+.venue-card{border-top:1px solid #405d76;margin-top:16px}.venue-card h3{margin-bottom:0}
.pending{color:#edce91}.ok{color:#addcc5}
@media(max-width:370px){.summary{grid-template-columns:1fr}td,th{font-size:12px}}
"""

CSS += "body{background:#081321;color:#eff6ff;font-variant-numeric:tabular-nums}main{padding:16px 12px 104px}a{color:#9bcfff}h1{color:#eaf4ff;font-size:19px;margin:12px 0}section,details{background:linear-gradient(155deg,#12283e,#0c1c30);border-color:#385675}button{background:#1261b7;color:#fff;border:1px solid #4c9de5}details summary,th{color:#b6d9ff}.stat{background:#0c2035;border-color:#385675}.stat strong{color:#eff6ff;overflow-wrap:anywhere}.arc-total{border-color:#468bbf}.arc-total .stat:first-child{grid-column:1/-1;background:#102e39;border-color:#367c8a}.arc-total .stat:first-child strong{font-size:clamp(25px,8vw,36px)}.arc-profit-positive strong{color:#73dfad}.arc-profit-negative strong{color:#ff9e9e}.arc-owner-brand{display:flex;align-items:center;justify-content:space-between;gap:8px;padding:14px 12px;border-bottom:1px solid #365473;background:linear-gradient(140deg,#102c49,#081321);border-radius:12px}.arc-owner-brand strong{font-size:clamp(25px,7vw,34px);font-style:italic;font-weight:900;letter-spacing:.025em;color:#d8efff;text-shadow:0 0 16px #2577c5}.arc-owner-brand small{display:block;color:#a8cbe8;letter-spacing:.28em;font-weight:700}.arc-owner-brand span{border:1px solid #58b4ff;border-radius:8px;padding:6px 12px;color:#c6e8ff;font-weight:800}.arc-owner-bottom{position:fixed;bottom:0;left:50%;transform:translateX(-50%);width:min(100%,760px);display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:4px;background:#0a192b;border-top:1px solid #365473;padding:8px 8px calc(8px + env(safe-area-inset-bottom,0px));z-index:40}.arc-owner-bottom a{display:flex;align-items:center;justify-content:center;text-align:center;min-height:48px;border-radius:8px;color:#c6d8ea;text-decoration:none;font-size:13px;font-weight:750}.arc-owner-bottom a[aria-current=page]{background:#173d65;color:#91d0ff}.arc-owner-bottom a:focus-visible{outline:2px solid #91d0ff}"
CSS += ".arc-result-tracks{display:flex;gap:5px;flex-wrap:wrap}.arc-result-tracks button{width:auto;flex:1 1 22%;min-width:64px;margin:0 0 7px;padding:6px 5px;background:#142c46;border:1px solid #456789;color:#e6f3ff}.arc-result-tracks button[aria-pressed=true]{background:linear-gradient(#1687ed,#0756ae);border-color:#8ed5ff}.arc-paddock-effect h2{border-left:4px solid #4cb8ff;padding-left:8px}.arc-total .stat:first-child strong{font-size:clamp(28px,9vw,43px)}.arc-total .stat:first-child{background:linear-gradient(120deg,#0c2636,#12453e);border-color:#438f80}.arc-total .stat strong{font-weight:800}.arc-total .stat small{font-size:12px}.arc-total .summary{gap:7px}"
CSS += ".arc-owner-brand{gap:4px;padding:9px 8px}.arc-owner-brand>div{flex:0 1 auto;min-width:0}.arc-owner-brand strong{font-size:clamp(23px,6.7vw,33px);white-space:nowrap}.arc-horse-mark{flex:0 1 65px;min-width:32px;width:65px;height:47px;filter:drop-shadow(0 0 5px #287bc6)}.arc-owner-brand>span{white-space:nowrap;margin-left:auto}.arc-owner-bottom a{flex-direction:column;gap:2px;line-height:1.2}.arc-owner-bottom a::before{font-size:19px;line-height:1.15}.arc-owner-bottom a:nth-child(1)::before{content:'☷'}.arc-owner-bottom a:nth-child(2)::before{content:'🏆'}.arc-owner-bottom a:nth-child(3)::before{content:'▥'}.arc-owner-bottom a:nth-child(4)::before{content:'⚙'}.arc-date-strip{display:flex;align-items:center;justify-content:space-between;gap:8px;border:1px solid #385675;background:#0c1c30;border-radius:9px;padding:9px 10px;margin:8px 0;font-weight:800;font-size:15px}.arc-date-strip a{font-size:12px;font-weight:650}.arc-date-strip input{width:auto;min-width:0;margin:0;padding:5px;min-height:40px}.arc-owner-brand>span{color:#91e4c1;border-color:#52b990}"
CSS += ".arc-review-state{font-size:12px;color:#b7ccdf;margin:4px 0}.arc-total{margin:7px 0;padding:10px}.arc-total h2{margin:0 0 5px}.arc-total .stat{padding:8px}.arc-total .stat:first-child{padding:10px}.arc-review-admin{border:1px solid #385675;margin:10px 0;background:#101f31}.arc-review-admin>summary{color:#9bcfff}.arc-date-strip input{font-size:16px}"
CSS += ".arc-date-strip #load{width:auto;flex:0 0 auto;min-height:40px;margin:0;padding:6px 10px}.arc-date-strip label{white-space:nowrap}.arc-date-strip input{flex:1 1 auto;max-width:100%}#status{font-size:12px;margin:3px 0}"
JS = r"""(()=>{'use strict';
const $=id=>document.getElementById(id);
const el=(tag,text,klass)=>{const v=document.createElement(tag);
 if(text!==undefined)v.textContent=String(text);if(klass)v.className=klass;return v;};
const yen=n=>Number.isInteger(n)?n.toLocaleString('ja-JP')+'円':'—';
const signedYen=n=>Number.isSafeInteger(n)?(n>0?'+':n<0?'−':'')+'¥'+Math.abs(n).toLocaleString('ja-JP'):'—';
const pct=n=>typeof n==='number'&&Number.isFinite(n)?n.toFixed(1)+'%':'未確定';
const MISS={
 trifecta_hit:'的中',winner_not_selected:'1着馬を評価外',
 winner_wrong_slot:'1着馬を2・3着に評価',second_not_selected:'2着馬を評価外',
 second_wrong_slot:'2着馬を別着順に評価',
 third_not_selected:'3着馬を評価外',
 third_wrong_slot:'3着馬を別着順に評価',
 combination_missing:'組み合わせ漏れ'
};
function stat(name,value){const x=el('div',undefined,'stat');
 x.append(el('small',name),el('strong',value));return x;}
function table(headers,rows){const root=el('div',undefined,'table-scroll');
 const t=el('table'),thead=el('thead'),hr=el('tr');
 for(const h of headers)hr.append(el('th',h));thead.append(hr);t.append(thead);
 const tbody=el('tbody');for(const values of rows){const tr=el('tr');
  for(const v of values)tr.append(el('td',v));tbody.append(tr);}t.append(tbody);
 root.append(t);return root;}
function check(v,day){
 if(!v||v.version!=='keiba-100yen-review-1'||v.unitYen!==100||
  v.actualPurchase!==false||!Array.isArray(v.races)||
  !Array.isArray(v.venueBreakdown)||!Number.isInteger(v.reviewedRaces)||
  !Number.isInteger(v.pendingRaces)||v.reviewedRaces+v.pendingRaces!==v.races.length||
  v.races.length>36||!Number.isSafeInteger(v.totalInvestedYen)||
  v.totalInvestedYen<0||!Number.isSafeInteger(v.pendingStakeYen)||
  v.pendingStakeYen<0||!Number.isSafeInteger(v.totalReturnedYen)||
  v.totalReturnedYen<0)throw Error('集計形式が一致しません');
 const seen=new Set(),venues=new Map();
 let reviewed=0,pending=0,invested=0,returned=0,pendingStake=0;
 let firstHits=0,firstEligible=0,trifectaHits=0,trioHits=0;
 const money=x=>Number.isSafeInteger(x)&&x>=0;
 const ratioMatches=(roi,paid,stake)=>stake?
  typeof roi==='number'&&Number.isFinite(roi)&&Math.abs(roi-paid/stake*100)<=0.0500001:
  roi===null;
 for(const row of v.races){
  if(!row||row.date!==day||!JRA_TRACKS.has(row.track)||
     !Number.isInteger(row.race)||row.race<1||row.race>12||
     !['pending','verified_result'].includes(row.status)||
     [row.trifectaPoints,row.trioPoints].some(n=>!Number.isInteger(n)||n<0||n>48)||
     row.trifectaPoints+row.trioPoints===0)
   throw Error('対象日・レース・点数が不一致');
  const key=row.track+'|'+row.race;
  if(seen.has(key))throw Error('レースが重複');
  seen.add(key);
  const stake=(row.trifectaPoints+row.trioPoints)*100;
  const a=venues.get(row.track)||{reviewed:0,pending:0,invested:0,returned:0,pendingStake:0,firstHits:0,firstEligible:0,trifectaHits:0,trioHits:0};
  if(row.status==='pending'){
   if(row.finish!=null)throw Error('結果待ちに確定着順が含まれています');
   if(row.investedYen!==null||row.returnedYen!==null||row.hitTrifecta!==null||
      row.hitTrio!==null||row.firstCandidateHit!==null)
    throw Error('結果待ちを確定収支に算入できません');
   pending++;pendingStake+=stake;a.pending++;a.pendingStake+=stake;
  }else{
   if(row.finish!==undefined&&(!Array.isArray(row.finish)||row.finish.length!==3||new Set(row.finish).size!==3||row.finish.some(n=>!Number.isInteger(n)||n<1||n>18)))throw Error('確定着順が不正です');
   if(row.investedYen!==stake||!money(row.returnedYen)||row.returnedYen>2000000000)
    throw Error('確認済みの収支が不一致');
   if(typeof row.hitTrifecta!=='boolean'||typeof row.hitTrio!=='boolean'||
      (row.trifectaPoints?typeof row.firstCandidateHit!=='boolean':row.firstCandidateHit!==null)||
      (row.hitTrifecta&&(!row.trifectaPoints||row.firstCandidateHit!==true))||
      (row.hitTrio&&!row.trioPoints))throw Error('的中件数の根拠が不一致');
   if(row.trifectaPoints){firstEligible++;a.firstEligible++;}
   if(row.firstCandidateHit===true){firstHits++;a.firstHits++;}
   if(row.hitTrifecta){trifectaHits++;a.trifectaHits++;}
   if(row.hitTrio){trioHits++;a.trioHits++;}
   reviewed++;invested+=stake;returned+=row.returnedYen;
   a.reviewed++;a.invested+=stake;a.returned+=row.returnedYen;
  }
  venues.set(row.track,a);
 }
 if(v.reviewedRaces!==reviewed||v.pendingRaces!==pending||
    v.totalInvestedYen!==invested||v.totalReturnedYen!==returned||
    v.pendingStakeYen!==pendingStake||v.totalProfitYen!==returned-invested||
    v.firstCandidateHits!==firstHits||v.firstCandidateEligibleRaces!==firstEligible||
    v.trifectaHits!==trifectaHits||v.trioHits!==trioHits||
    !ratioMatches(v.roiPercent,returned,invested)||
    v.venueBreakdown.length!==venues.size)
  throw Error('全体集計がレース別記録と不一致');
 const seenVenues=new Set();
 for(const row of v.venueBreakdown){
  const a=venues.get(row?.track);
  if(!a||seenVenues.has(row.track)||row.reviewedRaces!==a.reviewed||
     row.pendingRaces!==a.pending||row.investedYen!==a.invested||
     row.returnedYen!==a.returned||row.pendingStakeYen!==a.pendingStake||
     row.profitYen!==a.returned-a.invested||
     row.firstCandidateHits!==a.firstHits||row.firstCandidateEligibleRaces!==a.firstEligible||
     row.trifectaHits!==a.trifectaHits||row.trioHits!==a.trioHits||
     !ratioMatches(row.roiPercent,a.returned,a.invested))
   throw Error('開催場別集計が不一致');
  seenVenues.add(row.track);
 }
 return v;
}
function clear(){
 formalHeroReviewed=false;
 $('arcResultRacePicker').hidden=true;$('arcResultRace').onchange=null;
 for(const k of ['summary','summaryDetail','venue','races','raceDetail','research79Index','arcResultTracks'])$(k).replaceChildren();
 $('summary').append(stat('仮想収支','未確定'),stat('仮想投資（結果確認済みのみ）','未集計'),stat('仮想払戻（確認済みのみ）','未集計'),stat('仮想回収率','未確定'),stat('3連単的中率（確認済みのみ）','未集計'));
 $('coverage').textContent='確認済みの集計データがありません。';
 $('accuracyCoverage').textContent='';syncReferenceHero();
}
function draw(input,day,signed){
 const v=check(input,day),total=$('summary');clear();total.replaceChildren();
 const eligible=v.firstCandidateEligibleRaces;
 const accuracy=$('accuracyCoverage');
 if(!signed){
  accuracy.textContent='発走前を証明する署名付き記録が未確認のため、精度検証は未集計です。';
 }else{
  accuracy.textContent='署名付き研究記録 '+v.races.length+'R。JRAの発走時刻と確定結果の独立確認が未接続のため、精度検証は未集計です。';
 }
 const profit=stat('仮想収支',v.reviewedRaces?signedYen(v.totalProfitYen):'未確定');
 if(v.reviewedRaces&&v.totalProfitYen!==0)profit.className+=' '+(v.totalProfitYen>0?'arc-profit-positive':'arc-profit-negative');
 const roi=stat('仮想回収率',pct(v.roiPercent));
 if(v.roiPercent!==null&&v.roiPercent>100)roi.className+=' arc-profit-positive';
 total.append(profit,
  stat('仮想投資（結果確認済みのみ）',v.reviewedRaces?yen(v.totalInvestedYen):'未集計'),
  stat('仮想払戻（確認済みのみ）',v.reviewedRaces?yen(v.totalReturnedYen):'未集計'),
  roi,stat('3連単的中率（確認済みのみ）',eligible?pct(v.trifectaHits/eligible*100)+'（'+v.trifectaHits+'/'+eligible+'R）':'未集計'));
 $('summaryDetail').append(stat('結果確認済み',v.reviewedRaces+'R'),
  stat('結果待ち',v.pendingRaces+'R'),
  stat('固定済み100円仮想投資（結果待ち含む）',yen(v.totalInvestedYen+v.pendingStakeYen)),
  stat('1着候補の的中',eligible?v.firstCandidateHits+'/'+eligible+'R':'未集計'));
 $('coverage').textContent='確認済み '+v.reviewedRaces+'R ／ 結果待ち '+v.pendingRaces+'R（'+yen(v.pendingStakeYen)+'分は集計対象外）';
 formalHeroReviewed=v.reviewedRaces>0;syncReferenceHero();
 if(v.venueBreakdown.length){
  for(const x of v.venueBreakdown){
   const card=el('article',undefined,'venue-card');
   card.append(el('h3',x.track),el('p','結果確認済み '+x.reviewedRaces+'R ／ 結果待ち '+x.pendingRaces+'R'));
   const figures=el('div',undefined,'summary');
   figures.append(stat('確認済みの仮想投資',x.reviewedRaces?yen(x.investedYen):'未集計'),
    stat('確認済みの仮想払戻',x.reviewedRaces?yen(x.returnedYen):'未集計'),
    stat('仮想収支',x.reviewedRaces?yen(x.profitYen):'未確定'),
    stat('仮想回収率',pct(x.roiPercent)));
   card.append(figures,el('p',x.reviewedRaces?
    '3連単的中 '+x.trifectaHits+'R ／ 3連複的中 '+x.trioHits+'R':'的中は未集計'),
    el('small','結果待ちの仮想投資 '+yen(x.pendingStakeYen)));
   $('venue').append(card);
  }
 }else $('venue').append(el('p','対象となる固定済み買い目はありません。','empty'));
 const tracks=$('arcResultTracks');
 function renderRaceTable(track){
  if(resultTrack!==track)resultRace=0;
  resultTrack=track;updateDateNavigation();
  const picker=$('arcResultRacePicker'),raceSelect=$('arcResultRace');
  picker.hidden=!track;raceSelect.replaceChildren();
  for(let r=0;r<=12;r++){
   const option=el('option',r?r+'R':'全R');option.value=r?String(r):'';raceSelect.append(option);
  }
  raceSelect.value=resultRace?String(resultRace):'';
  raceSelect.onchange=()=>{
   resultRace=track&&/^(?:[1-9]|1[0-2])$/.test(raceSelect.value)?Number(raceSelect.value):0;
   renderRaceTable(track);
  };
  $('races').replaceChildren();$('raceDetail').replaceChildren();
  for(const b of tracks.children)b.setAttribute('aria-pressed',String(b.value===track));
  const selected=v.races.filter(x=>!track||x.track===track).sort((a,b)=>a.track.localeCompare(b.track,'ja')||a.race-b.race);
  if(selected.length){
   const compact=el('table',undefined,'arc-compact-results'),head=el('thead'),header=el('tr'),body=el('tbody');
   for(const label of ['R','確定着順','結果','収支'])header.append(el('th',label));
   if(track){
    compact.append(el('caption','固定記録 '+selected.length+'R／12番号（未確認番号の開催有無は未確認）','arc-result-scope'));
   }
   if(!track){
    compact.setAttribute('aria-label','全場の固定記録のみ（未確認のレース番号は競馬場別表示で確認）');
    compact.append(el('caption','全場の固定記録 '+selected.length+'Rのみ（未確認番号は競馬場別表示）','arc-result-scope'));
   }
   head.append(header);compact.append(head);
   const rows=track?Array.from({length:12},(_,i)=>selected.find(x=>x.race===i+1)||null):selected;
   for(const [idx,x] of rows.entries()){
    if(!x){
     const tr=el('tr',undefined,'arc-result-unrecorded');
     if(track&&resultRace===idx+1)tr.setAttribute('aria-current','true');
     tr.append(el('td',(idx+1)+'R'),el('td','—'),el('td','記録未確認','arc-result-pending'),el('td','—','arc-result-pending'));
     body.append(tr);continue;
    }
    const pending=x.status==='pending',hit=x.hitTrifecta||x.hitTrio;
    const net=pending?null:x.returnedYen-x.investedYen,tr=el('tr');
    if(track&&resultRace===x.race)tr.setAttribute('aria-current','true');
    tr.append(el('td',(track?'':x.track+' ')+x.race+'R'),
     el('td',pending||!Array.isArray(x.finish)?'—':x.finish.join(' - ')),
     el('td',pending?'結果待ち':hit?'的中':'不的中',pending?'arc-result-pending':hit?'arc-result-hit':'arc-result-miss'),
     el('td',pending?'未確定':signedYen(net),pending||net===0?'arc-result-pending':net>0?'arc-result-hit':'arc-result-miss'));
    body.append(tr);
   }
   compact.append(body);$('races').append(compact);
   $('raceDetail').append(table(['レース','状態','3連単点数','3連複点数','3連単の検証','仮想収支'],
    selected.map(x=>[x.track+x.race+'R',
    x.status==='pending'?'結果待ち':'公式結果を確認',x.trifectaPoints,x.trioPoints,
    x.status==='pending'?'結果待ち':
     !x.trifectaPoints?'3連単なし':
     Object.hasOwn(MISS,x.trifectaMissReason)?MISS[x.trifectaMissReason]:'要再確認',
    x.status==='pending'?'未確定':yen(x.returnedYen-x.investedYen)])));
  }else $('races').append(el('p',track?track+'の固定記録は未確認です（開催有無は未確認）。':'この日の発走前固定済み予想はありません。','empty'));
 }
 if(v.races.length||resultTrack){
  for(const track of ['',...new Set([...v.races.map(x=>x.track),...(resultTrack?[resultTrack]:[])])]){
   const b=el('button',track||'全場');b.type='button';b.value=track;
   b.onclick=()=>renderRaceTable(track);tracks.append(b);
  }
 }
 renderRaceTable(resultTrack??v.races[0]?.track??'');
}
const LOCKED_STORAGE='keiba-nine-owner-server-receipts-v1';

const PRELIMINARY='owner-prestart-tse-comparison-1';
// The original signed races and point counts are the *only* expected review
// scope. A silently dropped or extra race cannot pass as complete.
function expectedPreliminaryRaces(receipts,day){
 if(!Array.isArray(receipts)||receipts.length<1||receipts.length>36)
  throw Error('比較する固定記録の件数が不正');
 const expected=new Map();
 const venues=['札幌','函館','福島','新潟','東京','中山','中京','京都','阪神','小倉'];
 for(const entry of receipts){
  const s=entry?.snapshot;
  if(!s||typeof entry.signature!=='string'||
     !/^[0-9a-f]{64}$/.test(entry.signature)||
     s.date!==day||s.sourceKind!=='prestart-locked'||
     s.actualPurchase!==false||s.scheduleVerified!==false||
     s.predictionVerified!==false||!venues.includes(s.track)||
     !Number.isInteger(s.race)||s.race<1||s.race>12||
     !Array.isArray(s.trifectaTickets)||s.trifectaTickets.length<1||
     s.trifectaTickets.length>48||
     !Array.isArray(s.trioTickets)||s.trioTickets.length!==0)
   throw Error('発走前固定の署名付き3連単形式が不正');
  const key=s.track+'|'+s.race;
  if(expected.has(key))throw Error('比較対象のレースが重複');
  const combos=new Set();
  for(const ticket of s.trifectaTickets){
   if(!Array.isArray(ticket)||ticket.length!==3||
      ticket.some(n=>!Number.isInteger(n)||n<1||n>18)||
      new Set(ticket).size!==3)
    throw Error('固定3連単の形式が不正');
   combos.add(ticket.join('-'));
  }
  if(combos.size!==s.trifectaTickets.length)throw Error('固定3連単が重複');
  expected.set(key,combos.size);
 }
 return expected;
}
function checkedPreliminary(input,day,expected){
 if(!input||input.version!==PRELIMINARY||input.date!==day||
    input.researchOnly!==true||input.privateOwnerOnly!==true||
    input.officialJraVerified!==false||input.independentJraVerified!==false||
    input.payoutVerified!==false||input.roiPercent!==null||
    input.officialHitCount!==null||input.realPredictionReady!==false||
    input.actualPurchase!==false||input.bettingReady!==false||
    input.changesExistingReceipts!==false||
    ![0,1].includes(input.providerReadCount)||
    !Number.isInteger(input.raceCount)||input.raceCount<1||input.raceCount>36||
    !(expected instanceof Map)||input.raceCount!==expected.size||
    !Array.isArray(input.races)||input.races.length!==input.raceCount||
    !Number.isInteger(input.observedRaceCount)||
    !Number.isInteger(input.pendingRaceCount)||
    !Number.isInteger(input.provisionalExactCombinationCount)||
    !Number.isInteger(input.provisionalFirstCandidateCount)||
    !Number.isInteger(input.provisionalSecondCandidateCount)||
    !Number.isInteger(input.provisionalThirdCandidateCount)||
    !Number.isInteger(input.provisionalAllThreeSlotsCount)||
    !Number.isInteger(input.provisionalCombinationGapCount)||
    [input.provisionalFirstCandidateCount,
     input.provisionalSecondCandidateCount,
     input.provisionalThirdCandidateCount,
     input.provisionalAllThreeSlotsCount,
     input.provisionalCombinationGapCount,
     input.provisionalExactCombinationCount].some(n=>n<0||n>input.observedRaceCount))
  throw Error('暫定比較の検証不可');
 const seen=new Set();let observed=0,exact=0,first=0,second=0,third=0,
  allSlots=0;
 for(const race of input.races){
  const id=race?.track+'|'+race?.race;
  if(seen.has(id)||!Number.isInteger(race?.race)||race.race<1||
     race.race>12||!['札幌','函館','福島','新潟','東京','中山','中京','京都','阪神','小倉'].includes(race.track)||
     !Number.isInteger(race.trifectaPoints)||race.trifectaPoints<1||
     race.trifectaPoints>48||race.officialVerified!==false||
     expected.get(id)!==race.trifectaPoints||
     !['pending','provider_podium_observed'].includes(race.providerStatus))
   throw Error('暫定着順の馬番不一致');
  seen.add(id);
  const yes=race.providerStatus==='provider_podium_observed';
  for(const k of ['firstCandidateObserved','secondCandidateObserved',
                   'thirdCandidateObserved','exactCombinationObserved']){
   if(yes?typeof race[k]!=='boolean':race[k]!==null)
    throw Error('暫定着順の未確定値不正');
  }
  if(yes){
   if(!['first_candidate','wrong_slot','not_selected'].includes(race.firstMissType)||
      (race.firstCandidateObserved!==(race.firstMissType==='first_candidate'))||
      (race.exactCombinationObserved &&
       !(race.firstCandidateObserved&&race.secondCandidateObserved&&race.thirdCandidateObserved)))
    throw Error('暫定比較値の矛盾');
   observed++;
   exact+=Number(race.exactCombinationObserved);
   first+=Number(race.firstCandidateObserved);
   second+=Number(race.secondCandidateObserved);
   third+=Number(race.thirdCandidateObserved);
   allSlots+=Number(race.firstCandidateObserved&&
     race.secondCandidateObserved&&race.thirdCandidateObserved);
  }else if(race.firstMissType!==null)throw Error('判定保留に矛盾');
 }
 if(seen.size!==expected.size)throw Error('固定Rの比較対象が欠落');
 if(input.observedRaceCount!==observed||
    input.pendingRaceCount!==input.raceCount-observed||
    input.provisionalExactCombinationCount!==exact||
    input.provisionalFirstCandidateCount!==first||
    input.provisionalSecondCandidateCount!==second||
    input.provisionalThirdCandidateCount!==third||
    input.provisionalAllThreeSlotsCount!==allSlots||
    input.provisionalCombinationGapCount!==allSlots-exact||
    (input.providerReadCount===0&&observed!==0))
  throw Error('暫定着順の件数不一致');
 return input;
}
function localRecordCoverageNote(day,serverReceipts){
 // Read-only diagnostics. Never merge different storage/signing domains,
 // and never interpret a local signature-shaped value as authenticated.
 try{
  const raw=localStorage.getItem(LOCKED_STORAGE);
  if(!raw)return '';
  if(raw.length>650000)throw Error('size');
  const all=JSON.parse(raw);
  if(!Array.isArray(all)||all.length>360)throw Error('shape');
  const chosen=all.filter(x=>x?.snapshot?.date===day);
  if(!chosen.length)return '';
  expectedPreliminaryRaces(chosen,day);
  const server=new Map(serverReceipts.map(x=>[
   x.snapshot.track+'|'+x.snapshot.race,x.signature]));
  let localOnly=0,different=0;
  for(const x of chosen){
   const k=x.snapshot.track+'|'+x.snapshot.race;
   if(!server.has(k))localOnly++;
   else if(server.get(k)!==x.signature)different++;
  }
  return localOnly||different?
   ' 端末側に別の記録候補 '+localOnly+'R、署名が異なる同一R '+different+
   'Rがあります（未検証）。今回の集計に混ぜず、バックアップ画面で確認してください。':'';
 }catch(_){return ' 端末側の記録形式を確認できません。サーバー記録のみを使用します。';}
}
async function signedForPreliminary(day,selectedRace=null){
 // Explicit tap only. Prefer original server archive if it exists.
 const r=await fetch('/api/owner-archive-read?date='+encodeURIComponent(day),{
  cache:'no-store',credentials:'same-origin',
  headers:{'X-Keiba-Request':'private','Accept':'application/json'}
 });
 if(!r.ok)throw Error('固定記録の確認ができません');
 const record=await r.json();
 let archived=null;
 if(record?.archiveEnabled===true){
  if(record.persistentStorageReady!==true||
     !Array.isArray(record.receipts)||
     !Number.isInteger(record.raceCount)||
     record.raceCount!==record.receipts.length||
     record.available!==(record.raceCount>0))
   throw Error('サーバー固定記録の形式が不正');
  if(record.raceCount>0){
   archived={receipts:record.receipts,source:'サーバー固定',
    coverageNote:localRecordCoverageNote(day,record.receipts)};
   if(!selectedRace||expectedPreliminaryRaces(record.receipts,day).has(selectedRace))
    return archived;
  }
  // A single-race review can use its older device receipt when the
  // archive only has other races. Day totals still use one source.
 }else if(record?.archiveEnabled!==false||record.available!==false||
          record.persistentStorageReady!==false)
  throw Error('固定記録の状態が未確認');
 const raw=localStorage.getItem(LOCKED_STORAGE);
 if(!raw&&archived)return archived;
 if(!raw||raw.length>650000)throw Error('この端末に署名付き固定記録なし');
 const all=JSON.parse(raw);
 if(!Array.isArray(all)||all.length>360)throw Error('固定記録形式が不正');
 const chosen=all.filter(x=>x?.snapshot?.date===day);
 if(!chosen.length&&archived)return archived;
 if(chosen.length<1||chosen.length>36)throw Error('対象日の固定記録なし');
 return {receipts:chosen,source:'この端末の固定',coverageNote:' 端末内の記録のみ。別端末の記録は含みません。'};
}
function showPreliminary(data){
 const p=$('provisionalRaces');p.replaceChildren();
 p.append(el('p','JRDB暫定着順で比較できた '+data.observedRaceCount+
  'R／保留 '+data.pendingRaceCount+'R。'+
  '1着候補 '+data.provisionalFirstCandidateCount+'R／'+
  '2着候補 '+data.provisionalSecondCandidateCount+'R／'+
  '3着候補 '+data.provisionalThirdCandidateCount+'R。'+
  '全着順が候補枠内 '+data.provisionalAllThreeSlotsCount+'R／'+
  'そのうち組合せ漏れ '+data.provisionalCombinationGapCount+'R／'+
  '3連単の参考一致 '+data.provisionalExactCombinationCount+'R。'+
  'これはJRDB暫定比較で、公式的中率・払戻ではありません。','muted'));
 const reason={first_candidate:'1着候補内',wrong_slot:'勝ち馬を2・3着候補に配置',
  not_selected:'勝ち馬を候補から除外'};
 for(const race of data.races){
  const status=race.providerStatus==='pending'?'暫定着順未成立・保留':
    '1着'+(race.firstCandidateObserved?'○':'×')+
    ' 2着'+(race.secondCandidateObserved?'○':'×')+
    ' 3着'+(race.thirdCandidateObserved?'○':'×')+
    '｜3連単の参考一致 '+(race.exactCombinationObserved?'あり':'なし')+
    '｜'+reason[race.firstMissType];
  p.append(el('p',race.track+race.race+'R｜'+status+
   '（JRA公式・払戻は未照合）','muted'));
 }
}


const ROTATION_LOCK_KEY='keiba-nine-owner-rotation-cohort-lock-v1';
const ROTATION_RESULT_KEY='keiba-nine-owner-rotation-cohort-result-v1';
const ROTATION_BUCKETS=['under14Days','days14to55','days56plus','unknown'];
const ROTATION_LABELS=['13日以内','14〜55日','56日以上','不明'];
const ROTATION_CONTEXT=['track','surface','distanceBand','turn','going','runnerCount'];
const ROTATION_MATCH=['track','surface','distanceBand','turn','going'];
const ROTATION_DISTANCE_NAMES={short:'1400m以下',middle:'1401〜2000m',long:'2001〜2600m',extended:'2601m以上'};
const ROTATION_CAP=500000;
function rotationCohortId(s){return s.date+'|'+s.track+'|'+s.race;}
function rotationCohortList(key){
 const raw=localStorage.getItem(key);if(raw&&raw.length>ROTATION_CAP)throw Error('ローテ研究容量上限');
 const rows=JSON.parse(raw||'[]');if(!Array.isArray(rows)||rows.length>360)throw Error('ローテ研究記録形式不正');
 return rows;
}
function rotationCohortReceipt(item){return item&&Object.keys(item).sort().join(',')==='signature,snapshot'&&typeof item.signature==='string'&&/^[a-f0-9]{64}$/.test(item.signature);}
function rotationCohortMode(s,version){
 return s&&s.version===version&&s.contract==='rotation-interval-cohort-1'&&s.researchOnly===true&&s.officialJraVerified===false&&s.formalScoreReady===false&&s.actualPurchase===false&&
 /^20\d{6}$/.test(s.date)&&['札幌','函館','福島','新潟','東京','中山','中京','京都','阪神','小倉'].includes(s.track)&&
 Number.isInteger(s.race)&&s.race>=1&&s.race<=12&&['芝','ダート'].includes(s.surface)&&
 ['short','middle','long','extended'].includes(s.distanceBand)&&['右','左','直線'].includes(s.turn)&&['良','稍重','重','不良','未確認'].includes(s.going)&&
 Number.isInteger(s.runnerCount)&&s.runnerCount>=4&&s.runnerCount<=18;
}
function validateRotationCohortLock(item){
 const s=item?.snapshot;
 if(!rotationCohortReceipt(item)||!rotationCohortMode(s,'owner-rotation-cohort-lock-1')||
 Object.keys(s).sort().join(',')!=='actualPurchase,capturedAt,contract,date,distanceBand,formalScoreReady,going,officialJraVerified,race,researchOnly,runnerCount,runners,scheduledOffAt,surface,track,turn,version'||
 !Number.isFinite(Date.parse(s.capturedAt))||!Number.isFinite(Date.parse(s.scheduledOffAt))||
 Date.parse(s.capturedAt)>=Date.parse(s.scheduledOffAt)||Date.parse(s.scheduledOffAt)-Date.parse(s.capturedAt)>7*86400000||
 new Date(s.scheduledOffAt).toLocaleDateString('sv-SE',{timeZone:'Asia/Tokyo'}).replaceAll('-','')!==s.date||
 !Array.isArray(s.runners)||s.runners.length!==s.runnerCount)throw Error('ローテ研究固定記録不正');
 let last=0;
 for(const r of s.runners){
  if(!Array.isArray(r)||r.length!==2||!Number.isInteger(r[0])||r[0]<=last||r[0]>18||!ROTATION_BUCKETS.includes(r[1]))throw Error('ローテ区分不正');
  last=r[0];
 }
 return s;
}
function rotationCohortLockIndex(){
 const index=new Map();
 for(const item of rotationCohortList(ROTATION_LOCK_KEY)){
  const s=validateRotationCohortLock(item),id=rotationCohortId(s);if(index.has(id))throw Error('ローテ記録重複');index.set(id,item);
 }
 return index;
}
function validateRotationCohortOutcome(item,locks){
 const s=item?.snapshot;
 if(!rotationCohortReceipt(item)||!rotationCohortMode(s,'owner-rotation-cohort-outcome-1')||
 Object.keys(s).sort().join(',')!=='actualPurchase,contract,counts,date,distanceBand,formalScoreReady,going,observedAt,officialJraVerified,prestartSignature,race,researchOnly,runnerCount,surface,track,turn,version')throw Error('ローテ結果形式不正');
 const entry=locks.get(rotationCohortId(s)),p=entry?.snapshot;
 if(!p||s.prestartSignature!==entry.signature||ROTATION_CONTEXT.some(k=>s[k]!==p[k])||
 !Number.isFinite(Date.parse(s.observedAt))||Date.parse(s.observedAt)<Date.parse(p.scheduledOffAt)||
 !Array.isArray(s.counts)||s.counts.length!==ROTATION_BUCKETS.length)throw Error('ローテ結果と発走前記録不一致');
 const total=[0,0,0,0];
 s.counts.forEach((c,i)=>{
  const n=p.runners.filter(r=>r[1]===ROTATION_BUCKETS[i]).length;
  if(!Array.isArray(c)||c.length!==4||!c.every(Number.isInteger)||c[0]!==n||c[1]<0||c[1]>c[2]||c[2]>c[3]||c[3]>n)throw Error('ローテ集計不正');
  c.forEach((x,k)=>total[k]+=x);
 });
 if(total[0]!==p.runnerCount||total[1]!==1||total[2]!==2||total[3]!==3)throw Error('ローテ着順集計欠損');
 return s;
}
function rotationCohortOutcomeIndex(locks){
 const index=new Map();
 for(const item of rotationCohortList(ROTATION_RESULT_KEY)){
  const s=validateRotationCohortOutcome(item,locks),id=rotationCohortId(s);if(index.has(id))throw Error('ローテ結果重複');index.set(id,item);
 }
 return index;
}
function rotationCohortPast(locks,outcomes){return [...outcomes].map(([id,row])=>({lock:locks.get(id).snapshot,outcome:row.snapshot}));}
function rotationCohortPrior(target,past){
 return past.filter(({lock:p,outcome:o})=>target.going!=='未確認'&&p.date<target.date&&
  Date.parse(o.observedAt)<Date.parse(target.capturedAt)&&ROTATION_MATCH.every(k=>p[k]===target[k]));
}
function rotationCohortStats(past){
 const stats=ROTATION_BUCKETS.map(()=>({n:0,w:0,p:0,q:0,races:0,expectedTop3:0}));
 for(const {lock:p,outcome:o} of past){
  o.counts.forEach(([n,w,second,third],i)=>{
   if(!n)return;
   const g=stats[i];g.n+=n;g.w+=w;g.p+=second;g.q+=third;g.races++;
   g.expectedTop3+=3*n/p.runnerCount;
  });
 }
 return stats;
}
function rotationCohortText(i,g,allowRates){
 const base=ROTATION_LABELS[i]+'：'+g.races+'R／'+g.n+'走';
 if(i===3)return base+'（欠損・初出走等を区別できません）';
 if(!allowRates||g.races<10||g.n<30)return base+(allowRates?'（最低件数不足）':'');
 const rate=x=>(100*x/g.n).toFixed(1)+'%';
 return base+'｜1着 '+rate(g.w)+'｜連対 '+rate(g.p)+'｜3着内 '+rate(g.q)+'（頭数だけの3着内基準 '+rate(g.expectedTop3)+'）';
}
function rotationCohortRaw(index){
 if(index.size>360)throw Error('ローテ研究保存上限');
 const raw=JSON.stringify([...index.values()]);if(raw.length>ROTATION_CAP)throw Error('ローテ研究容量上限');
 return raw;
}
function showRotationCohortOutcomes(day,note=''){
 const status=$('rotationStudyStatus'),box=$('rotationStudyGroups');
 try{
  const locks=rotationCohortLockIndex(),outcomes=rotationCohortOutcomeIndex(locks),past=rotationCohortPast(locks,outcomes),compact=day.replaceAll('-','');
  const captured=[...locks.values()].filter(r=>r.snapshot.date===compact).length,matched=[...outcomes.values()].filter(r=>r.snapshot.date===compact).length;
  status.textContent='選択日：保存 '+captured+'R／照合 '+matched+'R／保留 '+(captured-matched)+'R。端末累計 '+past.length+'R（馬場未確認 '+past.filter(x=>x.lock.going==='未確認').length+'R）。'+note;
  box.replaceChildren();
  const all=rotationCohortStats(past);
  box.append(el('p','全条件の記録件数（率は同条件だけで比較）','muted'));
  all.forEach((g,i)=>box.append(el('p',rotationCohortText(i,g,false),'muted')));
  const groups=new Map();
  for(const r of past){
   const p=r.lock;if(p.going==='未確認')continue;
   const key=JSON.stringify(ROTATION_MATCH.map(k=>p[k]));
   if(!groups.has(key))groups.set(key,[]);groups.get(key).push(r);
  }
  for(const batch of [...groups.values()].sort((a,b)=>b.length-a.length)){
   const s=batch[0].lock,d=el('details');d.append(el('summary',s.track+' '+s.surface+' '+ROTATION_DISTANCE_NAMES[s.distanceBand]+' '+s.turn+' '+s.going+'｜'+batch.length+'R'));
   rotationCohortStats(batch).forEach((g,i)=>d.append(el('p',rotationCohortText(i,g,true),'muted')));
   box.append(d);
  }
 }catch(_){box.replaceChildren();status.textContent='ローテ研究記録を確認できません。既存記録は消しません。';}
}
function saveRotationCohortOutcomes(report,requested,day){
 if(!requested.length)return;
 const compact=day.replaceAll('-','');
 if(!report||report.version!=='owner-rotation-cohort-review-1'||report.date!==compact||report.status!=='reviewed'||
 report.additionalProviderReads!==0||![0,1].includes(report.sourceReadCount)||report.researchOnly!==true||report.officialJraVerified!==false||
 report.formalScoreReady!==false||report.actualPurchase!==false||report.raceCount!==requested.length||
 !Array.isArray(report.receipts)||report.observedRaceCount!==report.receipts.length||report.pendingRaceCount!==requested.length-report.receipts.length||
 report.receipts.length>requested.length||(!report.sourceReadCount&&report.receipts.length))throw Error('ローテ研究結果形式不正');
 const locks=rotationCohortLockIndex(),existing=rotationCohortOutcomeIndex(locks),allowed=new Map(requested.map(x=>[rotationCohortId(x.snapshot),x.signature])),fresh=new Set();let added=0;
 for(const row of report.receipts){
  const s=validateRotationCohortOutcome(row,locks),id=rotationCohortId(s);
  if(s.date!==compact||fresh.has(id)||allowed.get(id)!==s.prestartSignature)throw Error('ローテ研究結果対象違い');
  fresh.add(id);if(!existing.has(id)){existing.set(id,row);added++;}
 }
 if(added){
  const raw=rotationCohortRaw(existing);localStorage.setItem(ROTATION_RESULT_KEY,raw);
  if(localStorage.getItem(ROTATION_RESULT_KEY)!==raw)throw Error('ローテ研究保存未確認');
 }
 showRotationCohortOutcomes(day,' 今回新規 '+added+'R／初回維持 '+(fresh.size-added)+'R。');
}

const STAFF_COHORT_LOCK_KEY='keiba-nine-owner-staff-cohort-study-lock-v1';
const STAFF_COHORT_RESULT_KEY='keiba-nine-owner-staff-cohort-study-result-v1';
const STAFF_COHORT_CONTEXT=['keyTag','track','surface','distanceBand','going','runnerCount'];
const STAFF_COHORT_ALIAS=/^[a-f0-9]{32}$/;
const STAFF_COHORT_CAP=1000000;
function staffCohortId(s){return s.date+'|'+s.track+'|'+s.race;}
function staffCohortList(key){
 const raw=localStorage.getItem(key);if(raw&&raw.length>STAFF_COHORT_CAP)throw Error('騎手・厩舎研究容量上限');
 const rows=JSON.parse(raw||'[]');if(!Array.isArray(rows)||rows.length>360)throw Error('騎手・厩舎研究記録形式不正');
 return rows;
}
function staffCohortReceipt(item){return item&&Object.keys(item).sort().join(',')==='signature,snapshot'&&typeof item.signature==='string'&&/^[a-f0-9]{64}$/.test(item.signature);}
function staffCohortMode(s,version){
 return s&&s.version===version&&s.contract==='staff-local-cohort-1'&&s.researchOnly===true&&s.officialJraVerified===false&&s.staffIdentityOfficiallyVerified===false&&s.formalScoreReady===false&&s.actualPurchase===false&&
 /^20\d{6}$/.test(s.date)&&typeof s.keyTag==='string'&&STAFF_COHORT_ALIAS.test(s.keyTag)&&
 ['札幌','函館','福島','新潟','東京','中山','中京','京都','阪神','小倉'].includes(s.track)&&
 Number.isInteger(s.race)&&s.race>=1&&s.race<=12&&['芝','ダート'].includes(s.surface)&&
 ['short','middle','long','extended'].includes(s.distanceBand)&&['良','稍重','重','不良','未確認'].includes(s.going)&&
 Number.isInteger(s.runnerCount)&&s.runnerCount>=4&&s.runnerCount<=18;
}
function validateStaffCohortLock(item){
 const s=item?.snapshot;
 if(!staffCohortReceipt(item)||!staffCohortMode(s,'owner-staff-anonymous-lock-1')||
 Object.keys(s).sort().join(',')!=='actualPurchase,capturedAt,contract,date,distanceBand,formalScoreReady,going,keyTag,officialJraVerified,race,researchOnly,runnerCount,runners,scheduledOffAt,staffIdentityOfficiallyVerified,surface,track,version'||
 !Number.isFinite(Date.parse(s.capturedAt))||!Number.isFinite(Date.parse(s.scheduledOffAt))||
 Date.parse(s.capturedAt)>=Date.parse(s.scheduledOffAt)||Date.parse(s.scheduledOffAt)-Date.parse(s.capturedAt)>7*86400000||
 new Date(s.scheduledOffAt).toLocaleDateString('sv-SE',{timeZone:'Asia/Tokyo'}).replaceAll('-','')!==s.date||
 !Array.isArray(s.runners)||s.runners.length!==s.runnerCount)throw Error('騎手・厩舎研究固定記録不正');
 let last=0;const seen=new Set(),jockeys=new Set();
 for(const r of s.runners){
  if(!Array.isArray(r)||r.length!==4||!Number.isInteger(r[0])||r[0]<=last||r[0]>18||
    r.slice(1).some(v=>typeof v!=='string'||!STAFF_COHORT_ALIAS.test(v))||seen.has(r[1])||jockeys.has(r[2]))throw Error('匿名出走馬記録不正');
  last=r[0];seen.add(r[1]);jockeys.add(r[2]);
 }
 return s;
}
function staffCohortLockIndex(){
 const index=new Map();
 for(const item of staffCohortList(STAFF_COHORT_LOCK_KEY)){
  const s=validateStaffCohortLock(item),id=staffCohortId(s);if(index.has(id))throw Error('騎手・厩舎記録重複');index.set(id,item);
 }
 return index;
}
function validateStaffCohortOutcome(item,locks){
 const s=item?.snapshot;
 if(!staffCohortReceipt(item)||!staffCohortMode(s,'owner-staff-anonymous-outcome-1')||
 Object.keys(s).sort().join(',')!=='actualPurchase,assignmentStatus,contract,date,distanceBand,formalScoreReady,going,jockeyCounts,keyTag,observedAt,officialJraVerified,prestartSignature,race,researchOnly,runnerCount,staffIdentityOfficiallyVerified,surface,track,trainerCounts,version')throw Error('騎手・厩舎成績形式不正');
 const entry=locks.get(staffCohortId(s)),p=entry?.snapshot;
 if(!['provider_fields_match','entry_only'].includes(s.assignmentStatus)||!p||s.prestartSignature!==entry.signature||STAFF_COHORT_CONTEXT.some(k=>s[k]!==p[k])||
 !Number.isFinite(Date.parse(s.observedAt))||Date.parse(s.observedAt)<Date.parse(p.scheduledOffAt))throw Error('発走前記録との不一致');
 for(const [field,j] of [['jockeyCounts',2],['trainerCounts',3]]){
  const expected=new Map();for(const r of p.runners)expected.set(r[j],(expected.get(r[j])||0)+1);
  const keys=[...expected.keys()].sort(),counts=s[field],total=[0,0,0];
  if(!Array.isArray(counts)||counts.length!==keys.length)throw Error('騎手・厩舎集計の欠損');
  counts.forEach((c,i)=>{
   if(!Array.isArray(c)||c.length!==4||c[0]!==keys[i]||!c.slice(1).every(Number.isInteger)||
    c[1]!==expected.get(c[0])||c[2]<0||c[2]>c[3]||c[3]>c[1])throw Error('騎手・厩舎集計不正');
   for(let k=0;k<3;k++)total[k]+=c[k+1];
  });
  if(total[0]!==p.runnerCount||total[1]!==1||total[2]!==3)throw Error('着順集計の欠損');
 }
 return s;
}
function staffCohortOutcomeIndex(locks){
 const index=new Map();
 for(const item of staffCohortList(STAFF_COHORT_RESULT_KEY)){
  const s=validateStaffCohortOutcome(item,locks),id=staffCohortId(s);if(index.has(id))throw Error('騎手・厩舎成績重複');index.set(id,item);
 }
 return index;
}
function staffCohortPast(locks,outcomes){
 return [...outcomes].map(([id,row])=>({lock:locks.get(id).snapshot,outcome:row.snapshot}));
}
function staffCohortEvidence(target,runner,j,past){
 const field=j===2?'jockeyCounts':'trainerCounts',alias=runner[j],horses=new Set();let races=0,n=0,w=0,q=0,entryOnly=0;
 for(const {lock:p,outcome:o} of past){
  if(target.going==='未確認'||p.date>=target.date||Date.parse(o.observedAt)>=Date.parse(target.capturedAt)||
   ['keyTag','track','surface','distanceBand','going'].some(k=>p[k]!==target[k]))continue;
  const members=p.runners.filter(r=>r[j]===alias).map(r=>r[1]);
  if(!members.length||members.includes(runner[1]))continue;
  if(o.assignmentStatus!=='provider_fields_match'){entryOnly+=members.length;continue;}
  const c=o[field].find(r=>r[0]===alias);if(!c)continue;
  races++;n+=c[1];w+=c[2];q+=c[3];members.forEach(x=>horses.add(x));
 }
 return {races,n,w,q,entryOnly,distinct:horses.size,ready:races>=10&&n>=30&&horses.size>=20};
}
function staffCohortCoverage(past){
 const groups=new Map();
 for(const {lock:p,outcome:o} of past){
  if(p.going==='未確認'||o.assignmentStatus!=='provider_fields_match')continue;
  for(const [field,j] of [['jockeyCounts',2],['trainerCounts',3]]){
   for(const [alias,n] of o[field]){
    const key=JSON.stringify([p.keyTag,p.track,p.surface,p.distanceBand,p.going,j,alias]);
    if(!groups.has(key))groups.set(key,{j,races:0,n:0,horses:new Set()});
    const g=groups.get(key);g.races++;g.n+=n;p.runners.filter(r=>r[j]===alias).forEach(r=>g.horses.add(r[1]));
   }
  }
 }
 const summary=[{total:0,ready:0},{total:0,ready:0}];
 for(const g of groups.values()){
  const s=summary[g.j-2];s.total++;if(g.races>=10&&g.n>=30&&g.horses.size>=20)s.ready++;
 }
 return summary;
}
function staffCohortRaw(index){
 if(index.size>360)throw Error('騎手・厩舎研究保存上限');
 const raw=JSON.stringify([...index.values()]);if(raw.length>STAFF_COHORT_CAP)throw Error('騎手・厩舎研究容量上限');
 return raw;
}

function showStaffCohortOutcomes(day,note=''){
 const status=$('staffCohortStudyStatus'),box=$('staffCohortStudyGroups');
 try{
  const locks=staffCohortLockIndex(),outcomes=staffCohortOutcomeIndex(locks),past=staffCohortPast(locks,outcomes),compact=day.replaceAll('-','');
  const captured=[...locks.values()].filter(r=>r.snapshot.date===compact).length,matched=[...outcomes.values()].filter(r=>r.snapshot.date===compact).length;
  status.textContent='選択日：保存 '+captured+'R／照合 '+matched+'R／保留 '+(captured-matched)+'R。端末累計 '+past.length+'R（成績側コード一致 '+past.filter(x=>x.outcome.assignmentStatus==='provider_fields_match').length+'R／登録のみ '+past.filter(x=>x.outcome.assignmentStatus==='entry_only').length+'R／馬場未確認 '+past.filter(x=>x.lock.going==='未確認').length+'R）。'+note;
  const c=staffCohortCoverage(past);box.replaceChildren();
  box.append(el('p','騎手：同条件 '+c[0].total+'組／最低件数に到達 '+c[0].ready+'組','muted'));
  box.append(el('p','厩舎：同条件 '+c[1].total+'組／最低件数に到達 '+c[1].ready+'組','muted'));
 }catch(_){box.replaceChildren();status.textContent='騎手・厩舎研究記録を確認できません。既存記録は消しません。';}
}
function saveStaffCohortOutcomes(report,requested,day){
 if(!requested.length)return;
 const compact=day.replaceAll('-','');
 if(!report||report.version!=='owner-staff-anonymous-review-1'||report.date!==compact||report.status!=='reviewed'||
 report.additionalProviderReads!==0||![0,1].includes(report.sourceReadCount)||report.researchOnly!==true||report.officialJraVerified!==false||
 report.staffIdentityOfficiallyVerified!==false||report.formalScoreReady!==false||report.actualPurchase!==false||
 report.raceCount!==requested.length||!Array.isArray(report.receipts)||report.observedRaceCount!==report.receipts.length||
 report.pendingRaceCount!==requested.length-report.receipts.length||report.receipts.length>requested.length||(!report.sourceReadCount&&report.receipts.length))throw Error('騎手・厩舎研究結果形式不正');
 const locks=staffCohortLockIndex(),existing=staffCohortOutcomeIndex(locks),allowed=new Map(requested.map(x=>[staffCohortId(x.snapshot),x.signature])),fresh=new Set();let added=0;
 for(const row of report.receipts){
  const s=validateStaffCohortOutcome(row,locks),id=staffCohortId(s);
  if(s.date!==compact||fresh.has(id)||allowed.get(id)!==s.prestartSignature)throw Error('騎手・厩舎研究結果対象違い');
  fresh.add(id);if(!existing.has(id)){existing.set(id,row);added++;}
 }
 if(added){
  const raw=staffCohortRaw(existing);localStorage.setItem(STAFF_COHORT_RESULT_KEY,raw);
  if(localStorage.getItem(STAFF_COHORT_RESULT_KEY)!==raw)throw Error('騎手・厩舎研究保存未確認');
 }
 showStaffCohortOutcomes(day,' 今回新規 '+added+'R／初回維持 '+(fresh.size-added)+'R。');
}


const PEDIGREE_LOCK_KEY='keiba-nine-owner-pedigree-study-lock-v1';
const PEDIGREE_RESULT_KEY='keiba-nine-owner-pedigree-study-result-v1';
const PEDIGREE_CONTEXT=['keyTag','track','surface','distanceBand','going','runnerCount'];
const PEDIGREE_ALIAS=/^[a-f0-9]{32}$/;
const PEDIGREE_CAP=1000000;
function pedigreeId(s){return s.date+'|'+s.track+'|'+s.race;}
function pedigreeList(key){
 const raw=localStorage.getItem(key);if(raw&&raw.length>PEDIGREE_CAP)throw Error('血統研究容量上限');
 const rows=JSON.parse(raw||'[]');if(!Array.isArray(rows)||rows.length>360)throw Error('血統研究記録形式不正');
 return rows;
}
function pedigreeReceipt(item){return item&&Object.keys(item).sort().join(',')==='signature,snapshot'&&typeof item.signature==='string'&&/^[a-f0-9]{64}$/.test(item.signature);}
function pedigreeMode(s,version){
 return s&&s.version===version&&s.contract==='pedigree-local-cohort-1'&&s.researchOnly===true&&s.officialJraVerified===false&&s.lineageIdentityVerified===false&&s.formalScoreReady===false&&s.actualPurchase===false&&
 /^20\d{6}$/.test(s.date)&&typeof s.keyTag==='string'&&PEDIGREE_ALIAS.test(s.keyTag)&&
 ['札幌','函館','福島','新潟','東京','中山','中京','京都','阪神','小倉'].includes(s.track)&&
 Number.isInteger(s.race)&&s.race>=1&&s.race<=12&&['芝','ダート'].includes(s.surface)&&
 ['short','middle','long','extended'].includes(s.distanceBand)&&['良','稍重','重','不良','未確認'].includes(s.going)&&
 Number.isInteger(s.runnerCount)&&s.runnerCount>=4&&s.runnerCount<=18;
}
function validatePedigreeLock(item){
 const s=item?.snapshot;
 if(!pedigreeReceipt(item)||!pedigreeMode(s,'owner-pedigree-anonymous-lock-1')||
 Object.keys(s).sort().join(',')!=='actualPurchase,capturedAt,contract,date,distanceBand,formalScoreReady,going,keyTag,lineageIdentityVerified,officialJraVerified,race,researchOnly,runnerCount,runners,scheduledOffAt,surface,track,version'||
 !Number.isFinite(Date.parse(s.capturedAt))||!Number.isFinite(Date.parse(s.scheduledOffAt))||
 Date.parse(s.capturedAt)>=Date.parse(s.scheduledOffAt)||Date.parse(s.scheduledOffAt)-Date.parse(s.capturedAt)>7*86400000||
 new Date(s.scheduledOffAt).toLocaleDateString('sv-SE',{timeZone:'Asia/Tokyo'}).replaceAll('-','')!==s.date||
 !Array.isArray(s.runners)||s.runners.length!==s.runnerCount)throw Error('血統研究固定記録不正');
 let last=0;const seen=new Set();
 for(const r of s.runners){
  if(!Array.isArray(r)||r.length!==4||!Number.isInteger(r[0])||r[0]<=last||r[0]>18||
    r.slice(1).some(v=>typeof v!=='string'||!PEDIGREE_ALIAS.test(v))||seen.has(r[1]))throw Error('匿名出走馬記録不正');
  last=r[0];seen.add(r[1]);
 }
 return s;
}
function pedigreeLockIndex(){
 const index=new Map();
 for(const item of pedigreeList(PEDIGREE_LOCK_KEY)){
  const s=validatePedigreeLock(item),id=pedigreeId(s);if(index.has(id))throw Error('血統記録重複');index.set(id,item);
 }
 return index;
}
function validatePedigreeOutcome(item,locks){
 const s=item?.snapshot;
 if(!pedigreeReceipt(item)||!pedigreeMode(s,'owner-pedigree-anonymous-outcome-1')||
 Object.keys(s).sort().join(',')!=='actualPurchase,contract,damsireCounts,date,distanceBand,formalScoreReady,going,keyTag,lineageIdentityVerified,observedAt,officialJraVerified,prestartSignature,race,researchOnly,runnerCount,sireCounts,surface,track,version')throw Error('血統成績形式不正');
 const entry=locks.get(pedigreeId(s)),p=entry?.snapshot;
 if(!p||s.prestartSignature!==entry.signature||PEDIGREE_CONTEXT.some(k=>s[k]!==p[k])||
 !Number.isFinite(Date.parse(s.observedAt))||Date.parse(s.observedAt)<Date.parse(p.scheduledOffAt))throw Error('発走前記録との不一致');
 for(const [field,j] of [['sireCounts',2],['damsireCounts',3]]){
  const expected=new Map();for(const r of p.runners)expected.set(r[j],(expected.get(r[j])||0)+1);
  const keys=[...expected.keys()].sort(),counts=s[field],total=[0,0,0];
  if(!Array.isArray(counts)||counts.length!==keys.length)throw Error('血統集計の欠損');
  counts.forEach((c,i)=>{
   if(!Array.isArray(c)||c.length!==4||c[0]!==keys[i]||!c.slice(1).every(Number.isInteger)||
    c[1]!==expected.get(c[0])||c[2]<0||c[2]>c[3]||c[3]>c[1])throw Error('血統集計不正');
   for(let k=0;k<3;k++)total[k]+=c[k+1];
  });
  if(total[0]!==p.runnerCount||total[1]!==1||total[2]!==3)throw Error('着順集計の欠損');
 }
 return s;
}
function pedigreeOutcomeIndex(locks){
 const index=new Map();
 for(const item of pedigreeList(PEDIGREE_RESULT_KEY)){
  const s=validatePedigreeOutcome(item,locks),id=pedigreeId(s);if(index.has(id))throw Error('血統成績重複');index.set(id,item);
 }
 return index;
}
function pedigreePast(locks,outcomes){
 return [...outcomes].map(([id,row])=>({lock:locks.get(id).snapshot,outcome:row.snapshot}));
}
function pedigreeEvidence(target,runner,j,past){
 const field=j===2?'sireCounts':'damsireCounts',alias=runner[j],horses=new Set();let races=0,n=0,w=0,q=0;
 for(const {lock:p,outcome:o} of past){
  if(target.going==='未確認'||p.date>=target.date||Date.parse(o.observedAt)>=Date.parse(target.capturedAt)||
   ['keyTag','track','surface','distanceBand','going'].some(k=>p[k]!==target[k]))continue;
  const members=p.runners.filter(r=>r[j]===alias).map(r=>r[1]);
  if(!members.length||members.includes(runner[1]))continue;
  const c=o[field].find(r=>r[0]===alias);if(!c)continue;
  races++;n+=c[1];w+=c[2];q+=c[3];members.forEach(x=>horses.add(x));
 }
 return {races,n,w,q,distinct:horses.size,ready:races>=10&&n>=30&&horses.size>=20};
}
function pedigreeCoverage(past){
 const groups=new Map();
 for(const {lock:p,outcome:o} of past){
  if(p.going==='未確認')continue;
  for(const [field,j] of [['sireCounts',2],['damsireCounts',3]]){
   for(const [alias,n] of o[field]){
    const key=JSON.stringify([p.keyTag,p.track,p.surface,p.distanceBand,p.going,j,alias]);
    if(!groups.has(key))groups.set(key,{j,races:0,n:0,horses:new Set()});
    const g=groups.get(key);g.races++;g.n+=n;p.runners.filter(r=>r[j]===alias).forEach(r=>g.horses.add(r[1]));
   }
  }
 }
 const summary=[{total:0,ready:0},{total:0,ready:0}];
 for(const g of groups.values()){
  const s=summary[g.j-2];s.total++;if(g.races>=10&&g.n>=30&&g.horses.size>=20)s.ready++;
 }
 return summary;
}
function pedigreeRaw(index){
 if(index.size>360)throw Error('血統研究保存上限');
 const raw=JSON.stringify([...index.values()]);if(raw.length>PEDIGREE_CAP)throw Error('血統研究容量上限');
 return raw;
}

function showPedigreeOutcomes(day,note=''){
 const status=$('pedigreeStudyStatus'),box=$('pedigreeStudyGroups');
 try{
  const locks=pedigreeLockIndex(),outcomes=pedigreeOutcomeIndex(locks),past=pedigreePast(locks,outcomes),compact=day.replaceAll('-','');
  const captured=[...locks.values()].filter(r=>r.snapshot.date===compact).length,matched=[...outcomes.values()].filter(r=>r.snapshot.date===compact).length;
  status.textContent='選択日：保存 '+captured+'R／照合 '+matched+'R／保留 '+(captured-matched)+'R。端末累計 '+past.length+'R（馬場未確認 '+past.filter(x=>x.lock.going==='未確認').length+'R）。'+note;
  const c=pedigreeCoverage(past);box.replaceChildren();
  box.append(el('p','父：同条件 '+c[0].total+'組／最低件数に到達 '+c[0].ready+'組','muted'));
  box.append(el('p','母父：同条件 '+c[1].total+'組／最低件数に到達 '+c[1].ready+'組','muted'));
 }catch(_){box.replaceChildren();status.textContent='血統研究記録を確認できません。既存記録は消しません。';}
}
function savePedigreeOutcomes(report,requested,day){
 if(!requested.length)return;
 const compact=day.replaceAll('-','');
 if(!report||report.version!=='owner-pedigree-anonymous-review-1'||report.date!==compact||report.status!=='reviewed'||
 report.additionalProviderReads!==0||![0,1].includes(report.sourceReadCount)||report.researchOnly!==true||report.officialJraVerified!==false||
 report.lineageIdentityVerified!==false||report.formalScoreReady!==false||report.actualPurchase!==false||
 report.raceCount!==requested.length||!Array.isArray(report.receipts)||report.observedRaceCount!==report.receipts.length||
 report.pendingRaceCount!==requested.length-report.receipts.length||report.receipts.length>requested.length||(!report.sourceReadCount&&report.receipts.length))throw Error('血統研究結果形式不正');
 const locks=pedigreeLockIndex(),existing=pedigreeOutcomeIndex(locks),allowed=new Map(requested.map(x=>[pedigreeId(x.snapshot),x.signature])),fresh=new Set();let added=0;
 for(const row of report.receipts){
  const s=validatePedigreeOutcome(row,locks),id=pedigreeId(s);
  if(s.date!==compact||fresh.has(id)||allowed.get(id)!==s.prestartSignature)throw Error('血統研究結果対象違い');
  fresh.add(id);if(!existing.has(id)){existing.set(id,row);added++;}
 }
 if(added){
  const raw=pedigreeRaw(existing);localStorage.setItem(PEDIGREE_RESULT_KEY,raw);
  if(localStorage.getItem(PEDIGREE_RESULT_KEY)!==raw)throw Error('血統研究保存未確認');
 }
 showPedigreeOutcomes(day,' 今回新規 '+added+'R／初回維持 '+(fresh.size-added)+'R。');
}

const PADDOCK_LOCK_KEY='keiba-nine-owner-paddock-study-lock-v1';
const PADDOCK_BANDS=['lower','middle','upper'];
const PADDOCK_CONTEXT=['track','surface','distanceM','turn','runnerCount'];
function paddockId(s){return s.date+'|'+s.track+'|'+s.race;}
function paddockList(key,cap){
 const raw=localStorage.getItem(key);if(raw&&raw.length>cap)throw Error('研究記録容量上限');
 const rows=JSON.parse(raw||'[]');if(!Array.isArray(rows)||rows.length>360)throw Error('研究記録形式不正');
 return rows;
}
function paddockMode(s,version){
 return s&&s.version===version&&s.contract==='paddock-relative-study-1'&&
  s.researchOnly===true&&s.officialJraVerified===false&&s.sourceTimestampVerified===false&&s.formalScoreReady===false&&s.actualPurchase===false&&
  /^20\d{6}$/.test(s.date)&&['札幌','函館','福島','新潟','東京','中山','中京','京都','阪神','小倉'].includes(s.track)&&
  Number.isInteger(s.race)&&s.race>=1&&s.race<=12&&['芝','ダート'].includes(s.surface)&&
  Number.isInteger(s.distanceM)&&s.distanceM>=800&&s.distanceM<=3600&&['右','左','直線'].includes(s.turn)&&
  Number.isInteger(s.runnerCount)&&s.runnerCount>=4&&s.runnerCount<=18;
}
function paddockReceiptShape(item){
 return item&&Object.keys(item).sort().join(',')==='signature,snapshot'&&
  typeof item.signature==='string'&&/^[a-f0-9]{64}$/.test(item.signature);
}
function validatePaddockLock(item){
 const s=item?.snapshot;
 if(!paddockReceiptShape(item)||!paddockMode(s,'owner-paddock-cohort-lock-1')||
    Object.keys(s).sort().join(',')!=='actualPurchase,capturedAt,contract,date,distanceM,formalScoreReady,officialJraVerified,race,researchOnly,runnerCount,runners,scheduledOffAt,sourceTimestampVerified,surface,track,turn,version'||
    !Number.isFinite(Date.parse(s.capturedAt))||!Number.isFinite(Date.parse(s.scheduledOffAt))||
    Date.parse(s.capturedAt)>=Date.parse(s.scheduledOffAt)||
    Date.parse(s.scheduledOffAt)-Date.parse(s.capturedAt)>86400000||
    new Date(s.capturedAt).toLocaleDateString('sv-SE',{timeZone:'Asia/Tokyo'}).replaceAll('-','')!==s.date||
    new Date(s.scheduledOffAt).toLocaleDateString('sv-SE',{timeZone:'Asia/Tokyo'}).replaceAll('-','')!==s.date||
    !Array.isArray(s.runners)||s.runners.length!==s.runnerCount)
  throw Error('パドック研究固定記録不正');
 let n=0;
 for(const r of s.runners){
  if(!Array.isArray(r)||r.length!==2||!Number.isInteger(r[0])||r[0]<=n||r[0]>18||
     !PADDOCK_BANDS.includes(r[1]))
   throw Error('パドック研究の馬番/区分不正');
  n=r[0];
 }
 if(new Set(s.runners.map(r=>r[1])).size<2)throw Error('区分差なし');
 return s;
}
function paddockLockIndex(){
 const index=new Map();
 for(const item of paddockList(PADDOCK_LOCK_KEY,600000)){
  const s=validatePaddockLock(item),id=paddockId(s);
  if(index.has(id))throw Error('パドック研究記録重複');
  index.set(id,item);
 }
 return index;
}


const PADDOCK_RESULT_KEY='keiba-nine-owner-paddock-study-outcomes-v1';
function validatePaddockOutcome(item,locks){
 const s=item?.snapshot,p=locks.get(s&&paddockId(s)),original=p?.snapshot;
 if(!paddockReceiptShape(item)||!paddockMode(s,'owner-paddock-cohort-outcome-1')||!p||
    Object.keys(s).sort().join(',')!=='actualPurchase,contract,counts,date,distanceM,formalScoreReady,observedAt,officialJraVerified,prestartSignature,race,researchOnly,runnerCount,sourceTimestampVerified,surface,track,turn,version'||
    s.prestartSignature!==p.signature||PADDOCK_CONTEXT.some(k=>s[k]!==original[k])||
    !Number.isFinite(Date.parse(s.observedAt))||Date.parse(s.observedAt)<Date.parse(original.scheduledOffAt))
  throw Error('パドック研究結果の署名/対象不一致');
 const rows=s.counts;
 if(!Array.isArray(rows)||rows.length!==3)throw Error('パドック集計不正');
 for(let i=0;i<3;i++){
  const c=rows[i],n=original.runners.filter(r=>r[1]===PADDOCK_BANDS[i]).length;
  if(!Array.isArray(c)||c.length!==4||c.some(x=>!Number.isInteger(x))||c[0]!==n||
      c[1]<0||c[1]>c[2]||c[2]>c[3]||c[3]>c[0])throw Error('パドック集計件数不正');
 }
 if([0,1,2,3].some(k=>rows.reduce((a,c)=>a+c[k],0)!==[s.runnerCount,1,2,3][k]))throw Error('着順不完全');
 return s;
}
function paddockOutcomeIndex(locks){
 const index=new Map();
 for(const row of paddockList(PADDOCK_RESULT_KEY,650000)){
  const s=validatePaddockOutcome(row,locks),id=paddockId(s);
  if(index.has(id))throw Error('パドック研究結果重複');
  index.set(id,row);
 }
 return index;
}
function paddockCohortGroups(rows){
 const groups=new Map();
 for(const row of rows){
  const s=row.snapshot,key=JSON.stringify(PADDOCK_CONTEXT.map(k=>s[k]));
  if(!groups.has(key))groups.set(key,{context:s,races:0,counts:Array.from({length:3},()=>[0,0,0,0]),bandRaces:[0,0,0]});
  const g=groups.get(key);g.races++;
  s.counts.forEach((c,i)=>{
   if(c[0])g.bandRaces[i]++;
   c.forEach((n,k)=>g.counts[i][k]+=n);
  });
 }
 return [...groups.values()].sort((a,b)=>b.races-a.races);
}
function showPaddockOutcomes(day,note=''){
 const status=$('paddockStudyStatus'),box=$('paddockStudyGroups');
 try{
  const locks=paddockLockIndex(),rows=[...paddockOutcomeIndex(locks).values()],
   compact=day.replaceAll('-',''),captured=[...locks.values()].filter(r=>r.snapshot.date===compact).length,
   matched=rows.filter(r=>r.snapshot.date===compact).length;
  const groups=paddockCohortGroups(rows);
  status.textContent='選択日：保存 '+captured+'R／照合 '+matched+'R／保留 '+(captured-matched)+
   'R。端末累計 '+rows.length+'R・同条件 '+groups.length+
   '組。初回記録を維持、保存後の署名再検証は未実施。'+note;
  box.replaceChildren();
  if(!groups.length){box.append(el('p','まだ照合できたパドック研究記録はありません。','muted'));return;}
  for(const g of groups){
   const s=g.context,d=el('details');
   d.append(el('summary',s.track+' '+s.surface+s.distanceM+'m '+s.turn+'・'+s.runnerCount+'頭｜'+g.races+'R'));
   const labels=['相対低値帯','相対中間帯','相対高値帯'];
   for(let i=0;i<3;i++){
    const [n,w,p,q]=g.counts[i],races=g.bandRaces[i],
     rate=k=>n?(100*k/n).toFixed(1)+'% ('+k+'/'+n+')':'—';
    d.append(el('p',labels[i]+'：'+races+'R・'+n+'頭｜1着 '+rate(w)+'｜連対 '+rate(p)+'｜3着内 '+rate(q)+
     (races<10||n<30?'（少数・参考）':'（記述統計）'),'muted'));
   }
   box.append(d);
  }
 }catch(_){box.replaceChildren();status.textContent='パドック研究記録を確認できません。既存記録は消しません。';}
}
function savePaddockOutcomes(report,requested,day){
 if(!requested.length)return;
 const compact=day.replaceAll('-','');
 if(!report||report.version!=='owner-paddock-cohort-review-1'||report.date!==compact||report.status!=='reviewed'||
    report.additionalProviderReads!==0||![0,1].includes(report.sourceReadCount)||report.researchOnly!==true||
    report.officialJraVerified!==false||report.sourceTimestampVerified!==false||report.formalScoreReady!==false||report.actualPurchase!==false||
    report.raceCount!==requested.length||!Array.isArray(report.receipts)||
    report.observedRaceCount!==report.receipts.length||report.pendingRaceCount!==requested.length-report.receipts.length||
    report.receipts.length>requested.length||(!report.sourceReadCount&&report.receipts.length))
  throw Error('パドック研究結果形式不正');
 const locks=paddockLockIndex(),existing=paddockOutcomeIndex(locks),allowed=new Map(requested.map(x=>[paddockId(x.snapshot),x.signature])),
  fresh=new Set();
 let added=0;
 for(const row of report.receipts){
  const s=validatePaddockOutcome(row,locks),id=paddockId(s);
  if(s.date!==compact||fresh.has(id)||allowed.get(id)!==s.prestartSignature)throw Error('パドック研究結果対象違い');
  fresh.add(id);if(!existing.has(id)){existing.set(id,row);added++;}
 }
 if(existing.size>360)throw Error('パドック研究保存上限');
 if(added){
  const raw=JSON.stringify([...existing.values()]);
  if(raw.length>650000)throw Error('パドック研究保管容量上限');
  localStorage.setItem(PADDOCK_RESULT_KEY,raw);
  if(localStorage.getItem(PADDOCK_RESULT_KEY)!==raw)throw Error('パドック研究保管未確認');
 }
 showPaddockOutcomes(day,' 今回新規 '+added+'R／初回維持 '+(fresh.size-added)+'R。');
}


const BODY_LOCK_KEY='keiba-nine-owner-body-study-lock-v1';
const BODY_BANDS=['under400','400to449','450to499','500plus'],CHANGE_BANDS=['minus10plus','minus2to9','near_zero','plus2to9','plus10plus','unknown'];
const BODY_CONTEXT=['track','surface','distanceM','turn','runnerCount'];
function bodyId(s){return s.date+'|'+s.track+'|'+s.race;}
function bodyList(key,cap){
 const raw=localStorage.getItem(key);if(raw&&raw.length>cap)throw Error('研究記録容量上限');
 const rows=JSON.parse(raw||'[]');if(!Array.isArray(rows)||rows.length>360)throw Error('研究記録形式不正');
 return rows;
}
function bodyMode(s,version){
 return s&&s.version===version&&s.contract==='body-change-study-1'&&
  s.researchOnly===true&&s.officialJraVerified===false&&s.sourceTimestampVerified===false&&s.formalScoreReady===false&&s.actualPurchase===false&&
  /^20\d{6}$/.test(s.date)&&['札幌','函館','福島','新潟','東京','中山','中京','京都','阪神','小倉'].includes(s.track)&&
  Number.isInteger(s.race)&&s.race>=1&&s.race<=12&&['芝','ダート'].includes(s.surface)&&
  Number.isInteger(s.distanceM)&&s.distanceM>=800&&s.distanceM<=3600&&['右','左','直線'].includes(s.turn)&&
  Number.isInteger(s.runnerCount)&&s.runnerCount>=4&&s.runnerCount<=18;
}
function bodyReceiptShape(item){
 return item&&Object.keys(item).sort().join(',')==='signature,snapshot'&&
  typeof item.signature==='string'&&/^[a-f0-9]{64}$/.test(item.signature);
}
function validateBodyLock(item){
 const s=item?.snapshot;
 if(!bodyReceiptShape(item)||!bodyMode(s,'owner-body-cohort-lock-1')||
    Object.keys(s).sort().join(',')!=='actualPurchase,capturedAt,contract,date,distanceM,formalScoreReady,officialJraVerified,race,researchOnly,runnerCount,runners,scheduledOffAt,sourceTimestampVerified,surface,track,turn,version'||
    !Number.isFinite(Date.parse(s.capturedAt))||!Number.isFinite(Date.parse(s.scheduledOffAt))||
    Date.parse(s.capturedAt)>=Date.parse(s.scheduledOffAt)||
    Date.parse(s.scheduledOffAt)-Date.parse(s.capturedAt)>86400000||
    new Date(s.capturedAt).toLocaleDateString('sv-SE',{timeZone:'Asia/Tokyo'}).replaceAll('-','')!==s.date||
    new Date(s.scheduledOffAt).toLocaleDateString('sv-SE',{timeZone:'Asia/Tokyo'}).replaceAll('-','')!==s.date||
    !Array.isArray(s.runners)||s.runners.length!==s.runnerCount)
  throw Error('馬体研究固定記録不正');
 let n=0;
 for(const r of s.runners){
  if(!Array.isArray(r)||r.length!==3||!Number.isInteger(r[0])||r[0]<=n||r[0]>18||
     !BODY_BANDS.includes(r[1])||!CHANGE_BANDS.includes(r[2]))
   throw Error('馬体研究の馬番/区分不正');
  n=r[0];
 }
 if(s.runners.every(r=>r[2]==='unknown'))throw Error('前走比なし');
 return s;
}
function bodyLockIndex(){
 const index=new Map();
 for(const item of bodyList(BODY_LOCK_KEY,600000)){
  const s=validateBodyLock(item),id=bodyId(s);
  if(index.has(id))throw Error('馬体研究記録重複');
  index.set(id,item);
 }
 return index;
}


const BODY_RESULT_KEY='keiba-nine-owner-body-study-outcomes-v1';
function validateBodyOutcome(item,locks){
 const s=item?.snapshot,p=locks.get(s&&bodyId(s)),original=p?.snapshot;
 if(!bodyReceiptShape(item)||!bodyMode(s,'owner-body-cohort-outcome-1')||!p||
    Object.keys(s).sort().join(',')!=='actualPurchase,bodyCounts,changeCounts,contract,date,distanceM,formalScoreReady,observedAt,officialJraVerified,prestartSignature,race,researchOnly,runnerCount,sourceTimestampVerified,surface,track,turn,version'||
    s.prestartSignature!==p.signature||BODY_CONTEXT.some(k=>s[k]!==original[k])||
    !Number.isFinite(Date.parse(s.observedAt))||Date.parse(s.observedAt)<Date.parse(original.scheduledOffAt))
  throw Error('馬体研究結果の署名/対象不一致');
 for(const [key,j,bands] of [['bodyCounts',1,BODY_BANDS],['changeCounts',2,CHANGE_BANDS]]){
  const rows=s[key];
  if(!Array.isArray(rows)||rows.length!==bands.length)throw Error('馬体研究集計不正');
  for(let i=0;i<bands.length;i++){
   const c=rows[i],n=original.runners.filter(r=>r[j]===bands[i]).length;
   if(!Array.isArray(c)||c.length!==4||c.some(x=>!Number.isInteger(x))||c[0]!==n||
      c[1]<0||c[1]>c[2]||c[2]>c[3]||c[3]>c[0])throw Error('馬体研究集計件数不正');
  }
  if([0,1,2,3].some(k=>rows.reduce((a,c)=>a+c[k],0)!==[s.runnerCount,1,2,3][k]))throw Error('着順不完全');
 }
 return s;
}
function bodyOutcomeIndex(locks){
 const index=new Map();
 for(const row of bodyList(BODY_RESULT_KEY,650000)){
  const s=validateBodyOutcome(row,locks),id=bodyId(s);
  if(index.has(id))throw Error('馬体研究結果重複');
  index.set(id,row);
 }
 return index;
}
function bodyCohortGroups(rows){
 const groups=new Map();
 for(const row of rows){
  const s=row.snapshot,key=JSON.stringify(BODY_CONTEXT.map(k=>s[k]));
  if(!groups.has(key))groups.set(key,{context:s,races:0,bodyCounts:Array.from({length:4},()=>[0,0,0,0]),
   changeCounts:Array.from({length:6},()=>[0,0,0,0]),bodyRaces:[0,0,0,0],changeRaces:[0,0,0,0,0,0]});
  const g=groups.get(key);g.races++;
  for(const field of ['body','change'])s[field+'Counts'].forEach((c,i)=>{
   if(c[0])g[field+'Races'][i]++;
   c.forEach((n,k)=>g[field+'Counts'][i][k]+=n);
  });
 }
 return [...groups.values()].sort((a,b)=>b.races-a.races);
}
function showBodyOutcomes(day,note=''){
 const status=$('bodyStudyStatus'),box=$('bodyStudyGroups');
 try{
  const locks=bodyLockIndex(),rows=[...bodyOutcomeIndex(locks).values()],
   compact=day.replaceAll('-',''),captured=[...locks.values()].filter(r=>r.snapshot.date===compact).length,
   matched=rows.filter(r=>r.snapshot.date===compact).length;
  const groups=bodyCohortGroups(rows);
  status.textContent='選択日：保存 '+captured+'R／照合 '+matched+'R／保留 '+(captured-matched)+
   'R。端末累計 '+rows.length+'R・同条件 '+groups.length+
   '組。初回記録を維持、保存後の署名再検証は未実施。'+note;
  box.replaceChildren();
  if(!groups.length){box.append(el('p','まだ照合できた馬体重・前走比研究記録はありません。','muted'));return;}
  for(const g of groups){
   const s=g.context,d=el('details');
   d.append(el('summary',s.track+' '+s.surface+s.distanceM+'m '+s.turn +
    '・'+s.runnerCount+'頭｜'+g.races+'R'));
   for(const [field,title,labels] of [['body','当日の計測体重帯',['400kg未満','400〜449kg','450〜499kg','500kg以上']],
    ['change','前走比の区分',['−10kg以下','−9〜−2kg','±1kg以内','＋2〜9kg','＋10kg以上','前走比不明']]]){
    d.append(el('h3',title));
    for(let i=0;i<labels.length;i++){
     const [n,w,p,q]=g[field+'Counts'][i],races=g[field+'Races'][i],
      rate=k=>n?(100*k/n).toFixed(1)+'% ('+k+'/'+n+')':'—';
     d.append(el('p',labels[i]+'：'+races+'R・'+n+'頭｜1着 '+rate(w)+'｜連対 '+rate(p)+'｜3着内 '+rate(q)+
      (races<10||n<30?'（少数・参考）':'（記述統計）'),'muted'));
    }
   }
   box.append(d);
  }
 }catch(_){box.replaceChildren();status.textContent='馬体重・前走比の研究記録を確認できません。既存記録は消しません。';}
}
function saveBodyOutcomes(report,requested,day){
 if(!requested.length)return;
 const compact=day.replaceAll('-','');
 if(!report||report.version!=='owner-body-cohort-review-1'||report.date!==compact||report.status!=='reviewed'||
    report.additionalProviderReads!==0||![0,1].includes(report.sourceReadCount)||report.researchOnly!==true||
    report.officialJraVerified!==false||report.sourceTimestampVerified!==false||report.formalScoreReady!==false||report.actualPurchase!==false||
    report.raceCount!==requested.length||!Array.isArray(report.receipts)||
    report.observedRaceCount!==report.receipts.length||report.pendingRaceCount!==requested.length-report.receipts.length||
    report.receipts.length>requested.length||(!report.sourceReadCount&&report.receipts.length))
  throw Error('馬体研究結果形式不正');
 const locks=bodyLockIndex(),existing=bodyOutcomeIndex(locks),allowed=new Map(requested.map(x=>[bodyId(x.snapshot),x.signature])),
  fresh=new Set();
 let added=0;
 for(const row of report.receipts){
  const s=validateBodyOutcome(row,locks),id=bodyId(s);
  if(s.date!==compact||fresh.has(id)||allowed.get(id)!==s.prestartSignature)throw Error('馬体研究結果対象違い');
  fresh.add(id);if(!existing.has(id)){existing.set(id,row);added++;}
 }
 if(existing.size>360)throw Error('馬体研究保存上限');
 if(added){
  const raw=JSON.stringify([...existing.values()]);
  if(raw.length>650000)throw Error('馬体研究保管容量上限');
  localStorage.setItem(BODY_RESULT_KEY,raw);
  if(localStorage.getItem(BODY_RESULT_KEY)!==raw)throw Error('馬体研究保管未確認');
 }
 showBodyOutcomes(day,' 今回新規 '+added+'R／初回維持 '+(fresh.size-added)+'R。');
}


const DRAW_LOCK_KEY='keiba-nine-owner-draw-weight-lock-v1';
const DRAW_FRAME_BANDS=['inner','middle','outer'],DRAW_KG_BANDS=['lighter','close','heavier'];
const DRAW_CONTEXT=['track','surface','distanceM','turn','going','runnerCount'];
function drawId(s){return s.date+'|'+s.track+'|'+s.race;}
function drawList(key,cap){
 const raw=localStorage.getItem(key);if(raw&&raw.length>cap)throw Error('研究記録容量上限');
 const rows=JSON.parse(raw||'[]');if(!Array.isArray(rows)||rows.length>360)throw Error('研究記録形式不正');
 return rows;
}
function drawMode(s,version){
 return s&&s.version===version&&s.contract==='draw-weight-cohort-1'&&
  s.researchOnly===true&&s.officialJraVerified===false&&s.formalScoreReady===false&&s.actualPurchase===false&&
  /^20\d{6}$/.test(s.date)&&['札幌','函館','福島','新潟','東京','中山','中京','京都','阪神','小倉'].includes(s.track)&&
  Number.isInteger(s.race)&&s.race>=1&&s.race<=12&&['芝','ダート'].includes(s.surface)&&
  Number.isInteger(s.distanceM)&&s.distanceM>=800&&s.distanceM<=3600&&['右','左','直線'].includes(s.turn)&&
  ['良','稍重','重','不良','未確認'].includes(s.going)&&Number.isInteger(s.runnerCount)&&s.runnerCount>=4&&s.runnerCount<=18;
}
function drawReceiptShape(item){
 return item&&Object.keys(item).sort().join(',')==='signature,snapshot'&&
  typeof item.signature==='string'&&/^[a-f0-9]{64}$/.test(item.signature);
}
function validateDrawLock(item){
 const s=item?.snapshot;
 if(!drawReceiptShape(item)||!drawMode(s,'owner-draw-weight-lock-1')||
    Object.keys(s).sort().join(',')!=='actualPurchase,capturedAt,contract,date,distanceM,formalScoreReady,going,officialJraVerified,race,researchOnly,runnerCount,runners,scheduledOffAt,surface,track,turn,version'||
    !Number.isFinite(Date.parse(s.capturedAt))||!Number.isFinite(Date.parse(s.scheduledOffAt))||
    Date.parse(s.capturedAt)>=Date.parse(s.scheduledOffAt)||
    Date.parse(s.scheduledOffAt)-Date.parse(s.capturedAt)>7*86400000||
    new Date(s.scheduledOffAt).toLocaleDateString('sv-SE',{timeZone:'Asia/Tokyo'}).replaceAll('-','')!==s.date||
    !Array.isArray(s.runners)||s.runners.length!==s.runnerCount)
  throw Error('枠斤量固定記録不正');
 let n=0,band=-1;
 for(const r of s.runners){
  if(!Array.isArray(r)||r.length!==3||!Number.isInteger(r[0])||r[0]<=n||r[0]>18||
     !DRAW_FRAME_BANDS.includes(r[1])||!DRAW_KG_BANDS.includes(r[2])||DRAW_FRAME_BANDS.indexOf(r[1])<band)
   throw Error('枠斤量の馬番/区分不正');
  n=r[0];band=DRAW_FRAME_BANDS.indexOf(r[1]);
 }
 return s;
}
function drawLockIndex(){
 const index=new Map();
 for(const item of drawList(DRAW_LOCK_KEY,600000)){
  const s=validateDrawLock(item),id=drawId(s);
  if(index.has(id))throw Error('枠斤量記録重複');
  index.set(id,item);
 }
 return index;
}


const DRAW_RESULT_KEY='keiba-nine-owner-draw-weight-outcomes-v1';
function validateDrawOutcome(item,locks){
 const s=item?.snapshot,p=locks.get(s&&drawId(s)),original=p?.snapshot;
 if(!drawReceiptShape(item)||!drawMode(s,'owner-draw-weight-outcome-1')||!p||
    Object.keys(s).sort().join(',')!=='actualPurchase,contract,date,distanceM,formalScoreReady,frameCounts,going,observedAt,officialJraVerified,prestartSignature,race,researchOnly,runnerCount,surface,track,turn,version,weightCounts'||
    s.prestartSignature!==p.signature||DRAW_CONTEXT.some(k=>s[k]!==original[k])||
    !Number.isFinite(Date.parse(s.observedAt))||Date.parse(s.observedAt)<Date.parse(original.scheduledOffAt))
  throw Error('枠斤量結果の署名/対象不一致');
 for(const [key,j,bands] of [['frameCounts',1,DRAW_FRAME_BANDS],['weightCounts',2,DRAW_KG_BANDS]]){
  const rows=s[key];
  if(!Array.isArray(rows)||rows.length!==3)throw Error('枠斤量集計不正');
  for(let i=0;i<3;i++){
   const c=rows[i],n=original.runners.filter(r=>r[j]===bands[i]).length;
   if(!Array.isArray(c)||c.length!==4||c.some(x=>!Number.isInteger(x))||c[0]!==n||
      c[1]<0||c[1]>c[2]||c[2]>c[3]||c[3]>c[0])throw Error('枠斤量集計件数不正');
  }
  if([0,1,2,3].some(k=>rows.reduce((a,c)=>a+c[k],0)!==[s.runnerCount,1,2,3][k]))throw Error('着順不完全');
 }
 return s;
}
function drawOutcomeIndex(locks){
 const index=new Map();
 for(const row of drawList(DRAW_RESULT_KEY,650000)){
  const s=validateDrawOutcome(row,locks),id=drawId(s);
  if(index.has(id))throw Error('枠斤量結果重複');
  index.set(id,row);
 }
 return index;
}
function drawCohortGroups(rows){
 const groups=new Map();
 for(const row of rows){
  const s=row.snapshot,key=JSON.stringify(DRAW_CONTEXT.map(k=>s[k]));
  if(!groups.has(key))groups.set(key,{context:s,races:0,frameCounts:Array.from({length:3},()=>[0,0,0,0]),
   weightCounts:Array.from({length:3},()=>[0,0,0,0]),frameRaces:[0,0,0],weightRaces:[0,0,0]});
  const g=groups.get(key);g.races++;
  for(const field of ['frame','weight'])s[field+'Counts'].forEach((c,i)=>{
   if(c[0])g[field+'Races'][i]++;
   c.forEach((n,k)=>g[field+'Counts'][i][k]+=n);
  });
 }
 return [...groups.values()].sort((a,b)=>b.races-a.races);
}
let drawCalibrationSource=null;
function drawCalibrationSourceKey(){
 return JSON.stringify([DRAW_LOCK_KEY,DRAW_RESULT_KEY].map(k=>localStorage.getItem(k)));
}
function refreshDrawCalibration(){
 if(drawCalibrationSource===null)return;
 let same=false;
 try{same=drawCalibrationSourceKey()===drawCalibrationSource;}catch(_){}
 if(same)return;
 drawCalibrationSource=null;
 $('drawCalibrationRows').replaceChildren();
 $('drawCalibrationStatus').textContent='保存記録が変わりました。再確認してください。';
}
function checkedDrawCalibration(report,received){
 const expected=[['frameCounts','layout'],['frameCounts','known_going'],['weightCounts','layout'],['weightCounts','known_going']];
 const count=(v,max)=>Number.isInteger(v)&&v>=0&&v<=max;
 if(!report||report.version!=='owner-draw-weight-calibration-1'||report.received!==received||
    !count(report.verified,received)||report.researchOnly!==true||report.officialJraVerified!==false||
    report.formalScoreReady!==false||report.actualPurchase!==false||report.additionalProviderReads!==0||
    !Array.isArray(report.comparisons)||report.comparisons.length!==4)throw Error('枠斤量の検証応答不正');
 for(let i=0;i<4;i++){
  const m=report.comparisons[i];
  if(!m||m.field!==expected[i][0]||m.context!==expected[i][1]||
     !['tested','days','varied','historyHold','supportHold','lateHold','unknownGoing'].every(k=>count(m[k],report.verified))||
     m.tested+m.historyHold+m.supportHold+m.unknownGoing!==report.verified||
     m.days>m.tested||m.varied>m.tested||m.lateHold>m.historyHold+m.supportHold||
     (m.context==='layout'&&m.unknownGoing!==0)||
     m.show!==(m.tested>=10&&m.days>=3)||
     m.sampleTargetMet!==(m.tested>=30&&m.days>=5&&m.varied>=20)||
     !['winLoss','winBaseline','top3Loss','top3Baseline'].every(k=>m.show?
      typeof m[k]==='number'&&Number.isFinite(m[k])&&m[k]>=0&&m[k]<=1:m[k]===null))
   throw Error('枠斤量の検証件数不正');
 }
 return report;
}
function renderDrawCalibration(report){
 const host=$('drawCalibrationRows'),status=$('drawCalibrationStatus');
 host.replaceChildren();
 status.textContent='署名確認 '+report.verified+'/'+report.received+'R（未確認 '+(report.received-report.verified)+'Rは除外）。JRDB暫定照合の研究。';
 for(const m of report.comparisons){
  const title=(m.field==='frameCounts'?'枠位置':'相対斤量')+'｜'+(m.context==='layout'?'コース・頭数':'同条件＋事前馬場');
  const detail=el('details',undefined,'arc-failure-row');
  detail.append(el('summary',title+'｜比較 '+m.tested+'R・'+m.days+'日'));
  detail.append(el('p','過去同条件なし '+m.historyHold+'R／区分資料不足 '+m.supportHold+'R／馬場未確認 '+m.unknownGoing+'R。うち照合遅れを含む保留 '+m.lateHold+'R。','muted'));
  if(m.show){
   for(const [label,base,loss] of [['1着',m.winBaseline,m.winLoss],['3着内',m.top3Baseline,m.top3Loss]]){
    const d=base-loss;
    detail.append(el('p',label+'：頭数基準 '+base.toFixed(3)+'／区分評価 '+loss.toFixed(3)+'／改善幅 '+(d>=0?'+':'')+d.toFixed(3)));
   }
   detail.append(el('p',m.sampleTargetMet?'件数目安到達・独立検証前':'長期検証の資料不足','muted'));
  }else detail.append(el('p','誤差比較は10R・3日以上まで保留。','muted'));
  host.append(detail);
 }
}

function showDrawOutcomes(day,note=''){
 refreshDrawCalibration();
 const status=$('drawOutcomeStatus'),box=$('drawOutcomeGroups');
 try{
  const locks=drawLockIndex(),rows=[...drawOutcomeIndex(locks).values()],
   compact=day.replaceAll('-',''),captured=[...locks.values()].filter(r=>r.snapshot.date===compact).length,
   matched=rows.filter(r=>r.snapshot.date===compact).length;
  const groups=drawCohortGroups(rows);
  status.textContent='選択日：保存 '+captured+'R／照合 '+matched+'R／保留 '+(captured-matched)+
   'R。端末累計 '+rows.length+'R・同条件 '+groups.length+
   '組。初回記録を維持、保存後の署名再検証は未実施。'+note;
  box.replaceChildren();
  if(!groups.length){box.append(el('p','まだ照合できた枠・斤量研究記録はありません。','muted'));return;}
  for(const g of groups){
   const s=g.context,d=el('details');
   d.append(el('summary',s.track+' '+s.surface+s.distanceM+'m '+s.turn+'・馬場'+s.going+
    '・'+s.runnerCount+'頭｜'+g.races+'R'));
   for(const [field,title,labels] of [['frame','枠位置',['内（1〜2枠）','中（3〜6枠）','外（7〜8枠）']],
    ['weight','同一Rの中央値比',['軽め（1kg超軽い）','近い（±1kg）','重め（1kg超重い）']]]){
    d.append(el('h3',title));
    for(let i=0;i<3;i++){
     const [n,w,p,q]=g[field+'Counts'][i],races=g[field+'Races'][i],
      rate=k=>n?(100*k/n).toFixed(1)+'% ('+k+'/'+n+')':'—';
     d.append(el('p',labels[i]+'：'+races+'R・'+n+'頭｜1着 '+rate(w)+'｜連対 '+rate(p)+'｜3着内 '+rate(q)+
      (races<10||n<30?'（少数・参考）':'（記述統計）'),'muted'));
    }
   }
   box.append(d);
  }
 }catch(_){box.replaceChildren();status.textContent='枠・斤量の研究記録を確認できません。既存記録は消しません。';}
}
function saveDrawOutcomes(report,requested,day){
 if(!requested.length)return;
 const compact=day.replaceAll('-','');
 if(!report||report.version!=='owner-draw-weight-review-1'||report.date!==compact||report.status!=='reviewed'||
    report.additionalProviderReads!==0||![0,1].includes(report.sourceReadCount)||report.researchOnly!==true||
    report.officialJraVerified!==false||report.formalScoreReady!==false||report.actualPurchase!==false||
    report.raceCount!==requested.length||!Array.isArray(report.receipts)||
    report.observedRaceCount!==report.receipts.length||report.pendingRaceCount!==requested.length-report.receipts.length||
    report.receipts.length>requested.length||(!report.sourceReadCount&&report.receipts.length))
  throw Error('枠斤量結果形式不正');
 const locks=drawLockIndex(),existing=drawOutcomeIndex(locks),allowed=new Map(requested.map(x=>[drawId(x.snapshot),x.signature])),
  fresh=new Set();
 let added=0;
 for(const row of report.receipts){
  const s=validateDrawOutcome(row,locks),id=drawId(s);
  if(s.date!==compact||fresh.has(id)||allowed.get(id)!==s.prestartSignature)throw Error('枠斤量結果対象違い');
  fresh.add(id);if(!existing.has(id)){existing.set(id,row);added++;}
 }
 if(existing.size>360)throw Error('枠斤量保存上限');
 if(added){
  const raw=JSON.stringify([...existing.values()]);
  if(raw.length>650000)throw Error('枠斤量保管容量上限');
  localStorage.setItem(DRAW_RESULT_KEY,raw);
  if(localStorage.getItem(DRAW_RESULT_KEY)!==raw)throw Error('枠斤量保管未確認');
 }
 showDrawOutcomes(day,' 今回新規 '+added+'R／初回維持 '+(fresh.size-added)+'R。');
}

const FACTOR_PRESTART_KEY='keiba-nine-owner-factor-observations-v1';
const FACTOR_OUTCOME_KEY='keiba-nine-owner-factor-outcomes-v1';
const FACTOR_OUTCOME_FACTORS=['training','recent','course_distance','pace','ground','pedigree',
 'draw_weight','jockey_stable','rotation','body_condition'];
const FACTOR_OUTCOME_NAMES=['調教','近走','コース・距離','展開・脚質','馬場','血統',
 '枠・斤量','騎手・厩舎','ローテーション','馬体重'];
const FACTOR_OUTCOME_BANDS=['S','A','B','C','未評価'];
function factorIdentity(s){return s.date+'|'+s.track+'|'+s.race;}
function factorLocalList(key,limit){
 const raw=localStorage.getItem(key);
 if(raw&&raw.length>limit)throw Error('研究記録の容量超過');
 const rows=JSON.parse(raw||'[]');
 if(!Array.isArray(rows)||rows.length>360)throw Error('研究記録の件数不正');
 return rows;
}
// Match the server's research-6 receipt shape before admitting a local record.
// Shape verification is not HMAC verification; the signed server check is separate.
function factorReceiptTime(value){
 return typeof value==='string'&&/(?:Z|[+-]\d{2}:\d{2})$/.test(value)?Date.parse(value):NaN;
}
function factorPrestartIndex(){
 const rows=factorLocalList(FACTOR_PRESTART_KEY,1500000),map=new Map();
 const weights=[30,3,17,17,12,6,3,10,1,1];
 for(const item of rows){
  const s=item?.snapshot,withClass=s?.version==='owner-factor-observation-lock-2';
  const fields='actualPurchase,capturedAt,date,factorKeys,formalScoreReady,horses,officialJraVerified,policyVersion,race,researchOnly,runnerCount,scheduledOffAt,sourceKind,status,track,version'.split(',');
  if(withClass)fields.push('raceClass');
  if(!s||Object.keys(item).sort().join(',')!=='signature,snapshot'||
     Object.keys(s).sort().join(',')!==fields.sort().join(',')||
     (withClass?!['新馬','未勝利','1勝クラス','2勝クラス','3勝クラス','オープン','L','G3','G2','G1'].includes(s.raceClass):s.version!=='owner-factor-observation-lock-1')||s.policyVersion!=='research-6'||
     s.sourceKind!=='same-request-seven-factor-research'||
     !['partial','partial_held'].includes(s.status)||s.researchOnly!==true||
     s.formalScoreReady!==false||s.officialJraVerified!==false||
     s.actualPurchase!==false||typeof s.date!=='string'||!/^20\d{6}$/.test(s.date)||
     !['札幌','函館','福島','新潟','東京','中山','中京','京都','阪神','小倉'].includes(s.track)||
     !Number.isInteger(s.race)||s.race<1||s.race>12||
     typeof item.signature!=='string'||!/^[a-f0-9]{64}$/.test(item.signature)||
     JSON.stringify(s.factorKeys)!==JSON.stringify(FACTOR_OUTCOME_FACTORS)||
     !Number.isInteger(s.runnerCount)||s.runnerCount<4||s.runnerCount>18||
     !Array.isArray(s.horses)||s.horses.length!==s.runnerCount)
   throw Error('発走前研究採点の形式不正');
  const captured=factorReceiptTime(s.capturedAt),off=factorReceiptTime(s.scheduledOffAt);
  if(!Number.isFinite(captured)||!Number.isFinite(off)||captured>=off||off-captured>7*86400000||
     new Date(off).toLocaleDateString('sv-SE',{timeZone:'Asia/Tokyo'}).replaceAll('-','')!==s.date)
   throw Error('発走前研究採点の日時不正');
  let last=0;
  for(const h of s.horses){
   if(!h||Object.keys(h).sort().join(',')!=='number,slots'||
      !Number.isInteger(h.number)||h.number<=last||h.number>18||
      !Array.isArray(h.slots)||h.slots.length!==10)
    throw Error('研究採点の馬番・項目不正');
   last=h.number;
   let assessed=0;
   for(let j=0;j<10;j++){
    const slot=h.slots[j],weight=weights[j];
    if(!Array.isArray(slot)||slot.length!==2)throw Error('研究採点の項目形式不正');
    const [grade,units]=slot;
    if(grade==='未評価'){
     if(units!==null)throw Error('未評価は点数なし');
     continue;
    }
    if([5,6,9].includes(j)||!['S','A','B','C'].includes(grade)||
       !Number.isInteger(units)||units<0||units>weight*10000||
       (j<2&&units!==Math.floor(({S:3,A:2,B:1,C:0})[grade]*weight/3)*10000))
     throw Error('研究採点の点数不正');
    assessed+=weight;
   }
   if(assessed<30||assessed>90)throw Error('評価済み配点不正');
  }
  const id=factorIdentity(s);
  if(map.has(id))throw Error('研究採点重複');
  map.set(id,item);
 }
 return map;
}
function validateFactorOutcome(item,prestart){
 const s=item?.snapshot, original=s&&prestart.get(factorIdentity(s)), p=original?.snapshot;
 if(!p||Object.keys(item).sort().join(',')!=='signature,snapshot'||
    Object.keys(s).sort().join(',')!==
     'actualPurchase,bands,counts,date,factorKeys,formalScoreReady,observedAt,officialJraVerified,policyVersion,prestartSignature,race,researchOnly,runnerCount,sourceKind,track,version'||
    s.version!=='owner-factor-outcome-observation-1'||s.policyVersion!=='research-6'||
    s.sourceKind!=='jrdb-tse-provisional-full-roster'||
    s.researchOnly!==true||s.officialJraVerified!==false||s.formalScoreReady!==false||
    s.actualPurchase!==false||s.prestartSignature!==original.signature||
    typeof item.signature!=='string'||!/^[a-f0-9]{64}$/.test(item.signature)||
    s.date!==p.date||s.track!==p.track||s.race!==p.race||
    s.runnerCount!==p.runnerCount||!Number.isFinite(factorReceiptTime(s.observedAt))||
    factorReceiptTime(s.observedAt)<factorReceiptTime(p.scheduledOffAt)||
    JSON.stringify(s.factorKeys)!==JSON.stringify(FACTOR_OUTCOME_FACTORS)||
    JSON.stringify(s.bands)!==JSON.stringify(FACTOR_OUTCOME_BANDS)||
    !Array.isArray(s.counts)||s.counts.length!==10)
  throw Error('成績研究と発走前記録の不一致');
 for(let i=0;i<10;i++){
  const counts=s.counts[i];
  if(!Array.isArray(counts)||counts.length!==5)throw Error('研究成績の評価別件数不正');
  for(let j=0;j<5;j++){
   const cell=counts[j],n=p.horses.filter(h=>h.slots[i][0]===FACTOR_OUTCOME_BANDS[j]).length;
   if(!Array.isArray(cell)||cell.length!==4||cell.some(x=>!Number.isInteger(x))||
      cell[0]!==n||cell[1]<0||cell[1]>cell[2]||cell[2]>cell[3]||cell[3]>cell[0])
    throw Error('研究成績の件数不一致');
  }
  if([0,1,2,3].some((k)=>counts.reduce((sum,c)=>sum+c[k],0)!==[p.runnerCount,1,2,3][k]))
   throw Error('全頭分の研究成績が揃っていません');
 }
 return s;
}
function factorOutcomeHistory(prestart){
 const rows=factorLocalList(FACTOR_OUTCOME_KEY,900000),ids=new Set();
 for(const item of rows){
  const s=validateFactorOutcome(item,prestart),id=factorIdentity(s);
  if(ids.has(id))throw Error('研究成績の重複');
  ids.add(id);
 }
 return {rows,ids};
}
function totalsForFactorOutcomes(rows){
 const matrix=Array.from({length:10},()=>Array.from({length:5},()=>[0,0,0,0]));
 for(const row of rows)
  row.snapshot.counts.forEach((bands,i)=>bands.forEach((cell,j)=>
   cell.forEach((n,k)=>matrix[i][j][k]+=n)));
 return matrix;
}
function renderFactorOutcomeScope(target,title,rows){
 target.replaceChildren();
 const total=rows.reduce((n,r)=>n+r.snapshot.runnerCount,0);
 target.append(el('h3',title+'：'+rows.length+'R／'+total+'頭'));
 if(!rows.length){target.append(el('p','照合済みの研究採点はまだありません。','muted'));return;}
 const matrix=totalsForFactorOutcomes(rows);
 for(let i=0;i<10;i++){
  const section=el('details');
  const assessed=matrix[i].slice(0,4).reduce((sum,c)=>sum+c[0],0);
  section.append(el('summary',FACTOR_OUTCOME_NAMES[i]+'（評価済 '+assessed+'頭／未評価 '+matrix[i][4][0]+'頭）'));
  if(!assessed)section.append(el('p','評価済みの対象馬がいないため率は未集計。','muted'));
  else for(let j=0;j<4;j++){
   const [n,w,p,q]=matrix[i][j];
   const rate=(k)=>n?(100*k/n).toFixed(1)+'% ('+k+'/'+n+')':'—';
   section.append(el('p',FACTOR_OUTCOME_BANDS[j]+'：'+n+'頭｜1着 '+rate(w)+
    '｜連対 '+rate(p)+'｜3着内 '+rate(q),'muted'));
  }
  target.append(section);
 }
}
// Existing signed research-6 grades only. No score or receipt is rewritten.
// These display arrays are regression-checked against evaluation_policy.py.
const FACTOR_STUDY_RESEARCH_WEIGHTS=[30,3,17,17,12,6,3,10,1,1];
const FACTOR_STUDY_APPROVED_RAW=[30,3,17,17,15,6,5,10,1,1];
const FACTOR_STUDY_RAW_TOTAL=FACTOR_STUDY_APPROVED_RAW.reduce((a,b)=>a+b,0);
const FACTOR_STUDY_MIN={races:30,days:5,varied:20,laterRaces:10};
// Outranking a lower finish group gives 1 credit; a tied grade 0.5.
// All tied grades are retained (50%), not cherry-picked away.
function factorGradeAgreement(cells,column){
 if(cells[4][0]!==0)return null;
 const n=cells.slice(0,4).reduce((a,c)=>a+c[0],0);
 const positive=cells.slice(0,4).reduce((a,c)=>a+c[column],0);
 if(n<4||positive!==(column===1?1:3)||positive>=n)return null;
 let doubleCredit=0;
 for(let i=0;i<4;i++)for(let j=0;j<4;j++){
  const p=cells[i][column],q=cells[j][0]-cells[j][column];
  doubleCredit+=p*q*(i<j?2:i===j?1:0);
 }
 return doubleCredit/(2*positive*(n-positive));
}
function factorAgreementSlice(rows,index){
 let races=0,varied=0,win=0,top3=0,heads=0;const days=new Set();
 for(const r of rows){
  const cells=r.snapshot.counts[index],w=factorGradeAgreement(cells,1),q=factorGradeAgreement(cells,3);
  if(w===null||q===null)continue;
  races++;heads+=r.snapshot.runnerCount;days.add(r.snapshot.date);
  if(cells.slice(0,4).filter(c=>c[0]>0).length>1)varied++;
  win+=w;top3+=q;
 }
 return {races,days:days.size,varied,heads,win:races?win/races:null,top3:races?top3/races:null};
}
function factorTemporalSplit(rows){
 const dates=[...new Set(rows.map(r=>r.snapshot.date))].sort();
 if(dates.length<2)return {dates,earlier:[],later:[],earlyDates:[],lateDates:[]};
 const cut=Math.max(1,Math.floor(dates.length*2/3)),earlyDates=dates.slice(0,cut),lateDates=dates.slice(cut);
 const later=new Set(lateDates);
 return {dates,earlier:rows.filter(r=>!later.has(r.snapshot.date)),later:rows.filter(r=>later.has(r.snapshot.date)),earlyDates,lateDates};
}
function factorWeightStudy(prestart,rows){
 const frozen=[...prestart.values()],total=frozen.reduce((n,r)=>n+r.snapshot.runnerCount,0);
 const observed=rows.reduce((n,r)=>n+r.snapshot.runnerCount,0),split=factorTemporalSplit(rows);
 const factors=FACTOR_OUTCOME_FACTORS.map((key,index)=>{
  let assessed=0,completeSaved=0;
  for(const r of frozen){
   const n=r.snapshot.horses.filter(h=>h.slots[index][0]!=='未評価').length;
   assessed+=n;if(n===r.snapshot.runnerCount)completeSaved++;
  }
  const observedAssessed=rows.reduce((n,r)=>n+r.snapshot.runnerCount-r.snapshot.counts[index][4][0],0);
  const whole=factorAgreementSlice(rows,index),early=factorAgreementSlice(split.earlier,index),late=factorAgreementSlice(split.later,index);
  const enough=whole.races>=FACTOR_STUDY_MIN.races&&whole.days>=FACTOR_STUDY_MIN.days&&whole.varied>=FACTOR_STUDY_MIN.varied&&late.races>=FACTOR_STUDY_MIN.laterRaces;
  const status=!total?'保存記録なし':!assessed?'未評価（採点未実施）':!whole.races?'全頭評価・照合なし':
   !whole.varied?'評価差なし（全同点）':enough?'件数目安到達・要独立検証':'比較件数不足';
  return {key,index,assessed,completeSaved,observedAssessed,whole,early,late,status,enough};
 });
 return {saved:frozen.length,total,compared:rows.length,observed,split,factors};
}
function factorStudyRate(n){
 return n===null?'未集計':(n*100).toFixed(1)+'%';
}
function factorStudyPeriod(days){
 if(!days.length)return '未分割';
 const fmt=d=>d.slice(0,4)+'/'+d.slice(4,6)+'/'+d.slice(6);
 return days.length===1?fmt(days[0]):fmt(days[0])+'〜'+fmt(days[days.length-1]);
}
// Expanding-history evaluation on actual prestart grade locks. A date alone
// is NOT proof of availability: each earlier result must have been observed
// strictly before the target lock, including when old results were fetched late.
// The grade-band model is for diagnostic loss only (not a production probability).
const FACTOR_CALIBRATION_MIN={heads:12,races:5,days:2,smoothing:12,showRaces:10,showDays:3,
 targetRaces:30,targetDays:5,variedRaces:20};
function factorCalibrationTime(value){
 return typeof value==='string'&&/(?:Z|[+-]\d{2}:\d{2})$/.test(value)?Date.parse(value):NaN;
}
function factorCalibrationCases(prestart,rows,index){
 const cases=[];
 for(const row of rows){
  const o=row.snapshot,p=prestart.get(factorIdentity(o))?.snapshot,cells=o.counts[index];
  if(!p||factorGradeAgreement(cells,3)===null)continue;
  const captured=factorCalibrationTime(p.capturedAt),off=factorCalibrationTime(p.scheduledOffAt),
   observed=factorCalibrationTime(o.observedAt);
  cases.push({id:factorIdentity(o),date:o.date,runnerCount:p.runnerCount,cells,captured,observed,
   timeOK:[captured,off,observed].every(Number.isFinite)&&captured<off&&off<=observed});
 }
 return cases.sort((a,b)=>a.id<b.id?-1:a.id>b.id?1:0);
}
function factorCalibrationStudy(prestart,rows,index,targetIds=null){
 const cases=factorCalibrationCases(prestart,rows,index),m=FACTOR_CALIBRATION_MIN;
 const targets=targetIds===null?cases:cases.filter(r=>targetIds.has(r.id));
 const testedDays=new Set();let tested=0,varied=0,timeHold=0,historyHold=0,supportHold=0,lateHold=0,loss=0,baselineLoss=0;
 for(const target of targets){
  if(!target.timeOK){timeHold++;continue;}
  const history=cases.filter(r=>r.timeOK&&r.date<target.date&&r.runnerCount===target.runnerCount);
  const prior=history.filter(r=>r.observed<target.captured);
  if(!prior.length){historyHold++;if(history.length)lateHold++;continue;}
  const support=Array.from({length:4},()=>({heads:0,top3:0,races:0,days:new Set()}));
  for(const r of prior)r.cells.slice(0,4).forEach((c,g)=>{
   if(c[0]===0)return;
   const b=support[g];b.heads+=c[0];b.top3+=c[3];b.races++;b.days.add(r.date);
  });
  if(target.cells.slice(0,4).some((c,g)=>c[0]>0&&
     (support[g].heads<m.heads||support[g].races<m.races||support[g].days.size<m.days))){
   supportHold++;if(prior.length<history.length)lateHold++;continue;
  }
  const n=target.runnerCount,base=3/n;
  let raceLoss=0,baseLoss=0;
  target.cells.slice(0,4).forEach((c,g)=>{
   if(c[0]===0)return;
   const b=support[g],prob=(b.top3+m.smoothing*base)/(b.heads+m.smoothing);
   // Exact marginal Brier loss from counts; no individual finishing order.
   raceLoss+=c[3]*(1-prob)**2+(c[0]-c[3])*prob**2;
   baseLoss+=c[3]*(1-base)**2+(c[0]-c[3])*base**2;
  });
  tested++;testedDays.add(target.date);
  if(target.cells.slice(0,4).filter(c=>c[0]>0).length>1)varied++;
  loss+=raceLoss/n;baselineLoss+=baseLoss/n;
 }
 const days=testedDays.size,show=tested>=m.showRaces&&days>=m.showDays;
 const enough=tested>=m.targetRaces&&days>=m.targetDays&&varied>=m.variedRaces;
 return {complete:targets.length,tested,days,varied,timeHold,historyHold,supportHold,lateHold,
  loss:tested?loss/tested:null,baseline:tested?baselineLoss/tested:null,show,enough};
}
// Fixed groups use intersection of fully graded races for BOTH the history
// and the test. Common support and identical date/field-size cutoff keep
// single-factor comparisons paired. These are standalone marginal models,
// not multivariate effects, official results, or weight recommendations.
const COMMON_FACTOR_SCOPES=[
 {key:'core',indices:[0,1],label:'調教・近走（2項目）'},
 {key:'major',indices:[0,1,2,3,4],label:'主要5項目'},
 {key:'research',indices:[0,1,2,3,4,7,8],label:'研究評価7項目'}
];
// A descriptive sensitivity analysis on already paired evaluation losses.
// Positive difference favours the left factor. Excluding a day changes
// only the evaluation sample, not the fitted historical models.
function commonPairStability(days,i,j,event){
 const paired=[...days.entries()].sort(([a],[b])=>a.localeCompare(b)).map(([,d])=>({
  races:d.races,diff:d.byFactor[j][event]-d.byFactor[i][event]
 }));
 const races=paired.reduce((s,d)=>s+d.races,0);
 if(paired.length<2||!races||paired.some(d=>d.races<=0))return null;
 const diff=paired.reduce((s,d)=>s+d.diff,0);
 const omitted=paired.map(d=>(diff-d.diff)/(races-d.races));
 const signs={left:0,tied:0,right:0};
 for(const d of paired){
  const x=d.diff/d.races;
  signs[x>1e-12?'left':x< -1e-12?'right':'tied']++;
 }
 const lo=Math.min(...omitted),hi=Math.max(...omitted);
 return {raceMean:diff/races,dayMean:paired.reduce((s,d)=>s+d.diff/d.races,0)/paired.length,
  omittedMin:lo,omittedMax:hi,days:signs,
  stability:lo>1e-12?'left':hi< -1e-12?'right':'mixed'};
}
function commonFactorComparison(prestart,rows,indices,targetIds=null){
 if(!COMMON_FACTOR_SCOPES.some(s=>JSON.stringify(s.indices)===JSON.stringify(indices)))
  throw Error('共通検証の項目形式不正');
 const m=FACTOR_CALIBRATION_MIN,events=[['win',1,1],['top3',3,3]];
 const casesByFactor=indices.map(i=>new Map(factorCalibrationCases(prestart,rows,i).map(r=>[r.id,r])));
 const cases=[...casesByFactor[0].values()].filter(r=>casesByFactor.every(f=>f.has(r.id)))
  .map(r=>({...r,all:casesByFactor.map(f=>f.get(r.id).cells)}));
 const selected=targetIds===null?rows:rows.filter(r=>targetIds.has(factorIdentity(r.snapshot)));
 const targets=targetIds===null?cases:cases.filter(r=>targetIds.has(r.id));
 const days=new Map(),baseLoss={win:0,top3:0};
 const acc=indices.map(index=>({index,varied:0,win:0,top3:0,winOrder:0,top3Order:0}));
 // More than one component may lack support for a target, but total holds
 // count the race only once. Show the per-factor overlap explicitly.
 const supportHolds=indices.map(()=>0);
 let tested=0,timeHold=0,historyHold=0,supportHold=0,lateHold=0;
 for(const t of targets){
  if(!t.timeOK){timeHold++;continue;}
  const history=cases.filter(r=>r.timeOK&&r.date<t.date&&r.runnerCount===t.runnerCount);
  const prior=history.filter(r=>r.observed<t.captured);
  if(!prior.length){historyHold++;if(history.length)lateHold++;continue;}
  const support=indices.map(()=>Array.from({length:4},()=>({heads:0,win:0,top3:0,races:0,days:new Set()})));
  for(const r of prior)r.all.forEach((cells,i)=>cells.slice(0,4).forEach((c,g)=>{
   if(!c[0])return;
   const b=support[i][g];b.heads+=c[0];b.win+=c[1];b.top3+=c[3];b.races++;b.days.add(r.date);
  }));
  const held=t.all.map((cells,i)=>cells.slice(0,4).some((c,g)=>c[0]>0&&
   (support[i][g].heads<m.heads||support[i][g].races<m.races||support[i][g].days.size<m.days)));
  if(held.some(Boolean)){
   supportHold++;held.forEach((v,i)=>supportHolds[i]+=Number(v));
   if(prior.length<history.length)lateHold++;continue;
  }
  const n=t.runnerCount;
  if(!days.has(t.date))days.set(t.date,{races:0,base:{win:0,top3:0},
    byFactor:indices.map(()=>({win:0,top3:0}))});
  const day=days.get(t.date);day.races++;tested++;
  for(const [event,col,k] of events){
   const base=k/n,loss0=base*(1-base);baseLoss[event]+=loss0;day.base[event]+=loss0;
   t.all.forEach((cells,i)=>{
    let loss=0;
    cells.slice(0,4).forEach((c,g)=>{
     if(!c[0])return;
     const b=support[i][g],p=(b[event]+m.smoothing*base)/(b.heads+m.smoothing);
     loss+=c[col]*(1-p)**2+(c[0]-c[col])*p*p;
    });
    loss/=n;
    acc[i][event]+=loss;day.byFactor[i][event]+=loss;
    acc[i][event+'Order']+=factorGradeAgreement(cells,col);
   });
  }
  t.all.forEach((cells,i)=>acc[i].varied+=Number(cells.slice(0,4).filter(c=>c[0]>0).length>1));
 }
 const show=tested>=m.showRaces&&days.size>=m.showDays;
 const daily=(i,event,against)=>{
  const s={better:0,tied:0,worse:0};
  for(const day of days.values()){
   const ref=against==='base'?day.base[event]:day.byFactor[0][event];
   const diff=(ref-day.byFactor[i][event])/day.races;
   s[diff>1e-12?'better':diff< -1e-12?'worse':'tied']++;
  }
  return s;
 };
 const pairReady=tested>=m.targetRaces&&days.size>=m.targetDays;
 const pairs=[];
 for(let i=0;i<indices.length;i++)for(let j=i+1;j<indices.length;j++){
  const ready=pairReady&&acc[i].varied>=m.variedRaces&&acc[j].varied>=m.variedRaces;
  pairs.push({left:indices[i],right:indices[j],ready,
   metrics:Object.fromEntries(events.map(([event])=>[event,ready?commonPairStability(days,i,j,event):null]))});
 }
 return {total:selected.length,complete:targets.length,gradeHold:selected.length-targets.length,
  tested,days:days.size,timeHold,historyHold,supportHold,lateHold,show,pairReady,pairs,
  sampleTargetMet:tested>=m.targetRaces&&days.size>=m.targetDays&&acc.every(a=>a.varied>=m.variedRaces),
  baseline:Object.fromEntries(events.map(([event])=>[event,show?baseLoss[event]/tested:null])),
  factors:acc.map((a,i)=>({index:a.index,varied:a.varied,supportHold:supportHolds[i],
   metrics:Object.fromEntries(events.map(([event])=>[event,show?{
    loss:a[event]/tested,improvement:(baseLoss[event]-a[event])/tested,order:a[event+'Order']/tested,
    vsTraining:(acc[0][event]-a[event])/tested,daysVsBase:daily(i,event,'base'),
    daysVsTraining:daily(i,event,'training')}:null]))}))};
}
// Two fixed competitors: S/A/B/C and pooled S+A / B+C. Both see the
// exact same pre-target history and test races. Diagnostic marginal loss,
// not a live probability, payout estimate, or automatic grading change.
function trainingGradeStudy(prestart,rows,targetIds=null){
 const cases=factorCalibrationCases(prestart,rows,0),m=FACTOR_CALIBRATION_MIN;
 const targets=targetIds===null?cases:cases.filter(r=>targetIds.has(r.id));
 const testDays=new Set(),bands=Array.from({length:4},()=>({
  heads:0,races:0,days:new Set(),win:0,top3:0,predWin:0,predTop3:0
 }));
 const loss={win:[0,0,0],top3:[0,0,0]};
 let tested=0,varied=0,split=0,timeHold=0,historyHold=0,supportHold=0,lateHold=0;
 for(const target of targets){
  if(!target.timeOK){timeHold++;continue;}
  const history=cases.filter(r=>r.timeOK&&r.date<target.date&&r.runnerCount===target.runnerCount);
  const prior=history.filter(r=>r.observed<target.captured);
  if(!prior.length){historyHold++;if(history.length)lateHold++;continue;}
  const support=Array.from({length:4},()=>({heads:0,win:0,top3:0,races:0,days:new Set()}));
  for(const r of prior)r.cells.slice(0,4).forEach((c,g)=>{
   if(!c[0])return;
   const b=support[g];b.heads+=c[0];b.win+=c[1];b.top3+=c[3];b.races++;b.days.add(r.date);
  });
  // Paired test: if the four-grade model lacks support, neither competitor
  // is scored, so differences never come from distinct test samples.
  if(target.cells.slice(0,4).some((c,g)=>c[0]&&
     (support[g].heads<m.heads||support[g].races<m.races||support[g].days.size<m.days))){
   supportHold++;if(prior.length<history.length)lateHold++;continue;
  }
  const pool=[0,2].map(i=>({heads:support[i].heads+support[i+1].heads,
   win:support[i].win+support[i+1].win,top3:support[i].top3+support[i+1].top3}));
  const n=target.runnerCount,cells=target.cells.slice(0,4);
  const perRace={win:[0,0,0],top3:[0,0,0]};
  for(let g=0;g<4;g++){
   const c=cells[g],a=support[g],b=pool[Math.floor(g/2)],z=bands[g];
   if(!c[0])continue;
   z.heads+=c[0];z.races++;z.days.add(target.date);z.win+=c[1];z.top3+=c[3];
   for(const [event,k,limit,predKey] of [['win',1,1,'predWin'],['top3',3,3,'predTop3']]){
    const base=limit/n,pooled=(b[event]+m.smoothing*base)/(b.heads+m.smoothing),
     detailed=(a[event]+m.smoothing*base)/(a.heads+m.smoothing);
    [base,pooled,detailed].forEach((p,j)=>{
     perRace[event][j]+=c[k]*(1-p)**2+(c[0]-c[k])*p*p;
    });
    z[predKey]+=c[0]*detailed;
   }
  }
  for(const event of ['win','top3'])for(let j=0;j<3;j++)loss[event][j]+=perRace[event][j]/n;
  tested++;testDays.add(target.date);
  varied+=Number(cells.filter(c=>c[0]>0).length>1);
  split+=Number((cells[0][0]>0&&cells[1][0]>0)||(cells[2][0]>0&&cells[3][0]>0));
 }
 const days=testDays.size,show=tested>=m.showRaces&&days>=m.showDays;
 return {complete:targets.length,tested,days,varied,split,timeHold,historyHold,supportHold,lateHold,show,
  sampleTargetMet:tested>=m.targetRaces&&days>=m.targetDays&&split>=m.variedRaces,
  metrics:Object.fromEntries(['win','top3'].map(e=>[e,show?loss[e].map(v=>v/tested):null])),
  bands:bands.map(b=>({heads:b.heads,races:b.races,days:b.days.size,
   // Grade calibration rows use horse weighting, distinct from race-equal
   // Brier averages. Small observations do not display rates.
   rates:show&&b.heads>=30&&b.races>=10&&b.days.size>=3?
    [b.predWin/b.heads,b.win/b.heads,b.predTop3/b.heads,b.top3/b.heads]:null}))};
}

// Weighted decreasing isotonic fit of supported past grade rates. Merge
// adjacent blocks only when the higher grade's rate is lower. Unknown or
// undersupported grades stay null; they never provide invented observations.
function recentOrderedRates(rates,weights){
 if(rates.length!==4||weights.length!==4||rates.some((p,g)=>
    !Number.isFinite(weights[g])||weights[g]<0||(weights[g]===0?p!==null:
     !Number.isFinite(p)||p<0||p>1)))throw Error('近走順序の形式不正');
 const blocks=[];
 for(let g=0;g<4;g++){
  if(!weights[g])continue;
  blocks.push({grades:[g],w:weights[g],sum:weights[g]*rates[g]});
  while(blocks.length>1){
   const a=blocks[blocks.length-2],b=blocks[blocks.length-1];
   if(a.sum/a.w>=b.sum/b.w)break;
   blocks.splice(-2,2,{grades:[...a.grades,...b.grades],w:a.w+b.w,sum:a.sum+b.sum});
  }
 }
 const out=Array(4).fill(null);
 for(const b of blocks)for(const g of b.grades)out[g]=b.sum/b.w;
 return out;
}
// Within each race, a higher-grade event-positive runner paired with a
// lower-grade event-negative runner counts as concordant; the reverse is
// discordant. Same-grade and same-outcome pairs cannot assess grade ordering.
function recentGradeConcordance(cells,col){
 let concordant=0,discordant=0;
 for(let a=0;a<4;a++)for(let b=a+1;b<4;b++){
  concordant+=cells[a][col]*(cells[b][0]-cells[b][col]);
  discordant+=cells[b][col]*(cells[a][0]-cells[a][col]);
 }
 const pairs=concordant+discordant;
 return pairs?{rate:concordant/pairs,pairs}:null;
}
function recentGradeStudy(prestart,rows,targetIds=null){
 const cases=factorCalibrationCases(prestart,rows,1),m=FACTOR_CALIBRATION_MIN;
 const targets=targetIds===null?cases:cases.filter(r=>targetIds.has(r.id));
 const days=new Set(),loss={win:[0,0,0],top3:[0,0,0]};
 const contrast=()=>({races:0,days:new Set(),sum:0,pairs:0});
 const checks={win:contrast(),top3:contrast()};
 const bands=Array.from({length:4},()=>({heads:0,races:0,days:new Set(),win:0,top3:0}));
 const inversions={win:0,top3:0};
 let tested=0,varied=0,timeHold=0,historyHold=0,supportHold=0,lateHold=0;
 for(const t of targets){
  if(!t.timeOK){timeHold++;continue;}
  const history=cases.filter(r=>r.timeOK&&r.date<t.date&&r.runnerCount===t.runnerCount);
  const prior=history.filter(r=>r.observed<t.captured);
  if(!prior.length){historyHold++;if(history.length)lateHold++;continue;}
  const support=Array.from({length:4},()=>({heads:0,win:0,top3:0,races:0,days:new Set()}));
  for(const r of prior)r.cells.slice(0,4).forEach((c,g)=>{
   if(!c[0])return;
   const b=support[g];b.heads+=c[0];b.win+=c[1];b.top3+=c[3];b.races++;b.days.add(r.date);
  });
  const ready=support.map(b=>b.heads>=m.heads&&b.races>=m.races&&b.days.size>=m.days);
  const cells=t.cells.slice(0,4),n=t.runnerCount;
  if(cells.some((c,g)=>c[0]&&!ready[g])){
   supportHold++;if(prior.length<history.length)lateHold++;continue;
  }
  const weights=support.map((b,g)=>ready[g]?b.heads+m.smoothing:0);
  for(const [event,col,k] of [['win',1,1],['top3',3,3]]){
   const base=k/n,raw=support.map((b,g)=>ready[g]?(b[event]+m.smoothing*base)/weights[g]:null);
   const ordered=recentOrderedRates(raw,weights);
   if(raw.some((p,g)=>p!==null&&raw.slice(g+1).some(q=>q!==null&&q>p+1e-12)))inversions[event]++;
   const raceLoss=[0,0,0];
   cells.forEach((c,g)=>{
    if(!c[0])return;
    [base,raw[g],ordered[g]].forEach((p,j)=>{
     raceLoss[j]+=c[col]*(1-p)**2+(c[0]-c[col])*p*p;
    });
   });
   raceLoss.forEach((v,j)=>loss[event][j]+=v/n);
   const order=recentGradeConcordance(cells,col),x=checks[event];
   if(order){x.races++;x.days.add(t.date);x.sum+=order.rate;x.pairs+=order.pairs;}
  }
  cells.forEach((c,g)=>{
   if(!c[0])return;const b=bands[g];
   b.heads+=c[0];b.races++;b.days.add(t.date);b.win+=c[1];b.top3+=c[3];
  });
  tested++;days.add(t.date);
  varied+=Number(cells.filter(c=>c[0]>0).length>1);
 }
 const show=tested>=m.showRaces&&days.size>=m.showDays;
 const events=['win','top3'];
 return {complete:targets.length,tested,days:days.size,varied,timeHold,historyHold,supportHold,lateHold,show,
  sampleTargetMet:tested>=m.targetRaces&&days.size>=m.targetDays&&varied>=m.variedRaces,
  metrics:Object.fromEntries(events.map(e=>[e,show?loss[e].map(v=>v/tested):null])),
  inversions:show?inversions:null,
  concordance:Object.fromEntries(events.map(e=>{
   const x=checks[e];return [e,{races:x.races,days:x.days.size,pairs:x.pairs,
    rate:x.races>=m.showRaces&&x.days.size>=m.showDays?x.sum/x.races:null}];
  })),
  bands:bands.map(b=>({heads:b.heads,races:b.races,days:b.days.size,
   rates:show&&b.heads>=30&&b.races>=10&&b.days.size>=3?[b.win/b.heads,b.top3/b.heads]:null}))};
}

// The pace hypothesis is race-relative. Test a fixed consistency adjustment
// against the ordinary per-band marginals, before choosing any scoring rule.
// Use a common log-odds offset to preserve ordering and keep rates in (0,1).
function paceShiftMarginals(rates,weights,total){
 if(rates.length!==4||weights.length!==4||
    rates.some(p=>!Number.isFinite(p)||p<=0||p>=1)||
    weights.some(w=>!Number.isFinite(w)||w<0)||
    !(total>0&&total<weights.reduce((a,b)=>a+b,0)))throw Error('展開校正の確率形式不正');
 const logit=rates.map(p=>Math.log(p/(1-p)));
 const fit=t=>logit.map(x=>1/(1+Math.exp(-x-t)));
 let lo=-60,hi=60;
 for(let i=0;i<80;i++){
  const mid=(lo+hi)/2,s=fit(mid).reduce((n,p,g)=>n+p*weights[g],0);
  if(s<total)lo=mid;else hi=mid;
 }
 const out=fit((lo+hi)/2);
 if(Math.abs(out.reduce((n,p,g)=>n+p*weights[g],0)-total)>1e-8)
  throw Error('展開校正の人数不一致');
 return out;
}
function paceRaceMarginals(cells,rawWin,rawTop3){
 const heads=cells.map(c=>c[0]),win=paceShiftMarginals(rawWin,heads,1);
 // Allocate the other two top-3 places within the remaining probability
 // mass. This ensures top-3 >= win as well as sum(win)=1, sum(top3)=3.
 const conditional=rawTop3.map((p,i)=>(p-rawWin[i])/(1-rawWin[i]));
 const remaining=heads.map((n,i)=>n*(1-win[i]));
 const additional=paceShiftMarginals(conditional,remaining,2);
 const top3=win.map((p,i)=>p+(1-p)*additional[i]);
 if(Math.abs(top3.reduce((n,p,i)=>n+p*heads[i],0)-3)>1e-8||
    top3.some((p,i)=>p<win[i]||p>1))throw Error('展開校正の3着内形式不正');
 return {win,top3};
}
function paceGradeStudy(prestart,rows,targetIds=null){
 // FACTOR_OUTCOME_FACTORS[3] is pace; validated signed receipts have the
 // fixed research-6 factor ordering. Never infer actual pace from grades.
 const cases=factorCalibrationCases(prestart,rows,3),m=FACTOR_CALIBRATION_MIN;
 const targets=targetIds===null?cases:cases.filter(r=>targetIds.has(r.id));
 const days=new Set(),contrastDays=new Set(),loss={win:[0,0,0],top3:[0,0,0]};
 let tested=0,varied=0,timeHold=0,historyHold=0,supportHold=0,lateHold=0;
 let topGroupHeads=0,topWin=0,topPodium=0,topBaseline=0;
 for(const target of targets){
  if(!target.timeOK){timeHold++;continue;}
  const history=cases.filter(r=>r.timeOK&&r.date<target.date&&r.runnerCount===target.runnerCount);
  const prior=history.filter(r=>r.observed<target.captured);
  if(!prior.length){historyHold++;if(history.length)lateHold++;continue;}
  const support=Array.from({length:4},()=>({heads:0,win:0,top3:0,races:0,days:new Set()}));
  for(const r of prior)r.cells.slice(0,4).forEach((c,g)=>{
   if(!c[0])return;
   const b=support[g];b.heads+=c[0];b.win+=c[1];b.top3+=c[3];b.races++;b.days.add(r.date);
  });
  const cells=target.cells.slice(0,4);
  if(cells.some((c,g)=>c[0]&&
     (support[g].heads<m.heads||support[g].races<m.races||support[g].days.size<m.days))){
   supportHold++;if(prior.length<history.length)lateHold++;continue;
  }
  const n=target.runnerCount;
  const rawWin=support.map(b=>(b.win+m.smoothing/n)/(b.heads+m.smoothing));
  const rawTop3=support.map(b=>(b.top3+m.smoothing*3/n)/(b.heads+m.smoothing));
  const adjusted=paceRaceMarginals(cells,rawWin,rawTop3);
  const perRace={win:[0,0,0],top3:[0,0,0]};
  for(let g=0;g<4;g++){
   const c=cells[g];
   if(!c[0])continue;
   for(const [event,column,k,raw] of [['win',1,1,rawWin],['top3',3,3,rawTop3]]){
    [k/n,raw[g],adjusted[event][g]].forEach((p,j)=>{
     perRace[event][j]+=c[column]*(1-p)**2+(c[0]-c[column])*p*p;
    });
   }
  }
  for(const event of ['win','top3'])for(let j=0;j<3;j++)loss[event][j]+=perRace[event][j]/n;
  tested++;days.add(target.date);
  // With all runners tied, "highest grade contains winner" is tautological.
  // For distinct-grade races only, compare the observed top group with its
  // own uniform-field expectation on exactly those same races.
  if(cells.filter(c=>c[0]>0).length>1){
   varied++;contrastDays.add(target.date);
   const highest=cells.find(c=>c[0]>0);
   topGroupHeads+=highest[0];topWin+=highest[1];topPodium+=highest[3];
   topBaseline+=highest[0]/n;
  }
 }
 const dayCount=days.size,show=tested>=m.showRaces&&dayCount>=m.showDays;
 const showContrast=varied>=m.showRaces&&contrastDays.size>=m.showDays;
 return {complete:targets.length,tested,days:dayCount,varied,contrastDays:contrastDays.size,timeHold,historyHold,supportHold,lateHold,show,
  sampleTargetMet:tested>=m.targetRaces&&dayCount>=m.targetDays&&varied>=m.variedRaces,
  metrics:Object.fromEntries(['win','top3'].map(e=>[e,show?loss[e].map(v=>v/tested):null])),
  highestBand:showContrast?{meanHeads:topGroupHeads/varied,win:topWin/varied,
   top3Share:topPodium/(3*varied),baseline:topBaseline/varied}:null};
}

// Context-conditioned grade models use an identical admitted test set for
// uniform-field, pooled-grade and condition-specific grade loss.
function calibrationDistanceZone(d){
 return d<=1400?'1400m以下':d<=1800?'1401〜1800m':d<=2400?'1801〜2400m':'2401m以上';
}
function courseDistanceGradeStudy(prestart,rows,contexts,mode,targetIds=null){
 if(!['zone','exact'].includes(mode))throw Error('コース条件の検証形式不正');
 return conditionedGradeStudy(prestart,rows,contexts,2,(r,c)=>{
  const t=prestart.get(r.id).snapshot.track,zone=calibrationDistanceZone(c.distanceM);
  const fields=mode==='zone'?[c.surface,zone,r.runnerCount]:
   [t,c.surface,c.distanceM,c.turn,r.runnerCount];
  const label=mode==='zone'?c.surface+' '+zone+'・'+r.runnerCount+'頭':
   t+' '+c.surface+c.distanceM+'m '+c.turn+'・'+r.runnerCount+'頭';
  return {poolKey:String(r.runnerCount),contextKey:JSON.stringify(fields),label};
 },targetIds);
}
const KNOWN_GOINGS=['良','稍重','重','不良'];
function groundGradeStudy(prestart,rows,contexts,targetIds=null){
 return conditionedGradeStudy(prestart,rows,contexts,4,(r,c)=>{
  if(!KNOWN_GOINGS.includes(c.going))return null;
  const zone=calibrationDistanceZone(c.distanceM),pool=[c.surface,zone,r.runnerCount];
  return {poolKey:JSON.stringify(pool),contextKey:JSON.stringify([...pool,c.going]),
   label:c.surface+' '+zone+'・'+r.runnerCount+'頭・'+c.going};
 },targetIds,true);
}
function conditionedGradeStudy(prestart,rows,contexts,index,spec,targetIds=null,requireContrast=false){
 const m=FACTOR_CALIBRATION_MIN,all=factorCalibrationCases(prestart,rows,index);
 const cases=all.flatMap(r=>{
  const c=contexts.get(r.id),condition=c?spec(r,c):null;
  return condition?[{...r,...condition}]:[];
 });
 const targets=targetIds===null?cases:cases.filter(r=>targetIds.has(r.id));
 const complete=targetIds===null?all.length:all.filter(r=>targetIds.has(r.id)).length;
 const zero=()=>({win:[0,0,0],top3:[0,0,0]});
 const stats=()=>({tested:0,varied:0,days:new Set(),loss:zero()});
 const groups=new Map(),overall=stats();
 let timeHold=0,historyHold=0,supportHold=0,contrastHold=0,lateHold=0;
 const supports=prior=>{
  const bands=Array.from({length:4},()=>({heads:0,win:0,top3:0,races:0,days:new Set()}));
  for(const r of prior)r.cells.slice(0,4).forEach((c,g)=>{
   if(!c[0])return;
   const b=bands[g];b.heads+=c[0];b.win+=c[1];b.top3+=c[3];b.races++;b.days.add(r.date);
  });
  return bands;
 };
 for(const target of targets){
  if(!groups.has(target.contextKey))groups.set(target.contextKey,{label:target.label,eligible:0,...stats()});
  const group=groups.get(target.contextKey);group.eligible++;
  if(!target.timeOK){timeHold++;continue;}
  // Both candidates use the same verified-context pool and as-of cutoff.
  // Context model uses a strict subset, never results from the target date.
  const history=cases.filter(r=>r.timeOK&&r.date<target.date&&r.poolKey===target.poolKey);
  const sameHistory=history.filter(r=>r.contextKey===target.contextKey);
  const prior=history.filter(r=>r.observed<target.captured);
  const same=prior.filter(r=>r.contextKey===target.contextKey);
  if(!same.length){historyHold++;if(sameHistory.length)lateHold++;continue;}
  const conditional=supports(same),cells=target.cells.slice(0,4);
  if(cells.some((c,g)=>c[0]&&(conditional[g].heads<m.heads||
     conditional[g].races<m.races||conditional[g].days.size<m.days))){
   supportHold++;if(same.length<sameHistory.length)lateHold++;continue;
  }
  // For going, demand independent support from other known conditions in
  // the same surface/distance/headcount stratum. Otherwise a comparison
  // against the pooled model is just the same evidence under another name.
  if(requireContrast){
   const alternate=supports(prior.filter(r=>r.contextKey!==target.contextKey));
   if(cells.some((c,g)=>c[0]&&(alternate[g].heads<m.heads||
      alternate[g].races<m.races||alternate[g].days.size<m.days))){
    contrastHold++;if(prior.length<history.length)lateHold++;continue;
   }
  }
  // Conditional support implies at least that much support for the pooled
  // model. Both are evaluated only on these same admitted target races.
  const global=supports(prior),n=target.runnerCount,raceLoss=zero();
  cells.forEach((c,g)=>{
   if(!c[0])return;
   for(const [event,k,col] of [['win',1,1],['top3',3,3]]){
    const base=k/n,a=global[g],b=conditional[g];
    [base,(a[event]+m.smoothing*base)/(a.heads+m.smoothing),
     (b[event]+m.smoothing*base)/(b.heads+m.smoothing)].forEach((p,j)=>{
     raceLoss[event][j]+=c[col]*(1-p)**2+(c[0]-c[col])*p*p;
    });
   }
  });
  for(const st of [overall,group]){
   st.tested++;st.days.add(target.date);st.varied+=Number(cells.filter(c=>c[0]>0).length>1);
   for(const event of ['win','top3'])for(let j=0;j<3;j++)st.loss[event][j]+=raceLoss[event][j]/n;
  }
 }
 const summarize=s=>{
  const days=s.days.size,show=s.tested>=m.showRaces&&days>=m.showDays;
  return {tested:s.tested,days,varied:s.varied,show,
   sampleTargetMet:s.tested>=m.targetRaces&&days>=m.targetDays&&s.varied>=m.variedRaces,
   metrics:Object.fromEntries(['win','top3'].map(e=>[e,show?s.loss[e].map(v=>v/s.tested):null]))};
 };
 return {complete,eligible:targets.length,contextHold:complete-targets.length,timeHold,historyHold,supportHold,contrastHold,lateHold,
  ...summarize(overall),
  groups:[...groups.values()].map(g=>({label:g.label,eligible:g.eligible,...summarize(g)}))
   .sort((a,b)=>b.tested-a.tested||b.eligible-a.eligible||a.label.localeCompare(b.label,'ja'))};
}

function renderFactorCalibrationStudy(prestart,rows){
 const status=$('factorCalibrationStatus'),host=$('factorCalibrationRows');
 host.replaceChildren();
 status.textContent='対象の保存より前に発行された照合記録から、後日のRを再計算で検証。端末の照合済 '+rows.length+'R（10項目別・同じRの重複加算なし）。';
 const metric=v=>v.toFixed(3);
 for(let i=0;i<FACTOR_OUTCOME_FACTORS.length;i++){
  const f=factorCalibrationStudy(prestart,rows,i),part=el('details',undefined,'arc-failure-row');
  part.append(el('summary',FACTOR_OUTCOME_NAMES[i]+'｜比較 '+f.tested+'/'+f.complete+'R｜'+
   (f.enough?'件数目安到達・独立検証前':f.complete?'校正資料不足':'全頭研究評価なし')));
  part.append(el('p','後日比較 '+f.tested+'R・'+f.days+'日（評価差あり '+f.varied+'R）','muted'),
   el('p','保留：時刻不明 '+f.timeHold+'R／利用可能な過去同頭数なし '+f.historyHold+'R／評価帯の資料不足 '+f.supportHold+'R。うち過去日だが照合時刻が遅い '+f.lateHold+'R。','muted'));
  if(f.show){
   const delta=f.baseline-f.loss;
   part.append(el('p','頭数基準 '+metric(f.baseline)+'／研究評価 '+metric(f.loss)+'／改善幅 '+(delta>=0?'+':'')+metric(delta)));
  }else part.append(el('p','誤差比較は10R・3日以上まで保留。','muted'));
  host.append(part);
 }
}

function renderFactorWeightStudy(prestart,rows){
 const host=$('factorWeightRows'),status=$('factorWeightStatus'),study=factorWeightStudy(prestart,rows);
 host.replaceChildren();
 status.textContent='端末累計：発走前保存 '+study.saved+'R・'+study.total+'頭／照合 '+study.compared+'R・'+study.observed+'頭。'+
  '照合済み '+study.split.dates.length+'開催日。JRA公式未照合・保存後の署名再検証未実施。';
 if(study.split.dates.length>=2)host.append(el('p','前期間 '+factorStudyPeriod(study.split.earlyDates)+'／後期間 '+factorStudyPeriod(study.split.lateDates),'muted'));
 else host.append(el('p','時系列比較は異なる開催日の照合が2日以上必要です。','muted'));
 for(const f of study.factors){
  const {index:i,whole,early,late}=f,part=el('details',undefined,'arc-failure-row');
  const weight=(100*FACTOR_STUDY_APPROVED_RAW[i]/FACTOR_STUDY_RAW_TOTAL).toFixed(2);
  part.append(el('summary',FACTOR_OUTCOME_NAMES[i]+'｜研究 '+FACTOR_STUDY_RESEARCH_WEIGHTS[i]+'点｜'+(whole.races?'3着内順序 '+factorStudyRate(whole.top3)+'（参考）':'未集計')));
  part.append(el('p','承認仕様 '+weight+'点／'+f.status));
  part.append(el('p','発走前評価済 '+f.assessed+'/'+study.total+'頭／全頭評価 '+f.completeSaved+'/'+study.saved+'R','muted'));
  part.append(el('p','結果照合のうち評価済 '+f.observedAssessed+'/'+study.observed+'頭。全頭評価・照合 '+whole.races+'R・'+whole.days+'日、評価差あり '+whole.varied+'R','muted'));
  part.append(el('p','1着評価順一致 '+factorStudyRate(whole.win)+'／3着内評価順一致 '+factorStudyRate(whole.top3)));
  if(whole.races){
   part.append(el('p','全同点 '+(whole.races-whole.varied)+'R（50%として集計）','muted'));
   part.append(el('p','前期間 '+early.races+'R：1着 '+factorStudyRate(early.win)+'／3着内 '+factorStudyRate(early.top3),'muted'));
   part.append(el('p','後期間 '+late.races+'R：1着 '+factorStudyRate(late.win)+'／3着内 '+factorStudyRate(late.top3),'muted'));
  }
  host.append(part);
 }
}

let signedCalibrationSource=null;
function signedCalibrationSourceKey(){
 return JSON.stringify([FACTOR_PRESTART_KEY,FACTOR_OUTCOME_KEY,JRA_FACTOR_REF_KEY,DRAW_LOCK_KEY].map(k=>localStorage.getItem(k)));
}
function refreshSignedCalibration(){
 if(signedCalibrationSource===null)return;
 let same=false;
 try{same=signedCalibrationSource===signedCalibrationSourceKey();}catch(_){}
 if(same)return;
 signedCalibrationSource=null;
 $('signedCalibrationRows').replaceChildren();
 $('signedCalibrationStatus').textContent='保存記録が変わりました。署名を再確認してください。';
}
// Sampling coverage is descriptive only; use the same shape-checked local
// records and exact prestart/outcome identity joins as the other study views.
function factorSampleCoverage(prestart,rows,day=null){
 const matched=new Set(rows.map(r=>factorIdentity(r.snapshot)));
 const chosen=[...prestart.values()].filter(r=>day===null||r.snapshot.date===day);
 const orderedTracks=['札幌','函館','福島','新潟','東京','中山','中京','京都','阪神','小倉'];
 const fieldKeys=['4〜7頭','8〜11頭','12〜15頭','16〜18頭'];
 const fieldKey=n=>fieldKeys[n<=7?0:n<=11?1:n<=15?2:3];
 const aggregate=group=>{
  const items=new Map();
  for(const row of chosen){
   const s=row.snapshot,key=group(s);
   const c=items.get(key)??{key,saved:0,matched:0,savedHeads:0,matchedHeads:0};
   c.saved++;c.savedHeads+=s.runnerCount;
   if(matched.has(factorIdentity(s))){c.matched++;c.matchedHeads+=s.runnerCount;}
   items.set(key,c);
  }
  return items;
 };
 const races=chosen.length,joined=chosen.filter(r=>matched.has(factorIdentity(r.snapshot))).length;
 const summarize=(items,keys)=>keys.filter(k=>items.has(k)).map(k=>{
  const c=items.get(k);
  return {...c,coverage:c.matched/c.saved,
   shareChange:joined?100*(c.matched/joined-c.saved/races):null};
 });
 const dates=aggregate(s=>s.date),tracks=aggregate(s=>s.track),fields=aggregate(s=>fieldKey(s.runnerCount));
 return {saved:races,matched:joined,dates:summarize(dates,[...dates.keys()].sort().reverse()),
  tracks:summarize(tracks,orderedTracks),fields:summarize(fields,fieldKeys)};
}
function renderFactorSampleCoverage(prestart,rows,day){
 const host=$('factorSampleCoverageRows');
 host.replaceChildren();
 const rate=(n,d)=>d?(100*n/d).toFixed(1)+'%':'未集計';
 const diff=n=>n===null?'未集計':(Math.abs(n)<.05?'0.0':(n>0?'+':'')+n.toFixed(1))+'pt';
 for(const [label,scope] of [['選択日',day],['端末内累計',null]]){
  const study=factorSampleCoverage(prestart,rows,scope),part=el('details',undefined,'arc-failure-row');
  part.append(el('summary',label+'｜全頭照合 '+study.matched+'/'+study.saved+'R（'+rate(study.matched,study.saved)+'）'));
  if(!study.saved){part.append(el('p','発走前の研究記録がありません。','muted'));host.append(part);continue;}
  const groups=[['競馬場',study.tracks],['出走頭数',study.fields]];
  if(scope===null)groups.push(['開催日',study.dates]);
  for(const [heading,entries] of groups){
   const block=el('details');block.append(el('summary',heading+'別'));
   for(const c of entries){
    const name=heading==='開催日'?c.key.slice(0,4)+'/'+c.key.slice(4,6)+'/'+c.key.slice(6):c.key;
    block.append(el('p',name+'：全頭照合 '+c.matched+'/'+c.saved+'R（'+rate(c.matched,c.saved)+'）｜'+
     c.matchedHeads+'/'+c.savedHeads+'頭｜レース構成差 '+diff(c.shareChange),'muted'));
   }
   part.append(block);
  }
  host.append(part);
 }
}
function showFactorOutcomeHistory(day,note=''){
 refreshSignedCalibration();
 renderContributionArchiveLocal();
 refreshJointDayArchive();
 const contribution=$('factorContributionRows');
 if(contribution){contribution.replaceChildren();contribution.append(el('p','次の通常照合時に結果を表示します。','muted'));}
 const joint=$('factorJointDailyRows');
 if(joint){joint.replaceChildren();joint.append(el('p','次の通常照合時に結果を表示します。','muted'));}
 const node=$('factorOutcomeStatus');
 try{
  const prestart=factorPrestartIndex(),{rows}=factorOutcomeHistory(prestart),compact=day.replaceAll('-','');
  const picked=rows.filter(x=>x.snapshot.date===compact);
  const captured=[...prestart.values()].filter(r=>r.snapshot.date===compact).length;
  renderFactorOutcomeScope($('factorOutcomeSelected'),'選択日',picked);
  renderFactorOutcomeScope($('factorOutcomeAll'),'端末内の累計',rows);
  renderFactorSampleCoverage(prestart,rows,compact);
  renderFactorWeightStudy(prestart,rows);
  renderFactorCalibrationStudy(prestart,rows);
  node.textContent='選択日：発走前保存 '+captured+'R／照合済 '+picked.length+'R／未照合 '+(captured-picked.length)+
   'R。JRDB暫定着順による研究用 research-6 の集計。初回記録を保持（保存後の署名再検証は未実施）。'+
   '少数の成績から長期の精度や配点変更は判断しません。'+note;
 }catch(_){
  $('factorOutcomeSelected').replaceChildren();$('factorOutcomeAll').replaceChildren();
  $('factorSampleCoverageRows').replaceChildren();
  $('factorWeightRows').replaceChildren();$('factorWeightStatus').textContent='研究記録を確認できません。既存記録は削除しません。';
  $('factorCalibrationRows').replaceChildren();$('factorCalibrationStatus').textContent='研究記録を確認できないため校正を保留。既存記録は変更しません。';
  node.textContent='研究採点または照合記録を読み取れません。既存記録を削除せず確認してください。';
 }
}
function factorPendingReasonNote(result){
 const reasons=[['beforeOff','発走前'],['sourceNotRead','成績未取得'],
  ['resultMissing','対象Rの成績なし'],['raceIdentityConflict','レース識別不一致'],
  ['runnerMismatch','出走馬番の不一致・不足'],['finishIncomplete','着順不完全・同着等']];
 // Older response shapes remain compatible; missing diagnostics are not zero.
 if(!Object.hasOwn(result,'pendingReasonCounts'))return result.pendingRaceCount?' 保留理由の内訳なし（旧形式）。':'';
 const counts=result.pendingReasonCounts,keys=reasons.map(r=>r[0]);
 if(!counts||typeof counts!=='object'||Array.isArray(counts)||
    Object.keys(counts).sort().join(',')!==keys.slice().sort().join(',')||
    keys.some(k=>!Number.isInteger(counts[k])||counts[k]<0||counts[k]>36)||
    keys.reduce((sum,k)=>sum+counts[k],0)!==result.pendingRaceCount||
    (result.sourceReadCount===0&&keys.slice(2).some(k=>counts[k]!==0))||
    (result.sourceReadCount===1&&counts.sourceNotRead!==0))
  throw Error('研究成績の保留内訳不正');
 const parts=reasons.filter(([k])=>counts[k]>0).map(([k,label])=>label+' '+counts[k]+'R');
 return parts.length?' 保留内訳：'+parts.join('／')+'。':'';
}
// Read-only current-response summary. Never change or reject existing
// outcome receipt writes because this optional research extension is absent.
const FACTOR_CONTRIBUTION_ARCHIVE_KEY='keiba-nine-owner-factor-contribution-days-v1';
const CONTRIBUTION_DAY_SCOPES=[['core2',[0,1]],['major5',[0,1,2,3,4]],['research7',[0,1,2,3,4,7,8]]];
let contributionArchiveRequest=0;
const CONTRIBUTION_CONTEXT_DIMS=[
 ['venue','競馬場',['札幌','函館','福島','新潟','東京','中山','中京','京都','阪神','小倉']],
 ['surface','芝・ダート',['芝','ダート']],
 ['distanceBand','距離帯',['800-1400','1401-1800','1801-2200','2201-3600']],
 ['surfaceGoing','発走前馬場状態',['芝・良','芝・稍重','芝・重','芝・不良','ダート・良','ダート・稍重','ダート・重','ダート・不良']],
 ['runnerBand','出走頭数',['4-7','8-12','13-18']],
 ['raceClass','番組クラス（明記のみ）',['新馬','未勝利','1勝クラス','2勝クラス','3勝クラス','オープン','L','G3','G2','G1']]
];
const CONTRIBUTION_CONTEXT_LEGACY='owner-factor-contribution-day-1';
const CONTRIBUTION_CONTEXT_PREVIOUS='owner-factor-contribution-day-2';
const CONTRIBUTION_CONTEXT_VERSION='owner-factor-contribution-day-3';
function contributionContextKeys(){
 return CONTRIBUTION_DAY_SCOPES[1][1].map(i=>FACTOR_OUTCOME_FACTORS[i]);
}
function contributionContextModels(){
 const keys=contributionContextKeys();
 return ['combined',...keys.map(k=>'single_'+k),...keys.map(k=>'without_'+k)];
}
function contributionContextGroupModels(s,g){
 if(s.version!==CONTRIBUTION_CONTEXT_VERSION)return g.models;
 const order=contributionContextModels(),flat=g.units;
 if(!Array.isArray(flat)||flat.length!==4*order.length)throw Error('圧縮条件別形式不正');
 return Object.fromEntries(order.map((key,i)=>[key,{win:flat.slice(4*i,4*i+2),top3:flat.slice(4*i+2,4*i+4)}]));
}
function validateContextDay(s){
 const parent=s.scopeResults[1],n=parent.raceCount,dims=s.contextDimensions,holds={},bucketCounts={};
 const compact=s.version===CONTRIBUTION_CONTEXT_VERSION,dimensions=compact?CONTRIBUTION_CONTEXT_DIMS:CONTRIBUTION_CONTEXT_DIMS.slice(0,3);
 if(!Array.isArray(dims)||dims.length!==dimensions.length)throw Error('条件別集計形式不正');
 const order=contributionContextModels(),modelKeys=order.slice().sort().join(',');
 for(const [i,[dim,,allowed]] of dimensions.entries()){
  const d=dims[i],seen=new Map();let count=0;
  const totals=Object.fromEntries(order.map(k=>[k,{win:[0,0],top3:[0,0]}]));
  if(!d||Object.keys(d).sort().join(',')!=='dimension,groups,holdCount'||d.dimension!==dim||
     !Number.isInteger(d.holdCount)||d.holdCount<0||d.holdCount>n||
     !Array.isArray(d.groups)||d.groups.length>allowed.length)throw Error('条件別集計区分不正');
  for(const g of d.groups){
   if(!g||Object.keys(g).sort().join(',')!==(compact?'key,raceCount,units':'key,models,raceCount')||!allowed.includes(g.key)||
      seen.has(g.key)||!Number.isInteger(g.raceCount)||g.raceCount<1||g.raceCount>n)throw Error('条件別集計群不正');
   const models=contributionContextGroupModels(s,g);
   if(!models||Object.keys(models).sort().join(',')!==modelKeys)throw Error('条件別集計モデル不正');
   seen.set(g.key,g.raceCount);count+=g.raceCount;
   const limit=g.raceCount*s.unitScale;
   for(const [key,m] of Object.entries(models)){
    if(!m||Object.keys(m).sort().join(',')!=='top3,win')throw Error('条件別モデル形式不正');
    for(const [event,pair] of Object.entries(m)){
     if(!Array.isArray(pair)||pair.length!==2||pair.some(x=>!Number.isSafeInteger(x)||x<0||x>limit)||
        2*pair[0]<pair[1]-2||2*pair[0]>2*limit-pair[1]+2)throw Error('条件別集計値不正');
     if(compact)pair.forEach((v,j)=>totals[key][event][j]+=v);
    }
   }
  }
  if(count+d.holdCount!==n)throw Error('条件別R数不正');
  holds[dim]=d.holdCount;bucketCounts[dim]=seen;
  if(compact){
   const tolerance=d.groups.length+1;
   for(const model of order)for(const event of ['win','top3'])for(let j=0;j<2;j++){
    const value=totals[model][event][j],ceiling=parent.models[model][event][j];
    if(value>ceiling+tolerance||(count===n&&Math.abs(value-ceiling)>tolerance))throw Error('条件別集計総数不正');
   }
  }
 }
 if(holds.venue!==0||holds.surface!==holds.distanceBand)throw Error('条件別保留数不正');
 if(compact){
  if(holds.runnerBand!==0||holds.surfaceGoing<holds.surface)throw Error('新条件保留数不正');
  for(const surface of ['芝','ダート']){
   const n=[...bucketCounts.surfaceGoing].filter(([k])=>k.startsWith(surface+'・')).reduce((a,[,v])=>a+v,0);
   if(n>(bucketCounts.surface.get(surface)||0))throw Error('馬場条件件数不正');
  }
 }
}
function contributionArchiveDay(receipt){
 const s=receipt?.snapshot;
 if(!s||Object.keys(receipt).sort().join(',')!=='signature,snapshot'||
    typeof receipt.signature!=='string'||!(/^[a-f0-9]{64}$/).test(receipt.signature)||
    ![CONTRIBUTION_CONTEXT_LEGACY,CONTRIBUTION_CONTEXT_PREVIOUS,CONTRIBUTION_CONTEXT_VERSION].includes(s.version)||
    Object.keys(s).sort().join(',')!==('additionalProviderReads,'+(s.version!==CONTRIBUTION_CONTEXT_LEGACY?'contextDimensions,':'')+'date,formalScoreReady,observedRaceCount,officialJraVerified,pendingRaceCount,policyVersion,requestedRaceCount,researchOnly,scopeResults,sourceKind,unitScale,version')||
    s.policyVersion!=='research-6'||
    !/^20\d{6}$/.test(s.date)||s.sourceKind!=='jrdb-tse-provisional-full-roster'||
    s.unitScale!==100000000||s.researchOnly!==true||s.officialJraVerified!==false||
    s.formalScoreReady!==false||s.additionalProviderReads!==0||
    !Number.isInteger(s.observedRaceCount)||!Number.isInteger(s.requestedRaceCount)||
    s.observedRaceCount<1||s.requestedRaceCount<s.observedRaceCount||s.requestedRaceCount>36||
    s.pendingRaceCount!==s.requestedRaceCount-s.observedRaceCount||
    !Array.isArray(s.scopeResults)||s.scopeResults.length!==3)throw Error('日別集計形式不正');
 let any=false;
 for(const [i,[scope,indices]] of CONTRIBUTION_DAY_SCOPES.entries()){
  const g=s.scopeResults[i],keys=indices.map(j=>FACTOR_OUTCOME_FACTORS[j]);
  const modelKeys=['combined',...keys.map(k=>'single_'+k),...keys.map(k=>'without_'+k)].sort().join(',');
  if(!g||Object.keys(g).sort().join(',')!=='gradeHoldCount,models,raceCount,scope'||g.scope!==scope||
     !Number.isInteger(g.raceCount)||g.raceCount<0||g.raceCount>s.observedRaceCount||
     g.gradeHoldCount!==s.observedRaceCount-g.raceCount||
     !g.models||Object.keys(g.models).sort().join(',')!==modelKeys)throw Error('日別共通R不正');
  any=any||g.raceCount>0;
  for(const m of Object.values(g.models)){
   if(!m||Object.keys(m).sort().join(',')!=='top3,win')throw Error('日別モデル形式不正');
   for(const pair of Object.values(m)){
    const limit=g.raceCount*s.unitScale;
    if(!Array.isArray(pair)||pair.length!==2||pair.some(x=>!Number.isSafeInteger(x)||x<0||x>limit)||
       2*pair[0]<pair[1]-2||2*pair[0]>2*limit-pair[1]+2)throw Error('日別集計値不正');
   }
  }
 }
 if(!any)throw Error('比較Rなし');
 if(s.version!==CONTRIBUTION_CONTEXT_LEGACY)validateContextDay(s);
 return s;
}
function contributionArchiveLocal(){
 const raw=localStorage.getItem(FACTOR_CONTRIBUTION_ARCHIVE_KEY);
 if(raw&&raw.length>950000)throw Error('日別集計容量上限');
 const records=JSON.parse(raw||'[]');
 if(!Array.isArray(records)||records.length>180)throw Error('日別集計件数上限');
 const dates=new Set();
 for(const r of records){
  const s=contributionArchiveDay(r);
  if(dates.has(s.date))throw Error('日別集計重複');
  dates.add(s.date);
 }
 return {raw,records,dates};
}
function renderContributionArchiveLocal(note=''){
 const status=$('factorContributionArchiveStatus'),host=$('factorContributionArchiveRows'),btn=$('factorContributionArchiveVerify');
 if(!status||!host||!btn)return;
 contributionArchiveRequest++;
 host.replaceChildren();
 try{
  const {records}=contributionArchiveLocal();
  btn.disabled=!records.length;
  status.textContent='端末保存 '+records.length+'日（初回の集計、署名再確認前）。'+note;
 }catch(_){
  btn.disabled=true;
  status.textContent='日別集計の形式・容量を確認できません。既存記録は削除・変更しません。';
 }
}
function saveContributionArchiveDay(result){
 try{
  const receipt=result.factorContributionDayReceipt;
  if(!receipt){renderContributionArchiveLocal(' 今回は保存条件未達または旧形式。');return;}
  const s=contributionArchiveDay(receipt);
  if(s.date!==result.date||s.requestedRaceCount!==result.raceCount||
     s.observedRaceCount!==result.observedRaceCount||s.pendingRaceCount!==result.pendingRaceCount||
     result.sourceReadCount!==1||result.pendingReasonCounts?.beforeOff!==0)throw Error('日別照合対象不一致');
  const old=contributionArchiveLocal();
  if(old.dates.has(s.date)){renderContributionArchiveLocal(' 今回の開催日は初回集計を維持。');return;}
  if(old.records.length>=180)throw Error('日別集計件数上限');
  const raw=JSON.stringify([...old.records,receipt]);
  if(raw.length>950000)throw Error('日別集計容量上限');
  // Keep prestart and outcome stores untouched. Never replace an existing day.
  if(localStorage.getItem(FACTOR_CONTRIBUTION_ARCHIVE_KEY)!==old.raw)throw Error('集計が変更されました');
  localStorage.setItem(FACTOR_CONTRIBUTION_ARCHIVE_KEY,raw);
  if(localStorage.getItem(FACTOR_CONTRIBUTION_ARCHIVE_KEY)!==raw)throw Error('保存未確認');
  renderContributionArchiveLocal(' 今回1日を保存。');
 }catch(_){renderContributionArchiveLocal(' 今回の新規保存は保留。既存記録は維持。');}
}
function contributionContextSections(study,snaps){
 const eligible=snaps.reduce((n,s)=>n+s.scopeResults[1].raceCount,0);
 const contextual=snaps.filter(s=>s.version!==CONTRIBUTION_CONTEXT_LEGACY);
 const legacy=snaps.filter(s=>s.version===CONTRIBUTION_CONTEXT_LEGACY).reduce((n,s)=>n+s.scopeResults[1].raceCount,0);
 if(!study&&!contextual.length)return [el('p','旧日別集計は全体比較のみ。条件別の記録は未蓄積。','muted')];
 if(!study||study.version!=='owner-factor-contribution-context-study-2'||study.scope!=='major5'||study.eligibleRaceCount!==eligible||
    study.legacyRaceCount!==legacy||study.contextDayCount!==contextual.length||
    study.sameRaceSample!==true||study.independentMarginalGroups!==true||study.prestartGoingOnly!==true||
    study.explicitProgrammeClassOnly!==true||study.signedRosterSizeOnly!==true||
    !Array.isArray(study.dimensions)||study.dimensions.length!==CONTRIBUTION_CONTEXT_DIMS.length)throw Error('条件別累計形式不正');
 const sections=[el('h3','主要5項目の条件別比較'),el('p',
 '各条件は独立集計。旧形式 '+legacy+'R は全体のみ。新条件がない旧形式と資料未確認を区別。10R・3日未満は数値保留。除外差が正なら除外時に一致度が低下、負なら上昇（因果関係ではありません）。','muted')];
 const models=contributionContextModels(),indices=CONTRIBUTION_DAY_SCOPES[1][1],keys=contributionContextKeys();
 for(const [i,[dim,label,allowed]] of CONTRIBUTION_CONTEXT_DIMS.entries()){
  const d=study.dimensions[i],expected=new Map();
  const samples=contextual.filter(s=>i<3||s.version===CONTRIBUTION_CONTEXT_VERSION);
  const older=eligible-samples.reduce((a,s)=>a+s.scopeResults[1].raceCount,0);
  for(const s of samples)for(const g of s.contextDimensions[i].groups){
   const x=expected.get(g.key)||{n:0,days:0,models:Object.fromEntries(models.map(k=>[k,{win:[0,0],top3:[0,0]}]))};
   x.n+=g.raceCount;x.days++;
   const values=contributionContextGroupModels(s,g);
   for(const model of models)for(const event of ['win','top3'])for(let j=0;j<2;j++)
    x.models[model][event][j]+=values[model][event][j];
   expected.set(g.key,x);
  }
  const known=[...expected.values()].reduce((n,g)=>n+g.n,0);
  if(!d||d.dimension!==dim||d.knownRaceCount!==known||d.olderFormatRaceCount!==older||d.contextHoldCount!==eligible-older-known||
     !Array.isArray(d.groups)||d.groups.length!==expected.size)throw Error('条件別累計R数不正');
  const part=el('details',undefined,'arc-failure-details'),seen=new Set();
  part.append(el('summary',label+'｜比較 '+known+'R'),el('p','条件未確認 '+d.contextHoldCount+'R／旧形式 '+older+'R。','muted'));
  for(const g of d.groups){
   const x=expected.get(g?.key);
   if(!x||!allowed.includes(g.key)||seen.has(g.key)||g.raceCount!==x.n||g.dayCount!==x.days||
      g.ratesShown!==(x.n>=10&&x.days>=3)||!g.models||
      Object.keys(g.models).sort().join(',')!==models.slice().sort().join(','))throw Error('条件別比較群不正');
   seen.add(g.key);
   const scale=x.n*100000000;
   for(const model of models)for(const event of ['win','top3']){
    const m=g.models[model]?.[event],u=x.models[model][event];
    if(g.ratesShown?(!m||![m.agreement,m.tieRate].every(v=>typeof v==='number'&&Number.isFinite(v)&&v>=0&&v<=1)||
       Math.abs(m.agreement-u[0]/scale)>1e-8||Math.abs(m.tieRate-u[1]/scale)>1e-8):m!==null)
     throw Error('条件別一致度不正');
   }
   const key=g.key+(dim==='distanceBand'?'m':dim==='runnerBand'?'頭':'');
   part.append(el('h4',key+'｜'+x.n+'R・'+x.days+'日'));
   if(!g.ratesShown){part.append(el('p','10R・3日未満のため数値保留。','muted'));continue;}
   const rate=v=>(100*v).toFixed(1)+'%',change=v=>(v>=0?'+':'')+(100*v).toFixed(1)+'pt',all=g.models.combined;
   part.append(el('p','全項目合計の評価順一致：1着 '+rate(all.win.agreement)+'／3着内 '+rate(all.top3.agreement)));
   part.append(table(['項目','単独 1着・3着内（同点率）','除外差 1着・3着内'],keys.map((k,j)=>{
    const a=g.models['single_'+k],b=g.models['without_'+k];
    return [FACTOR_OUTCOME_NAMES[indices[j]],rate(a.win.agreement)+'／'+rate(a.top3.agreement)+'（同点 '+rate(a.win.tieRate)+'／'+rate(a.top3.tieRate)+'）',
     change(all.win.agreement-b.win.agreement)+'／'+change(all.top3.agreement-b.top3.agreement)];
   })));
  }
  if(!d.groups.length)part.append(el('p','条件別の比較記録なし。','muted'));
  sections.push(part);
 }
 sections.push(el('p','距離・頭数は固定区分。クラスは発走前JRDB番組名で明記された場合のみ。各区分の同点率が高い場合は区別力の判断に注意。的中率・正式配点の根拠ではありません。','muted'));
 return sections;
}
// Retrospective date split only. Daily receipts do not attest when earlier
// aggregates were available, so this must not be called a prestart forecast
// holdout or used to choose formal weights. No reads, writes, or new receipts.
function contributionTemporalBucket(indices){
 const keys=indices.map(i=>FACTOR_OUTCOME_FACTORS[i]);
 const models=['combined',...keys.map(k=>'single_'+k),...keys.map(k=>'without_'+k)];
 return {raceCount:0,dayCount:0,models:Object.fromEntries(models.map(k=>[k,{win:[0,0],top3:[0,0]}]))};
}
function contributionTemporalAdd(bucket,n,models){
 if(n===0)return;
 bucket.raceCount+=n;bucket.dayCount++;
 for(const key of Object.keys(bucket.models))for(const event of ['win','top3'])for(let i=0;i<2;i++)
  bucket.models[key][event][i]+=models[key][event][i];
}
function contributionTemporalWindow(snaps){
 const scopes=CONTRIBUTION_DAY_SCOPES.map(([,indices])=>contributionTemporalBucket(indices));
 const dims=CONTRIBUTION_CONTEXT_DIMS.map(()=>({older:0,unknown:0,known:0,groups:new Map()}));
 const major=CONTRIBUTION_DAY_SCOPES[1][1];
 for(const s of snaps){
  for(const [i,g] of s.scopeResults.entries())contributionTemporalAdd(scopes[i],g.raceCount,g.models);
  const eligible=s.scopeResults[1].raceCount;
  for(const [i,d] of dims.entries()){
   if(s.version===CONTRIBUTION_CONTEXT_LEGACY||(i>=3&&s.version===CONTRIBUTION_CONTEXT_PREVIOUS)){
    d.older+=eligible;continue;
   }
   const saved=s.contextDimensions[i];
   d.unknown+=saved.holdCount;
   for(const group of saved.groups){
    const target=d.groups.get(group.key)||contributionTemporalBucket(major);
    contributionTemporalAdd(target,group.raceCount,contributionContextGroupModels(s,group));
    d.known+=group.raceCount;d.groups.set(group.key,target);
   }
  }
 }
 return {scopes,dims};
}
function contributionTemporalStudy(snaps){
 // One global date split, not optimized for the outcome or for each subgroup.
 const ordered=snaps.slice().sort((a,b)=>a.date.localeCompare(b.date));
 if(new Set(ordered.map(s=>s.date)).size!==ordered.length)throw Error('時系列開催日重複');
 const cut=Math.floor(ordered.length/2);
 const early=ordered.slice(0,cut),late=ordered.slice(cut);
 return {dayCount:ordered.length,earlyDates:early.map(s=>s.date),lateDates:late.map(s=>s.date),
  early:contributionTemporalWindow(early),late:contributionTemporalWindow(late)};
}
function contributionTemporalDirection(a,b){
 // A fixed half-percentage-point descriptive deadband, not significance.
 const sign=x=>x>=0.005?1:x<=-0.005?-1:0;
 const x=sign(a),y=sign(b);
 if(!x&&!y)return '小差';
 if(!x||!y)return '方向保留';
 if(x!==y)return '反転';
 return x>0?'正方向継続':'負方向継続';
}
function contributionTemporalReady(g){return g.raceCount>=10&&g.dayCount>=3;}
function contributionTemporalMetrics(bucket,key,event){
 const scale=bucket.raceCount*100000000,all=bucket.models.combined[event][0];
 return {single:bucket.models['single_'+key][event][0]/scale,
         delta:(all-bucket.models['without_'+key][event][0])/scale,
         tie:bucket.models['single_'+key][event][1]/scale};
}
function contributionTemporalPair(label,early,late,indices){
 const part=el('div',undefined,'arc-failure-row');
 part.append(el('strong',label),el('p','前半 '+early.raceCount+'R・'+early.dayCount+'日／後半 '+late.raceCount+'R・'+late.dayCount+'日','muted'));
 if(!contributionTemporalReady(early)||!contributionTemporalReady(late)){
  part.append(el('p','両期間それぞれ10R・3開催日以上に達するまで比較保留。','muted'));return part;
 }
 const rate=x=>(100*x).toFixed(1)+'%',diff=x=>(x>=0?'+':'')+(100*x).toFixed(1)+'pt';
 const cell=(key,event)=>{
  const a=contributionTemporalMetrics(early,key,event),b=contributionTemporalMetrics(late,key,event);
  return '単独 '+rate(a.single)+'→'+rate(b.single)+'／同点 '+rate(a.tie)+'→'+rate(b.tie)+
   '／除外差 '+diff(a.delta)+'→'+diff(b.delta)+'（'+contributionTemporalDirection(a.delta,b.delta)+'）';
 };
 const rows=indices.map(i=>[FACTOR_OUTCOME_NAMES[i],cell(FACTOR_OUTCOME_FACTORS[i],'win'),cell(FACTOR_OUTCOME_FACTORS[i],'top3')]);
 part.append(table(['項目','1着：前半→後半','3着内：前半→後半'],rows));
 return part;
}
function contributionTemporalSection(snaps){
 const panel=el('details',undefined,'arc-failure-details');
 panel.append(el('summary','開催日順の前半・後半比較（事後再現性）'),
  el('p','同じ署名確認済み日別記録を日付順に固定分割。後半結果による分割・項目選択・配点変更は行いません。各期間には同じRで全対象項目が揃った資料だけを含め各R等重み。','muted'),
  el('p','日別集計の発行時刻は保存していないため、前半の結果が後半の発走前に使えたことは保証できません。これは事後の記述比較で、将来の精度・因果関係・統計的有意性を示しません。','muted'));
 const study=contributionTemporalStudy(snaps);
 if(study.dayCount<6){
  panel.append(el('p','署名確認 '+study.dayCount+'日。前半・後半それぞれ3日を確保するため6開催日以上まで保留。','muted'));return panel;
 }
 const period=dates=>dates[0]+'〜'+dates[dates.length-1]+'（'+dates.length+'日）';
 panel.append(el('p','前半 '+period(study.earlyDates)+'／後半 '+period(study.lateDates)),
  el('p','除外差の正はその項目を外すと一致度が低下、負は上昇。絶対値0.5pt未満を小差とし、方向は記述用の固定目安です。','muted'));
 for(const [i,[,indices]] of CONTRIBUTION_DAY_SCOPES.entries())
  panel.append(contributionTemporalPair(indices.length+'項目の比較',study.early.scopes[i],study.late.scopes[i],indices));
 const conditions=el('details',undefined,'arc-failure-details');
 conditions.append(el('summary','主要5項目・条件別の前半／後半比較'));
 for(const [i,[dim,label,keys]] of CONTRIBUTION_CONTEXT_DIMS.entries()){
  const e=study.early.dims[i],l=study.late.dims[i],major=CONTRIBUTION_DAY_SCOPES[1][1];
  const part=el('details',undefined,'arc-failure-details');
  part.append(el('summary',label+'｜前半 '+e.known+'R／後半 '+l.known+'R'),
   el('p','前半：旧形式 '+e.older+'R・未確認 '+e.unknown+'R／後半：旧形式 '+l.older+'R・未確認 '+l.unknown+'R。','muted'));
  let count=0;
  for(const key of keys){
   if(!e.groups.has(key)&&!l.groups.has(key))continue;
   count++;
   part.append(contributionTemporalPair(key+(dim==='distanceBand'?'m':dim==='runnerBand'?'頭':''),
    e.groups.get(key)||contributionTemporalBucket(major),l.groups.get(key)||contributionTemporalBucket(major),major));
  }
  if(!count)part.append(el('p','条件確認済みの比較記録なし。','muted'));
  conditions.append(part);
 }
 panel.append(conditions);
 return panel;
}
function renderVerifiedContributionArchive(data,records){
 const host=$('factorContributionArchiveRows'),status=$('factorContributionArchiveStatus');
 const snaps=records.map(contributionArchiveDay),dates=snaps.map(s=>s.date).sort();
 const observed=snaps.reduce((n,s)=>n+s.observedRaceCount,0),requested=snaps.reduce((n,s)=>n+s.requestedRaceCount,0);
 if(!data||data.version!=='owner-factor-contribution-archive-verify-1'||data.policyVersion!=='research-6'||
    data.verifiedDayCount!==records.length||data.periodStart!==dates[0]||data.periodEnd!==dates[dates.length-1]||
    data.observedRaceCount!==observed||data.requestedRaceCount!==requested||data.pendingRaceCount!==requested-observed||
    data.minRaces!==10||data.minDays!==3||data.sameRaceSample!==true||data.equalRaceWeight!==true||
    data.tiesHalfCredit!==true||data.researchOnly!==true||data.officialJraVerified!==false||
    data.formalScoreReady!==false||data.providerCalls!==0||data.changesExistingReceipts!==false||
    data.calibrated!==false||!Array.isArray(data.scopeResults)||data.scopeResults.length!==3)
  throw Error('累計比較形式不正');
 const sections=[];
 for(const [i,[scope,indices]] of CONTRIBUTION_DAY_SCOPES.entries()){
  const g=data.scopeResults[i],keys=indices.map(j=>FACTOR_OUTCOME_FACTORS[j]),
   n=snaps.reduce((sum,s)=>sum+s.scopeResults[i].raceCount,0),
   days=snaps.filter(s=>s.scopeResults[i].raceCount>0).length;
  const models=['combined',...keys.map(k=>'single_'+k),...keys.map(k=>'without_'+k)];
  if(!g||g.scope!==scope||JSON.stringify(g.factorKeys)!==JSON.stringify(keys)||
     g.raceCount!==n||g.dayCount!==days||g.gradeHoldCount!==observed-n||
     g.ratesShown!==(n>=10&&days>=3)||!g.models||
     Object.keys(g.models).sort().join(',')!==models.slice().sort().join(','))throw Error('累計共通R不正');
  for(const model of models)for(const event of ['win','top3']){
   const m=g.models[model]?.[event];
   if(g.ratesShown?(!m||![m.agreement,m.tieRate].every(x=>typeof x==='number'&&Number.isFinite(x)&&x>=0&&x<=1)||
      m.agreement<m.tieRate/2-2e-8||m.agreement>1-m.tieRate/2+2e-8):m!==null)
    throw Error('累計一致度不正');
  }
  const part=el('div',undefined,'arc-failure-row');
  part.append(el('h3',indices.length+'項目｜共通 '+n+'R・'+days+'日'),
   el('p','評価不足 '+g.gradeHoldCount+'R。'+(g.ratesShown?'署名確認済み暫定成績の累計。':'10R・3日未満のため数値保留。'),'muted'));
  if(g.ratesShown){
   const rate=x=>(100*x).toFixed(1)+'%',change=x=>(x>=0?'+':'')+(100*x).toFixed(1)+'pt',all=g.models.combined;
   part.append(el('p','全項目合計の評価順一致：1着 '+rate(all.win.agreement)+'／3着内 '+rate(all.top3.agreement)));
   part.append(table(['項目','単独 1着・3着内','除外差 1着・3着内'],keys.map((k,j)=>{
    const a=g.models['single_'+k],b=g.models['without_'+k];
    return [FACTOR_OUTCOME_NAMES[indices[j]],rate(a.win.agreement)+'／'+rate(a.top3.agreement),
     change(all.win.agreement-b.win.agreement)+'／'+change(all.top3.agreement-b.top3.agreement)];
   })));
  }
  sections.push(part);
 }
 sections.push(...contributionContextSections(data.contextStudy,snaps));
 // Reached only after the archive verification response and existing consistency
 // checks. The temporal comparison uses these same verified local snapshots.
 sections.push(contributionTemporalSection(snaps));
 host.replaceChildren();host.append(...sections);
 status.textContent='署名確認 '+records.length+'日（'+data.periodStart+'～'+data.periodEnd+'）／固定対象 '+requested+'R・照合 '+observed+'R・保留 '+data.pendingRaceCount+'R。追加取得なし。';
}
function renderFactorContribution(result){
 const host=$('factorContributionRows');
 if(!host)return;
 host.replaceChildren();
 try{
  const v=result.factorContributionStudy;
  if(!v){host.append(el('p','旧形式の照合結果：組合せ比較は未集計です。','muted'));return;}
  const keysByScope=[['core2',[0,1]],['major5',[0,1,2,3,4]],['research7',[0,1,2,3,4,7,8]]];
  if(v.version!=='owner-factor-contribution-study-1'||v.policyVersion!=='research-6'||
     v.observedRaceCount!==result.observedRaceCount||v.minRaces!==10||
     v.sameRaceSample!==true||v.equalRaceWeight!==true||v.tiesHalfCredit!==true||
     v.researchOnly!==true||v.officialJraVerified!==false||v.formalScoreReady!==false||
     v.additionalProviderReads!==0||v.outcomeStorageChanged!==false||v.calibrated!==false||
     !Array.isArray(v.scopeResults)||v.scopeResults.length!==3)throw Error('研究比較の形式不正');
  const sections=[];
  for(const [j,[scope,indices]] of keysByScope.entries()){
   const g=v.scopeResults[j],keys=indices.map(i=>FACTOR_OUTCOME_FACTORS[i]);
   if(!g||g.scope!==scope||JSON.stringify(g.factorKeys)!==JSON.stringify(keys)||
     !Number.isInteger(g.raceCount)||g.raceCount<0||!Number.isInteger(g.gradeHoldCount)||
     g.gradeHoldCount<0||g.raceCount+g.gradeHoldCount!==v.observedRaceCount||
     g.ratesShown!==(g.raceCount>=10)||!g.models||typeof g.models!=='object')
    throw Error('共通R数不正');
   const models=['combined',...keys.map(k=>'single_'+k),...keys.map(k=>'without_'+k)];
   if(Object.keys(g.models).sort().join(',')!==models.slice().sort().join(','))throw Error('モデル形式不正');
   for(const model of models)for(const event of ['win','top3']){
    const m=g.models[model]?.[event];
    if(g.ratesShown?(!m||![m.agreement,m.tieRate].every(x=>typeof x==='number'&&Number.isFinite(x)&&x>=0&&x<=1)||
         m.agreement<m.tieRate/2-1e-8||m.agreement>1-m.tieRate/2+1e-8):m!==null)
     throw Error('一致度不正');
   }
   const part=el('div',undefined,'arc-failure-row');
   part.append(el('h3',indices.length+'項目｜共通 '+g.raceCount+'/'+v.observedRaceCount+'R'));
   part.append(el('p','全頭評価不足 '+g.gradeHoldCount+'R。'+(g.ratesShown?'今回の記述比較（同一開催日）。':'比較10R未満のため数値保留。'),'muted'));
   if(g.ratesShown){
    const rate=x=>(100*x).toFixed(1)+'%';
    const change=x=>(x>=0?'+':'')+(100*x).toFixed(1)+'pt';
    const full=g.models.combined;
    part.append(el('p','全項目合計の評価順一致：1着 '+rate(full.win.agreement)+'／3着内 '+rate(full.top3.agreement)));
    part.append(table(['項目','単独 1着・3着内','除外差 1着・3着内'],keys.map((k,i)=>{
     const one=g.models['single_'+k],minus=g.models['without_'+k];
     return [FACTOR_OUTCOME_NAMES[indices[i]],rate(one.win.agreement)+'／'+rate(one.top3.agreement),
      change(full.win.agreement-minus.win.agreement)+'／'+change(full.top3.agreement-minus.top3.agreement)];
    })));
    part.append(el('p','除外差＝全項目合計−除外後。正なら今回の比較ではその項目を含む方が高い。配点の根拠・因果関係・的中率ではありません。','muted'));
   }
   sections.push(part);
  }
  host.append(...sections);
 }catch(_){host.replaceChildren();host.append(el('p','組合せ比較の形式を確認できません。既存記録は変更しません。','muted'));}
}
// The ordinary signed-outcome response contains only a day aggregate for this
// study. Check its populations and counts against the signed prestart and
// marginal outcome constraints before displaying it; never save the report.
const JOINT_DAY_KEY='arc-owner-factor-joint-days-v1',JOINT_DAY_SCALE=12252240;
const JOINT_DAY_GROUPS=['both','one','neither'],JOINT_DAY_FIELDS=['heads','wins','top3','winUnits','top3Units'];
const JOINT_DAY_PAIRS=[[0,1],[2,3],[3,4]];
const JOINT_DAY_LEGACY='owner-factor-joint-day-1',JOINT_DAY_CONTEXT_LEGACY='owner-factor-joint-day-2',JOINT_DAY_VERSION='owner-factor-joint-day-3';
const JOINT_CONTEXT_DIMS=[
 ['venue','競馬場',['札幌','函館','福島','新潟','東京','中山','中京','京都','阪神','小倉']],
 ['surface','芝・ダート',['芝','ダート']],
 ['distanceBand','距離帯',['800-1400','1401-1800','1801-2200','2201-3600']],
 ['surfaceGoing','発走前馬場状態',['芝・良','芝・稍重','芝・重','芝・不良','ダート・良','ダート・稍重','ダート・重','ダート・不良']],
 ['runnerBand','出走頭数',['4-7','8-12','13-18']],
 ['raceClass','番組クラス（明記のみ）',['新馬','未勝利','1勝クラス','2勝クラス','3勝クラス','オープン','L','G3','G2','G1']]
];
let jointDayCandidate=null,jointDayRequest=0;
const jointKeys=(o,keys)=>o&&typeof o==='object'&&!Array.isArray(o)&&Object.keys(o).sort().join(',')===keys.slice().sort().join(',');
const jointInt=n=>Number.isSafeInteger(n)&&n>=0;
function jointValidateGroups(groups,n){
 if(!jointKeys(groups,JOINT_DAY_GROUPS))throw Error('群形式');
  let heads=0,wins=0,top3=0;
  for(const c of Object.values(groups)){
   if(!jointKeys(c,JOINT_DAY_FIELDS)||!Object.values(c).every(jointInt)||
      c.heads<n||c.heads>18*n||c.wins>n||
      c.wins>c.top3||c.top3>Math.min(c.heads,3*n)||c.winUnits>c.top3Units||
      c.top3Units>n*JOINT_DAY_SCALE||c.winUnits>c.wins*JOINT_DAY_SCALE||
      c.top3Units>c.top3*JOINT_DAY_SCALE||18*c.winUnits<c.wins*JOINT_DAY_SCALE||
      18*c.top3Units<c.top3*JOINT_DAY_SCALE)throw Error('群集計');
   heads+=c.heads;wins+=c.wins;top3+=c.top3;
  }
  if(heads<3*n||heads>18*n||wins!==n||top3!==3*n)throw Error('群合計');
}
function jointUnpack(flat){
 if(!Array.isArray(flat)||flat.length!==15||!flat.every(jointInt))throw Error('条件群形式');
 return Object.fromEntries(JOINT_DAY_GROUPS.map((g,i)=>[g,Object.fromEntries(JOINT_DAY_FIELDS.map((k,j)=>[k,flat[i*5+j]]))]));
}
function jointContextSnapshot(s){
 const dimensions=s.version===JOINT_DAY_CONTEXT_LEGACY?JOINT_CONTEXT_DIMS.slice(0,4):JOINT_CONTEXT_DIMS;
 if(!Array.isArray(s.contextPairs)||s.contextPairs.length!==3)throw Error('条件組合せ形式');
 for(const [i,dims] of s.contextPairs.entries()){
  const p=s.pairResults[i];
  if(!Array.isArray(dims)||dims.length!==dimensions.length)throw Error('条件次元');
  const known={},byDim={};
  for(const [j,[dim,,allowed]] of dimensions.entries()){
   const d=dims[j];
   if(!jointKeys(d,['dimension','groups'])||d.dimension!==dim||!Array.isArray(d.groups)||d.groups.length>allowed.length)throw Error('条件区分');
   const keys=new Map(),units=Array(15).fill(0);let n=0;
   for(const row of d.groups){
    if(!Array.isArray(row)||row.length!==3)throw Error('条件行');
    const [key,count,flat]=row;
    if(!allowed.includes(key)||keys.has(key)||!jointInt(count)||count<1||count>p.raceCount)throw Error('条件件数');
    jointValidateGroups(jointUnpack(flat),count);
    if(dim==='runnerBand'){
     const [low,high]=key.split('-').map(Number),heads=flat[0]+flat[5]+flat[10];
     if(heads<low*count||heads>high*count)throw Error('頭数帯不一致');
    }
    keys.set(key,count);n+=count;
    flat.forEach((v,k)=>units[k]+=v);
   }
   if(n>p.raceCount)throw Error('条件重複');
   for(const [gk,g] of JOINT_DAY_GROUPS.entries())for(const [fk,f] of JOINT_DAY_FIELDS.entries()){
    const v=units[gk*5+fk],limit=p.groups[g][f];
    if(v>limit||(n===p.raceCount&&v!==limit))throw Error('条件合計不整合');
   }
   known[dim]=n;byDim[dim]=keys;
  }
  if(known.venue!==p.raceCount||known.surface!==known.distanceBand||known.surfaceGoing>known.surface||(s.version===JOINT_DAY_VERSION&&known.runnerBand!==p.raceCount))throw Error('条件範囲');
  for(const surface of ['芝','ダート']){
   const n=[...byDim.surfaceGoing].filter(([k])=>k.startsWith(surface+'・')).reduce((total,[,count])=>total+count,0);
   if(n>(byDim.surface.get(surface)||0))throw Error('馬場条件範囲');
  }
 }
}
function jointDaySnapshot(r){
 if(!jointKeys(r,['snapshot','signature'])||typeof r.signature!=='string'||!(/^[a-f0-9]{64}$/).test(r.signature))throw Error('署名形式');
 const s=r.snapshot;
 if(![JOINT_DAY_LEGACY,JOINT_DAY_CONTEXT_LEGACY,JOINT_DAY_VERSION].includes(s?.version))throw Error('日別版');
 const contextual=s.version!==JOINT_DAY_LEGACY,flags={version:s.version,policyVersion:'research-6',unitScale:JOINT_DAY_SCALE,
  researchOnly:true,officialJraVerified:false,formalScoreReady:false,actualPurchase:false,additionalProviderReads:0,
  sourceKind:'jrdb-tse-provisional-full-roster'};
 if(!jointKeys(s,[...Object.keys(flags),'date','requestedRaceCount','observedRaceCount','pendingRaceCount','pairResults',...(contextual?['contextPairs']:[])])||
    Object.entries(flags).some(([k,v])=>s[k]!==v)||typeof s.date!=='string'||!(/^[0-9]{8}$/).test(s.date)||
    ![s.requestedRaceCount,s.observedRaceCount,s.pendingRaceCount].every(jointInt)||
    s.observedRaceCount<1||s.requestedRaceCount>36||s.requestedRaceCount!==s.observedRaceCount+s.pendingRaceCount||
    !Array.isArray(s.pairResults)||s.pairResults.length!==3)throw Error('日別集計形式');
 for(const [i,p] of s.pairResults.entries()){
  if(!jointKeys(p,['factorKeys','raceCount','gradeHoldCount','groupHoldCount','groups'])||
     JSON.stringify(p.factorKeys)!==JSON.stringify(JOINT_DAY_PAIRS[i].map(j=>FACTOR_OUTCOME_FACTORS[j]))||
     ![p.raceCount,p.gradeHoldCount,p.groupHoldCount].every(jointInt)||
     p.raceCount+p.gradeHoldCount+p.groupHoldCount!==s.observedRaceCount||!jointKeys(p.groups,JOINT_DAY_GROUPS))throw Error('組合せ件数');
  jointValidateGroups(p.groups,p.raceCount);
 }
 if(!s.pairResults.some(p=>p.raceCount))throw Error('比較対象なし');
 if(contextual)jointContextSnapshot(s);
 return s;
}
function jointDayLocal(){
 const raw=localStorage.getItem(JOINT_DAY_KEY);
 if(raw!==null&&raw.length>900000)throw Error('容量上限');
 const records=raw===null?[]:JSON.parse(raw);
 if(!Array.isArray(records)||records.length>180)throw Error('日数上限');
 const snaps=records.map(jointDaySnapshot),dates=new Set(snaps.map(s=>s.date));
 if(dates.size!==records.length)throw Error('日付重複');
 return {raw,records,snaps,dates};
}
function refreshJointDayArchive(note=''){
 jointDayCandidate=null;jointDayRequest++;
 const save=$('factorJointDaySave'),status=$('factorJointDayStatus'),verify=$('factorJointArchiveVerify'),
  archive=$('factorJointArchiveStatus'),host=$('factorJointArchiveRows');
 if(!save||!status||!verify||!archive||!host)return;
 save.disabled=true;status.textContent=note||'通常照合後に保存できます。';host.replaceChildren();
 try{
  const a=jointDayLocal();verify.disabled=!a.records.length;
  archive.textContent='端末保存 '+a.records.length+'日（署名再確認前）。';
 }catch(_){verify.disabled=true;archive.textContent='保存形式・容量を確認できません。既存記録は変更しません。';}
}
function prepareJointDayArchive(result,prestart){
 refreshJointDayArchive();
 const save=$('factorJointDaySave'),status=$('factorJointDayStatus');
 if(!save||!status)return;
 try{
  if(!result.factorJointDayReceipt){status.textContent='今回の保存条件未達または旧形式。';return;}
  const s=jointDaySnapshot(result.factorJointDayReceipt),study=checkedFactorJointDaily(result,prestart);
  if(s.date!==result.date||s.requestedRaceCount!==result.raceCount||s.observedRaceCount!==result.observedRaceCount||
     s.pendingRaceCount!==result.pendingRaceCount||result.sourceReadCount!==1||result.pendingReasonCounts?.beforeOff!==0)throw Error('日別対象不一致');
  for(const [i,p] of s.pairResults.entries()){
   const q=study.pairResults[i];
   if(['raceCount','gradeHoldCount','groupHoldCount'].some(k=>p[k]!==q[k]))throw Error('日別件数不一致');
   for(const g of JOINT_DAY_GROUPS){
    const c=p.groups[g],v=q.groups[g];
    if(['heads','wins','top3'].some(k=>c[k]!==v[k])||
       (q.ratesShown&&(Math.abs(c.winUnits/(p.raceCount*JOINT_DAY_SCALE)-v.meanWin)>1e-7||
                       Math.abs(c.top3Units/(p.raceCount*JOINT_DAY_SCALE)-v.meanTop3)>1e-7)))throw Error('日別群不一致');
   }
  }
  const old=jointDayLocal();
  if(old.dates.has(s.date)){status.textContent='この日は初回集計を保存済み。上書きしません。';return;}
  if(old.records.length>=180)throw Error('日数上限');
  jointDayCandidate=result.factorJointDayReceipt;save.disabled=false;
  status.textContent='対象 '+s.requestedRaceCount+'R／照合済 '+s.observedRaceCount+'R／未照合 '+s.pendingRaceCount+'R。初回保存のみ、後日上書きなし。';
 }catch(_){status.textContent='今回の保存を保留。既存記録は変更しません。';}
}
function saveJointDayArchive(){
 const status=$('factorJointDayStatus');
 if(!jointDayCandidate)return;
 try{
  const receipt=jointDayCandidate,s=jointDaySnapshot(receipt),old=jointDayLocal();
  if(s.date!==$('day').value.replaceAll('-','')||old.dates.has(s.date)||old.records.length>=180)throw Error('保存対象変更・重複');
  const raw=JSON.stringify([...old.records,receipt]);
  if(raw.length>900000||localStorage.getItem(JOINT_DAY_KEY)!==old.raw)throw Error('保存対象変更');
  localStorage.setItem(JOINT_DAY_KEY,raw);
  if(localStorage.getItem(JOINT_DAY_KEY)!==raw)throw Error('保存未確認');
  refreshJointDayArchive('今回1日を保存しました。署名確認後に累計表示します。');
 }catch(_){refreshJointDayArchive('保存を確認できません。既存記録は上書きしません。');}
}
function renderVerifiedJointContexts(study,snaps){
 const contextual=snaps.filter(s=>s.version!==JOINT_DAY_LEGACY);
 if(!study||study.version!=='owner-factor-joint-context-study-2'||study.sameRaceSample!==true||
    study.independentMarginalGroups!==true||study.prestartGoingOnly!==true||
    study.explicitProgrammeClassOnly!==true||study.signedRosterSizeOnly!==true||
    !Array.isArray(study.pairResults)||study.pairResults.length!==3)throw Error('条件累計形式');
 const panel=el('details',undefined,'arc-failure-details');
 panel.append(el('summary','条件別の組合せ実測成績'),el('p',
  '条件ごとに各R等重み。競馬場・芝ダート・距離帯・発走前馬場状態・出走頭数・番組クラスは別々の集計です。旧形式では未収録の条件を区別。能力等は未調整。','muted'));
 for(const [i,p] of study.pairResults.entries()){
  const eligible=snaps.reduce((n,s)=>n+s.pairResults[i].raceCount,0),
   legacy=snaps.filter(s=>s.version===JOINT_DAY_LEGACY).reduce((n,s)=>n+s.pairResults[i].raceCount,0),
   days=contextual.filter(s=>s.pairResults[i].raceCount>0).length;
  if(!p||JSON.stringify(p.factorKeys)!==JSON.stringify(JOINT_DAY_PAIRS[i].map(j=>FACTOR_OUTCOME_FACTORS[j]))||
     p.eligibleRaceCount!==eligible||p.legacyRaceCount!==legacy||p.contextDayCount!==days||
     !Array.isArray(p.dimensions)||p.dimensions.length!==JOINT_CONTEXT_DIMS.length)throw Error('条件累計対象');
  const pair=el('details',undefined,'arc-failure-details');
  pair.append(el('summary',JOINT_DAY_PAIRS[i].map(j=>FACTOR_OUTCOME_NAMES[j]).join(' × ')),
   el('p','共通 '+eligible+'R／条件付き新形式 '+(eligible-legacy)+'R（'+days+'日）／旧形式 '+legacy+'R','muted'));
  for(const [j,[dim,label,allowed]] of JOINT_CONTEXT_DIMS.entries()){
   const expected=new Map();
   const samples=contextual.filter(s=>j<4||s.version===JOINT_DAY_VERSION);
   const older=eligible-samples.reduce((n,s)=>n+s.pairResults[i].raceCount,0);
   for(const s of samples)for(const [key,n,flat] of s.contextPairs[i][j].groups){
    const t=expected.get(key)||{n:0,days:0,flat:Array(15).fill(0)};
    t.n+=n;t.days++;flat.forEach((v,k)=>t.flat[k]+=v);expected.set(key,t);
   }
   const d=p.dimensions[j],known=[...expected.values()].reduce((n,v)=>n+v.n,0);
   if(!d||d.dimension!==dim||d.knownRaceCount!==known||d.olderFormatRaceCount!==older||d.contextHoldCount!==eligible-older-known||
      !Array.isArray(d.groups)||d.groups.length!==expected.size)throw Error('条件累計範囲');
   const block=el('details',undefined,'arc-failure-details');
   block.append(el('summary',label+'：確認 '+known+'R／保留 '+d.contextHoldCount+'R／旧形式 '+older+'R'));
   const seen=new Set();
   for(const item of d.groups){
    const t=expected.get(item.key);
    if(!allowed.includes(item.key)||!t||seen.has(item.key)||item.raceCount!==t.n||item.dayCount!==t.days||
       item.ratesShown!==(t.n>=10&&t.days>=3)||!jointKeys(item.groups,JOINT_DAY_GROUPS))throw Error('条件累計行');
    seen.add(item.key);
    const line=el('div',undefined,'arc-failure-row');
    line.append(el('strong',item.key+(dim==='distanceBand'?'m':dim==='runnerBand'?'頭':'')+'｜'+t.n+'R／'+t.days+'日'));
    const totals=jointUnpack(t.flat),rate=x=>(x*100).toFixed(1)+'%';
    for(const [g,gLabel] of [['both','両方S/A'],['one','片方のみS/A'],['neither','両方B/C']]){
     const c=item.groups[g],v=totals[g];
     if(!jointKeys(c,['heads','wins','top3','meanWin','meanTop3'])||
        ['heads','wins','top3'].some(k=>c[k]!==v[k]))throw Error('条件累計群');
     for(const [key,units] of [['meanWin','winUnits'],['meanTop3','top3Units']])
      if(item.ratesShown?(!Number.isFinite(c[key])||Math.abs(c[key]-v[units]/(JOINT_DAY_SCALE*t.n))>1e-7):c[key]!==null)throw Error('条件累計割合');
     line.append(el('p',gLabel+'：'+c.heads+'頭／1着 '+c.wins+'頭／3着内 '+c.top3+'頭'+
      (item.ratesShown?'（各R等重み：1着 '+rate(c.meanWin)+'／3着内 '+rate(c.meanTop3)+'）':'')));
    }
    if(!item.ratesShown)line.append(el('p','10R・3開催日未満のため割合保留。','muted'));
    block.append(line);
   }
   if(!d.groups.length)block.append(el('p','条件確認済みの共通Rはありません。','muted'));
   pair.append(block);
  }
  panel.append(pair);
 }
 return panel;
}
function renderVerifiedJointDays(report,snaps){
 const host=$('factorJointArchiveRows'),status=$('factorJointArchiveStatus');
 const dates=snaps.map(s=>s.date).sort(),sum=k=>snaps.reduce((a,s)=>a+s[k],0);
 if(!report||report.version!=='owner-factor-joint-archive-verify-1'||report.policyVersion!=='research-6'||
    report.verifiedDayCount!==snaps.length||report.periodStart!==dates[0]||report.periodEnd!==dates[dates.length-1]||
    ['requestedRaceCount','observedRaceCount','pendingRaceCount'].some(k=>report[k]!==sum(k))||
    report.minRaces!==10||report.minDays!==3||report.sameRaceSample!==true||report.equalRaceWeight!==true||
    report.researchOnly!==true||report.officialJraVerified!==false||report.formalScoreReady!==false||
    report.actualPurchase!==false||report.providerCalls!==0||report.changesExistingReceipts!==false||
    !Array.isArray(report.pairResults)||report.pairResults.length!==3)throw Error('累計形式');
 const parts=[];
 for(const [i,p] of report.pairResults.entries()){
  const samples=snaps.map(s=>s.pairResults[i]),total=k=>samples.reduce((n,s)=>n+s[k],0),
   n=total('raceCount'),days=samples.filter(s=>s.raceCount>0).length,show=n>=10&&days>=3;
  if(!p||JSON.stringify(p.factorKeys)!==JSON.stringify(JOINT_DAY_PAIRS[i].map(j=>FACTOR_OUTCOME_FACTORS[j]))||
     ['raceCount','gradeHoldCount','groupHoldCount'].some(k=>p[k]!==total(k))||p.dayCount!==days||
     p.ratesShown!==show||!jointKeys(p.groups,JOINT_DAY_GROUPS))throw Error('累計対象');
  const part=el('div',undefined,'arc-failure-row');
  part.append(el('strong',JOINT_DAY_PAIRS[i].map(j=>FACTOR_OUTCOME_NAMES[j]).join(' × ')),
   el('p','3群共通 '+n+'R／'+days+'日・全頭評価不足 '+p.gradeHoldCount+'R／3群不足 '+p.groupHoldCount+'R','muted'));
  const rate=x=>(x*100).toFixed(1)+'%';
  for(const [g,label] of [['both','両方S/A'],['one','片方のみS/A'],['neither','両方B/C']]){
   const c=p.groups[g],agg=k=>samples.reduce((a,s)=>a+s.groups[g][k],0);
   if(!jointKeys(c,['heads','wins','top3','meanWin','meanTop3'])||
      ['heads','wins','top3'].some(k=>c[k]!==agg(k)))throw Error('累計件数');
   for(const [key,units] of [['meanWin','winUnits'],['meanTop3','top3Units']])
    if(show?(!Number.isFinite(c[key])||Math.abs(c[key]-agg(units)/(JOINT_DAY_SCALE*n))>1e-7):c[key]!==null)throw Error('累計割合');
   part.append(el('p',label+'：'+c.heads+'頭／1着 '+c.wins+'頭／3着内 '+c.top3+'頭'+
    (show?'（各R等重み：1着 '+rate(c.meanWin)+'／3着内 '+rate(c.meanTop3)+'）':'')));
  }
  if(!show)part.append(el('p','割合は3群共通10R・3開催日以上まで保留。','muted'));
  parts.push(part);
 }
 parts.push(renderVerifiedJointContexts(report.contextStudy,snaps));
 host.replaceChildren(...parts);
 status.textContent='署名確認済 '+snaps.length+'日｜'+dates[0]+'〜'+dates[dates.length-1]+'｜対象 '+report.requestedRaceCount+'R／照合 '+report.observedRaceCount+'R／未照合 '+report.pendingRaceCount+'R。';
}
async function verifyJointDayArchive(){
 const btn=$('factorJointArchiveVerify'),status=$('factorJointArchiveStatus'),host=$('factorJointArchiveRows');
 if(btn.disabled)return;
 const seq=++jointDayRequest;btn.disabled=true;host.replaceChildren();status.textContent='署名確認中…';
 try{
  const old=jointDayLocal();if(!old.records.length)throw Error('未保存');
  const response=await fetch('/api/owner-factor-joint-archive-verify',{method:'POST',cache:'no-store',credentials:'same-origin',
   headers:{'X-Keiba-Request':'private','Content-Type':'application/json','Accept':'application/json'},
   body:JSON.stringify({records:old.records})});
  if(!response.ok)throw Error('署名未確認');
  const report=await response.json();
  if(seq!==jointDayRequest)return;
  if(localStorage.getItem(JOINT_DAY_KEY)!==old.raw)throw Error('集計変更');
  renderVerifiedJointDays(report,old.snaps);
 }catch(_){if(seq===jointDayRequest){host.replaceChildren();status.textContent='署名・集計確認を保留。既存記録は変更しません。';}}
 finally{if(seq===jointDayRequest){try{btn.disabled=!jointDayLocal().records.length;}catch(_){btn.disabled=true;}}}
}
function checkedFactorJointDaily(result,prestart){
 const v=result.factorJointDailyStudy,indicesList=[[0,1],[2,3],[3,4]],groupKeys=['both','one','neither'];
 if(!v||v.version!=='owner-factor-joint-daily-study-1'||v.policyVersion!=='research-6'||
    v.observedRaceCount!==result.observedRaceCount||v.observedRaceCount!==result.receipts.length||
    v.minRaces!==10||v.sameRaceSample!==true||v.equalRaceWeight!==true||v.researchOnly!==true||
    v.officialJraVerified!==false||v.formalScoreReady!==false||v.actualPurchase!==false||
    v.additionalProviderReads!==0||v.stored!==false||!Array.isArray(v.pairResults)||v.pairResults.length!==3)
  throw Error('組合せ実測集計の形式不正');
 const int=n=>Number.isInteger(n)&&n>=0;
 const keys=(o,expected)=>o&&Object.keys(o).sort().join(',')===expected.slice().sort().join(',');
 for(const [i,indices] of indicesList.entries()){
  const p=v.pairResults[i],cases=result.receipts.map(r=>factorJointCase(prestart,r,indices)),summary=factorJointSummary(cases);
  if(summary.holds.invalid||!keys(p,['factorKeys','gradeHoldCount','groupHoldCount','raceCount','overlap','ratesShown','groups'])||
     JSON.stringify(p.factorKeys)!==JSON.stringify(indices.map(j=>FACTOR_OUTCOME_FACTORS[j]))||
     p.gradeHoldCount!==summary.holds.ungraded||p.groupHoldCount!==summary.valid-summary.compared||
     p.raceCount!==summary.compared||p.ratesShown!==(p.raceCount>=10)||
     !keys(p.overlap,['both','left','right','neither'])||
     Object.keys(summary.heads).some(k=>p.overlap[k]!==summary.heads[k])||!keys(p.groups,groupKeys))
   throw Error('組合せ実測集計の対象不一致');
  const common=cases.filter(c=>!c.hold&&c.counts.both&&c.counts.left+c.counts.right&&c.counts.neither);
  let wins=0,top3=0;
  for(const g of groupKeys){
   const group=p.groups[g],heads=common.reduce((n,c)=>n+(g==='one'?c.counts.left+c.counts.right:c.counts[g]),0);
   if(!keys(group,['heads','wins','top3','meanWin','meanTop3'])||group.heads!==heads||
      !int(group.wins)||!int(group.top3)||group.wins>group.top3||group.top3>heads)
    throw Error('組合せ実測件数不正');
   wins+=group.wins;top3+=group.top3;
   for(const [event,count,mean] of [['win','wins','meanWin'],['top3','top3','meanTop3']]){
    const bounds=common.reduce((n,c)=>n.map((x,j)=>x+c.events[event][g][j]),[0,0]);
    if(group[count]<bounds[0]||group[count]>bounds[1])throw Error('組合せ実測の件数不整合');
    const rateBounds=summary.rates[event].ranges[g],rate=group[mean];
    if(p.ratesShown?(!Number.isFinite(rate)||rate<0||rate>1||rate<rateBounds[0]-1e-7||rate>rateBounds[1]+1e-7):rate!==null)
     throw Error('組合せ実測の割合不整合');
   }
   if(p.ratesShown&&group.meanWin>group.meanTop3)throw Error('組合せ実測の割合不整合');
  }
  if(wins!==p.raceCount||top3!==3*p.raceCount)throw Error('組合せ実測の全頭件数不整合');
 }
 return v;
}
function renderFactorJointDaily(result,prestart){
 const host=$('factorJointDailyRows');if(!host)return;
 host.replaceChildren();
 try{
  if(!result.factorJointDailyStudy){host.append(el('p','旧形式の照合結果：実測の組合せ集計は未取得。','muted'));return;}
  const v=checkedFactorJointDaily(result,prestart);
  host.append(el('p',result.date.slice(0,4)+'/'+result.date.slice(4,6)+'/'+result.date.slice(6)+'｜今回の全頭照合 '+v.observedRaceCount+'R、追加取得なし。以前の照合分との合算はしません。','muted'));
  const rate=n=>(100*n).toFixed(1)+'%';
  for(const [i,p] of v.pairResults.entries()){
   const part=el('div',undefined,'arc-failure-row');
   part.append(el('strong',[[0,1],[2,3],[3,4]][i].map(j=>FACTOR_OUTCOME_NAMES[j]).join(' × ')),
    el('p','全頭評価不足 '+p.gradeHoldCount+'R／3群不足 '+p.groupHoldCount+'R／3群共通 '+p.raceCount+'/'+v.observedRaceCount+'R','muted'));
   if(p.raceCount){
    for(const [g,label] of [['both','両方S/A'],['one','片方のみS/A'],['neither','両方B/C']]){
     const c=p.groups[g];
     part.append(el('p',label+'：'+c.heads+'頭／1着 '+c.wins+'頭／3着内 '+c.top3+'頭'+
      (p.ratesShown?'（各R等重み：1着 '+rate(c.meanWin)+'／3着内 '+rate(c.meanTop3)+'）':'')));
    }
    if(!p.ratesShown)part.append(el('p','割合は3群共通10R以上まで保留。','muted'));
   }else part.append(el('p','共通Rがないため成績未集計。','muted'));
   host.append(part);
  }
 }catch(_){host.replaceChildren();host.append(el('p','組合せ実測の形式・件数が一致しないため表示保留。既存記録は変更しません。','muted'));}
}
function saveFactorOutcomeReview(result,requested,day){
 if(!requested.length)return;
 const compact=day.replaceAll('-','');
 if(!result||result.version!=='owner-factor-outcome-review-1'||
    result.date!==compact||result.status!=='reviewed'||result.additionalProviderReads!==0||
    result.researchOnly!==true||result.officialJraVerified!==false||result.formalScoreReady!==false||
    result.actualPurchase!==false||![0,1].includes(result.sourceReadCount)||
    result.raceCount!==requested.length||!Array.isArray(result.receipts)||
    result.observedRaceCount!==result.receipts.length||
    result.pendingRaceCount!==requested.length-result.receipts.length||
    result.receipts.length>requested.length||(result.sourceReadCount===0&&result.receipts.length))
  throw Error('研究採点の照合形式不正');
 const pendingNote=factorPendingReasonNote(result);
 const prestart=factorPrestartIndex(),{rows,ids}=factorOutcomeHistory(prestart),next=rows.slice();
 const allowed=new Map(requested.map(x=>[factorIdentity(x.snapshot),x.signature]));
 const seen=new Set();
 let added=0;
 for(const item of result.receipts){
  const s=validateFactorOutcome(item,prestart),id=factorIdentity(s);
  if(seen.has(id)||s.date!==compact||allowed.get(id)!==s.prestartSignature)throw Error('照合対象不一致');
  seen.add(id);
  if(!ids.has(id)){next.push(item);ids.add(id);added++;}
 }
 if(next.length>360)throw Error('研究成績の保存上限');
 if(added){
  const raw=JSON.stringify(next);
  if(raw.length>900000)throw Error('研究成績の容量上限');
  localStorage.setItem(FACTOR_OUTCOME_KEY,raw);
  if(localStorage.getItem(FACTOR_OUTCOME_KEY)!==raw)throw Error('保存を確認できません');
 }
 showFactorOutcomeHistory(day,' 今回新規 '+added+'R／初回維持 '+(seen.size-added)+'R／今回保留 '+result.pendingRaceCount+'R。'+pendingNote);
 renderFactorContribution(result);
 renderFactorJointDaily(result,prestart);
 prepareJointDayArchive(result,prestart);
 saveContributionArchiveDay(result);
}

// Read-only coordination of separate local research stores. Never promote an
// aggregate cohort or historical grade to a formal prestart score.
function integratedReadSource(lockFn,outcomeFn){
 let locks=null,outcomes=null;
 try{locks=lockFn();}catch(_){}
 if(locks!==null)try{outcomes=outcomeFn(locks);}catch(_){}
 return {locks,outcomes};
}
function integratedSources(){
 return {
  grade:integratedReadSource(factorPrestartIndex,locks=>new Map(factorOutcomeHistory(locks).rows.map(r=>[factorIdentity(r.snapshot),r]))),
  pedigree:integratedReadSource(pedigreeLockIndex,pedigreeOutcomeIndex),
  draw:integratedReadSource(drawLockIndex,drawOutcomeIndex),
  staff:integratedReadSource(staffCohortLockIndex,staffCohortOutcomeIndex),
  rotation:integratedReadSource(rotationCohortLockIndex,rotationCohortOutcomeIndex),
  body:integratedReadSource(bodyLockIndex,bodyOutcomeIndex),
  paddock:integratedReadSource(paddockLockIndex,paddockOutcomeIndex)
 };
}
const INTEGRATED_SOURCES=['grade','grade','grade','grade','grade','pedigree','draw','staff','rotation','body'];
function integratedCell(src,id,i){
 if(src.locks===null)return {saved:null,full:null,compared:null,roster:null};
 const p=src.locks.get(id)?.snapshot,o=src.outcomes?.get(id)?.snapshot;
 if(!p)return {saved:false,full:false,compared:false,roster:null};
 const key=INTEGRATED_SOURCES[i];
 if(key==='grade'){
  const n=p.horses.filter(h=>h.slots[i][0]!=='未評価').length,full=n===p.runnerCount;
  return {saved:n>0,full,compared:src.outcomes===null?null:full&&!!o&&o.counts[i][4][0]===0,
   roster:p.horses.map(h=>h.number).sort((a,b)=>a-b).join(',')};
 }
 const full=key==='rotation'?p.runners.every(r=>r[1]!=='unknown'):
  key==='body'?p.runners.every(r=>r[2]!=='unknown'):true;
 const contextOK=!['pedigree','draw','staff','rotation'].includes(key)||p.going!=='未確認';
 const assignmentOK=key!=='staff'||o?.assignmentStatus==='provider_fields_match';
 return {saved:true,full,compared:src.outcomes===null?null:full&&!!o&&contextOK&&assignmentOK,
  roster:p.runners.map(r=>r[0]).sort((a,b)=>a-b).join(',')};
}
function integratedStudySummary(sources,compact){
 const ids=new Set();
 for(const key of new Set(INTEGRATED_SOURCES)){
  for(const id of sources[key].locks?.keys()||[])if(!compact||id.split('|')[0]===compact)ids.add(id);
 }
 const factors=INTEGRATED_SOURCES.map(key=>({saved:sources[key].locks===null?null:0,
  full:sources[key].locks===null?null:0,compared:sources[key].outcomes===null?null:0}));
 let fullR=0,comparedR=0,mismatch=0;
 const races=[];
 for(const id of [...ids].sort()){
  const cells=INTEGRATED_SOURCES.map((key,i)=>integratedCell(sources[key],id,i));
  cells.forEach((c,i)=>{for(const k of ['saved','full','compared'])if(c[k]===true&&factors[i][k]!==null)factors[i][k]++;});
  const rosterMatch=new Set(cells.map(c=>c.roster).filter(Boolean)).size<=1;
  const full=rosterMatch&&cells.every(c=>c.full===true),compared=full&&cells.every(c=>c.compared===true);
  if(!rosterMatch)mismatch++;
  if(full)fullR++;
  if(compared)comparedR++;
  races.push({id,cells,rosterMatch,full,compared});
 }
 const hold=Object.entries(sources).filter(([,s])=>s.locks===null||s.outcomes===null).map(([key])=>key);
 return {factors,races,fullR,comparedR,mismatch,hold};
}
function renderIntegratedStudy(day){
 renderFactorJraReference(day);
 const host=$('integratedStudyRows'),detail=$('integratedStudyRaces'),status=$('integratedStudyStatus');
 host.replaceChildren();detail.replaceChildren();
 try{
  const sources=integratedSources(),all=integratedStudySummary(sources,''),picked=integratedStudySummary(sources,day.replaceAll('-','')||'invalid');
  const fmt=v=>v===null?'保留':String(v),counts=f=>[f.saved,f.full,f.compared].map(fmt).join(' / ');
  status.textContent='正式100点：未評価（独立したJRA公式照合・採点校正が未完了）。選択日 '+picked.races.length+'R／累計 '+all.races.length+'R（研究保存の重複除外）。'+
   '10項目全頭資料：選択日 '+picked.fullR+'R／累計 '+all.fullR+'R。全10項目比較可：'+picked.comparedR+'R／'+all.comparedR+'R。'+
   (all.hold.length?' 一部記録は読取保留のため件数は確認できた範囲のみ。':'')+
   (all.mismatch?' 馬番構成不一致 '+all.mismatch+'Rは統合対象外。':'');
  const t=table(['項目・配点','選択日 R','累計 R'],all.factors.map((f,i)=>[
   FACTOR_OUTCOME_NAMES[i]+' '+(100*FACTOR_STUDY_APPROVED_RAW[i]/FACTOR_STUDY_RAW_TOTAL).toFixed(2),
   counts(picked.factors[i]),counts(f)]));
  t.classList.add('arc-integrated-table');host.append(t);
  for(const r of picked.races){
   const [,track,race]=r.id.split('|'),missing=r.cells.flatMap((c,i)=>c.full===true?[]:[FACTOR_OUTCOME_NAMES[i]+(c.full===null?'（読取保留）':'')]),
    pending=r.cells.flatMap((c,i)=>c.full===true&&c.compared!==true?[FACTOR_OUTCOME_NAMES[i]]:[]);
   const row=el('div',undefined,'arc-failure-row');
   row.append(el('strong',track+' '+race+'R｜全頭資料 '+r.cells.filter(c=>c.full===true).length+'/10'),
    el('p',!r.rosterMatch?'馬番構成不一致（統合保留）':missing.length?'不足：'+missing.join('・'):'全10項目の研究資料あり','muted'));
   if(pending.length)row.append(el('p','比較条件・照合保留：'+pending.join('・'),'muted'));
   detail.append(row);
  }
  if(!picked.races.length)detail.append(el('p','選択日に確認できる研究保存記録はありません。','muted'));
  const p=sources.paddock;
  $('integratedStudyPaddock').textContent='パドック（別研究・配点外）：端末累計 保存 '+fmt(p.locks?.size??null)+'R／照合 '+fmt(p.outcomes?.size??null)+'R。区分研究は採点ではありません。保存後の署名再検証は未実施。';
 }catch(_){
  host.replaceChildren();detail.replaceChildren();
  status.textContent='研究記録の統合表示は保留。既存記録は変更・削除しません。正式100点は未評価。';
  $('integratedStudyPaddock').textContent='';
 }
}

let preliminaryRequest=0;
function clearPreliminary(){
 clearThj();
 preliminaryRequest++;
 $('provisionalRaces').replaceChildren();
 $('provisionalStatus').textContent='まだ照合していません。自動で成績APIは呼びません。';
 $('provisionalCheck').disabled=false;
 showFactorOutcomeHistory($('day').value);
 showDrawOutcomes($('day').value);showBodyOutcomes($('day').value);showPaddockOutcomes($('day').value);showPedigreeOutcomes($('day').value);showStaffCohortOutcomes($('day').value);showRotationCohortOutcomes($('day').value);renderIntegratedStudy($('day').value);
}
$('provisionalCheck').onclick=async()=>{
 const seq=++preliminaryRequest,day=$('day').value,btn=$('provisionalCheck');
 $('provisionalRaces').replaceChildren();
 if(!validDay(day)){
  $('provisionalStatus').textContent='開催日を選び直してください。';return;
 }
 btn.disabled=true;
 $('provisionalStatus').textContent='本人用の固定記録を検証中。JRDB成績は発走後のみ取得します。';
 try{
  const {receipts,source,coverageNote}=await signedForPreliminary(day);
  if(seq!==preliminaryRequest)return;
  const expected=expectedPreliminaryRaces(receipts,day);
  let factorReceipts=[];
  try{
   factorReceipts=[...factorPrestartIndex().values()].filter(r=>r.snapshot.date===day.replaceAll('-',''));
   if(factorReceipts.length>36||JSON.stringify(factorReceipts).length>250000)throw Error('研究採点上限');
  }catch(_){factorReceipts=[];}
  let drawReceipts=[];
  try{
   drawReceipts=[...drawLockIndex().values()].filter(r=>r.snapshot.date===day.replaceAll('-',''));
   if(drawReceipts.length>36||JSON.stringify(drawReceipts).length>100000)throw Error('枠斤量上限');
  }catch(_){drawReceipts=[];}
  let bodyReceipts=[];
  try{
   bodyReceipts=[...bodyLockIndex().values()].filter(r=>r.snapshot.date===day.replaceAll('-',''));
   if(bodyReceipts.length>36||JSON.stringify(bodyReceipts).length>100000)throw Error('馬体研究上限');
  }catch(_){bodyReceipts=[];}
  let paddockReceipts=[];
  try{
   paddockReceipts=[...paddockLockIndex().values()].filter(r=>r.snapshot.date===day.replaceAll('-',''));
   if(paddockReceipts.length>36||JSON.stringify(paddockReceipts).length>100000)throw Error('パドック研究上限');
  }catch(_){paddockReceipts=[];}
  let pedigreeReceipts=[];
  try{
   pedigreeReceipts=[...pedigreeLockIndex().values()].filter(r=>r.snapshot.date===day.replaceAll('-',''));
   if(pedigreeReceipts.length>36||JSON.stringify(pedigreeReceipts).length>150000)throw Error('血統研究上限');
  }catch(_){pedigreeReceipts=[];}
  let staffReceipts=[];
  try{
   staffReceipts=[...staffCohortLockIndex().values()].filter(r=>r.snapshot.date===day.replaceAll('-',''));
   if(staffReceipts.length>36||JSON.stringify(staffReceipts).length>150000)throw Error('騎手・厩舎研究上限');
  }catch(_){staffReceipts=[];}
  let rotationReceipts=[];
  try{
   rotationReceipts=[...rotationCohortLockIndex().values()].filter(r=>r.snapshot.date===day.replaceAll('-',''));
   if(rotationReceipts.length>36||JSON.stringify(rotationReceipts).length>80000)throw Error('ローテ研究上限');
  }catch(_){rotationReceipts=[];}
  const payload={date:day,receipts};
  if(rotationReceipts.length)payload.rotationReceipts=rotationReceipts;
  if(staffReceipts.length)payload.staffReceipts=staffReceipts;
  if(pedigreeReceipts.length)payload.pedigreeReceipts=pedigreeReceipts;
  if(paddockReceipts.length)payload.paddockReceipts=paddockReceipts;
  if(bodyReceipts.length)payload.bodyReceipts=bodyReceipts;
  if(factorReceipts.length)payload.factorReceipts=factorReceipts;
  if(drawReceipts.length)payload.drawReceipts=drawReceipts;
  const res=await fetch('/api/owner-prestart-tse-review',{
   method:'POST',cache:'no-store',credentials:'same-origin',
   headers:{'X-Keiba-Request':'private','Content-Type':'application/json','Accept':'application/json'},
   body:JSON.stringify(payload)
  });
  if(!res.ok)throw Error('成績照合失敗');
  const report=checkedPreliminary(await res.json(),day,expected);
  if(seq!==preliminaryRequest)return;
  showPreliminary(report);
  if(factorReceipts.length){
   try{saveFactorOutcomeReview(report.factorOutcomeReview,factorReceipts,day);}
   catch(_){showFactorOutcomeHistory(day,' 今回の研究採点照合は保留（既存記録は維持）。');}
  }else showFactorOutcomeHistory(day);
  if(drawReceipts.length){
   try{saveDrawOutcomes(report.drawWeightReview,drawReceipts,day);}
   catch(_){showDrawOutcomes(day,' 今回の枠斤量照合は保留。');}
  }else showDrawOutcomes(day);
  if(bodyReceipts.length){
   try{saveBodyOutcomes(report.bodyStudyReview,bodyReceipts,day);}
   catch(_){showBodyOutcomes(day,' 今回の馬体研究照合は保留。');}
  }else showBodyOutcomes(day);
  if(paddockReceipts.length){
   try{savePaddockOutcomes(report.paddockStudyReview,paddockReceipts,day);}
   catch(_){showPaddockOutcomes(day,' 今回のパドック研究照合は保留。');}
  }else showPaddockOutcomes(day);
  if(pedigreeReceipts.length){
   try{savePedigreeOutcomes(report.pedigreeStudyReview,pedigreeReceipts,day);}
   catch(_){showPedigreeOutcomes(day,' 今回の血統研究照合は保留。');}
  }else showPedigreeOutcomes(day);
  if(staffReceipts.length){
   try{saveStaffCohortOutcomes(report.staffStudyReview,staffReceipts,day);}
   catch(_){showStaffCohortOutcomes(day,' 今回の騎手・厩舎研究照合は保留。');}
  }else showStaffCohortOutcomes(day);
  if(rotationReceipts.length){
   try{saveRotationCohortOutcomes(report.rotationStudyReview,rotationReceipts,day);}
   catch(_){showRotationCohortOutcomes(day,' 今回のローテ研究照合は保留。');}
  }else showRotationCohortOutcomes(day);
  renderIntegratedStudy(day);
  $('provisionalStatus').textContent=source+'記録 '+expected.size+
   'Rをすべて対象にJRDB暫定着順との参考比較が完了。'+
   'この保存元以外の未固定・別保存レースは含みません。'+
   'JRA公式の結果・的中・払戻・回収率に加算していません。'+coverageNote;
 }catch(_){
  if(seq===preliminaryRequest)
   $('provisionalStatus').textContent='暫定照合ができませんでした。記録・仮想収支は変更していません。';
 }finally{
  if(seq===preliminaryRequest)btn.disabled=false;
 }
};

const THJ_VERSION='owner-prestart-thj-100yen-reference-1';
let thjRequest=0;
function clearThj(){
 thjRequest++;
 $('thjSummary').replaceChildren();
 $('thjCoverage').textContent='';
 $('thjVenues').replaceChildren();
 $('thjRaces').replaceChildren();
 $('thjStatus').textContent='未実行。JRDBへの払戻照会はしていません。';
 $('thjCheck').disabled=false;
}
function checkThj(raw,day,expected){
 if(!raw||raw.version!==THJ_VERSION||raw.date!==day||
    raw.source!=='jrdb_thj_provider_reference'||raw.unitYen!==100||
    raw.researchOnly!==true||raw.privateOwnerOnly!==true||
    raw.officialJraVerified!==false||raw.payoutOfficiallyVerified!==false||
    raw.actualPurchase!==false||raw.predictionReady!==false||
    raw.changesExistingReceipts!==false||
    raw.writesPersistentResults!==false||
    ![0,1].includes(raw.providerReadCount)||
    !Array.isArray(raw.races)||raw.raceCount!==raw.races.length||
    raw.raceCount!==expected.size||raw.raceCount<1||raw.raceCount>36||
    !Number.isInteger(raw.observedRaces)||!Number.isInteger(raw.pendingRaces)||
    raw.observedRaces+raw.pendingRaces!==raw.raceCount||
    !Number.isInteger(raw.reviewedInvestedYen)||raw.reviewedInvestedYen<0||
    !Number.isInteger(raw.reviewedReturnedYen)||raw.reviewedReturnedYen<0||
    !Number.isInteger(raw.reviewedProfitYen)||
    !Number.isInteger(raw.pendingStakeYen)||raw.pendingStakeYen<0||
    !Number.isInteger(raw.providerMatchedRaces)||raw.providerMatchedRaces<0)
  throw Error('JRDB払戻資料の形式を確認できません');
 const seen=new Set(), allowed=new Set([
  'pending','refund_review','format_review','provider_observed']);
 let observed=0,invested=0,returned=0,pending=0,hits=0;
 for(const r of raw.races){
  const key=r?.track+'|'+r?.race;
  if(seen.has(key)||!Number.isInteger(r?.race)||r.race<1||r.race>12||
     expected.get(key)!==r.trifectaPoints||!allowed.has(r.status)||
     r.officialJraVerified!==false)
   throw Error('JRDB払戻レースを照合できません');
  seen.add(key);
  if(r.status==='provider_observed'){
   if(r.investedYen!==100*r.trifectaPoints||
      !Number.isInteger(r.returnedYen)||r.returnedYen<0||
      !Number.isInteger(r.providerMatchedTickets)||r.providerMatchedTickets<0||
      r.providerMatchedTickets>6||r.providerMatchedTickets>r.trifectaPoints||
      (r.returnedYen===0)!==(r.providerMatchedTickets===0))
    throw Error('JRDB払戻計算に矛盾');
   observed++;invested+=r.investedYen;returned+=r.returnedYen;
   hits+=Number(r.providerMatchedTickets>0);
  }else{
   if(r.investedYen!==null||r.returnedYen!==null||
      r.providerMatchedTickets!==null)
    throw Error('未確定払戻を集計に含めません');
   pending+=r.trifectaPoints*100;
  }
 }
 if(raw.observedRaces!==observed||raw.pendingRaces!==raw.raceCount-observed||
    raw.reviewedInvestedYen!==invested||
    raw.reviewedReturnedYen!==returned||
    raw.reviewedProfitYen!==returned-invested||
    raw.pendingStakeYen!==pending||
    raw.providerMatchedRaces!==hits||
    (raw.providerReadCount===0&&observed!==0)||
    (invested===0?raw.reviewedRoiPercent!==null:
      typeof raw.reviewedRoiPercent!=='number'||
      !Number.isFinite(raw.reviewedRoiPercent)||
      Math.abs(raw.reviewedRoiPercent-returned*100/invested)>0.011))
  throw Error('JRDB払戻合計が一致しません');
 return raw;
}
$('thjCheck').onclick=async()=>{
 if($('thjCheck').disabled)return;
 const day=$('day').value,seq=++thjRequest,button=$('thjCheck');
 $('thjSummary').replaceChildren();$('thjRaces').replaceChildren();
 $('thjCoverage').textContent='';$('thjVenues').replaceChildren();
 if(!validDay(day)){
  $('thjStatus').textContent='開催日を正しく選んでください。';return;
 }
 button.disabled=true;
 $('thjStatus').textContent='固定記録の署名確認後、JRDBの払戻資料を照合中…';
 try{
  const {receipts,source,coverageNote}=await signedForPreliminary(day);
  if(seq!==thjRequest||$('day').value!==day)return;
  const expected=expectedPreliminaryRaces(receipts,day);
  const resp=await fetch('/api/owner-prestart-thj-review',{
   method:'POST',credentials:'same-origin',cache:'no-store',
   headers:{'X-Keiba-Request':'private','Content-Type':'application/json',
    'Accept':'application/json'},
   body:JSON.stringify({date:day,receipts})
  });
  if(!resp.ok)throw Error('JRDB source unavailable');
  const data=checkThj(await resp.json(),day,expected);
  if(seq!==thjRequest||$('day').value!==day)return;
  $('thjSummary').append(
   stat('JRDB払戻確認済み',data.observedRaces+'R'),
   stat('要確認・結果待ち',data.pendingRaces+'R'),
   stat('参考投資（確認済みのみ）',yen(data.reviewedInvestedYen)),
   stat('JRDB参考払戻',yen(data.reviewedReturnedYen)),
   stat('参考収支',data.observedRaces?yen(data.reviewedProfitYen):'未確定'),
   stat('JRDB参考回収率',pct(data.reviewedRoiPercent))
  );
  $('thjCoverage').textContent='固定済み合計 '+yen(data.reviewedInvestedYen+data.pendingStakeYen)+
   '／収支計算対象外 '+yen(data.pendingStakeYen)+'（'+data.pendingRaces+
   'R）。未確定分を不的中や0円払戻とは扱いません。';
  const venues=new Map();
  for(const row of data.races){
   if(!venues.has(row.track))venues.set(row.track,{done:0,pending:0,stake:0,returned:0,held:0,hits:0});
   const v=venues.get(row.track);
   if(row.status==='provider_observed'){
    v.done++;v.stake+=row.investedYen;v.returned+=row.returnedYen;
    v.hits+=Number(row.providerMatchedTickets>0);
   }else{v.pending++;v.held+=100*row.trifectaPoints;}
  }
  for(const [track,v] of venues){
   const section=el('div',undefined,'stat');
   section.append(el('strong',track),el('p','確認 '+v.done+'R／保留 '+v.pending+
    'R／候補一致 '+v.hits+'R','muted'),
    el('p','参考投資 '+yen(v.stake)+'／参考払戻 '+yen(v.returned),'muted'),
    el('p','参考収支 '+(v.done?yen(v.returned-v.stake):'未確定')+
     '／参考回収率 '+pct(v.stake?v.returned*100/v.stake:null),'muted'),
    el('p','集計対象外 '+yen(v.held),'muted'));
   $('thjVenues').append(section);
  }
  const labels={pending:'払戻未取得',refund_review:'返還確認が必要',
   format_review:'組番形式確認が必要',provider_observed:'JRDB払戻資料あり'};
  for(const row of [...data.races].sort((a,b)=>a.track.localeCompare(b.track,'ja')||a.race-b.race)){
   $('thjRaces').append(el('p',row.track+' '+row.race+'R｜'+
     labels[row.status]+'｜3連単 '+row.trifectaPoints+'点'+
     (row.status==='provider_observed'?
      '｜参考払戻 '+yen(row.returnedYen):'｜仮想収支は保留'),'muted'));
  }
  $('thjStatus').textContent=source+' '+data.raceCount+'Rを対象にJRDB払戻'+
    data.observedRaces+'Rを参考照合。未確定'+data.pendingRaces+
    'Rは収支から除外。JRA公式結果は独立未確認、実購入なし。'+
    '保存済みの3連単・正式収支には反映していません。'+coverageNote;
 }catch(_){
  if(seq===thjRequest)
   $('thjStatus').textContent='JRDB払戻を安全に照合できませんでした。'+
     '買い目・保存済み記録・正式収支は変更していません。';
 }finally{if(seq===thjRequest)button.disabled=false;}
};
async function readReport(day){
 // A durable private archive wins when configured; if no archived races exist,
 // older local-only signed research receipts remain readable as a fallback.
 const archivedResponse=await fetch(
  '/api/owner-100yen-archived?date='+encodeURIComponent(day),{
   cache:'no-store',credentials:'same-origin',
   headers:{'X-Keiba-Request':'private','Accept':'application/json'}
  });
 if(!archivedResponse.ok)throw Error('サーバーの保存済み記録を確認できません。');
 const archived=await archivedResponse.json();
 if(typeof archived?.archiveEnabled!=='boolean'||typeof archived.available!=='boolean'||
    (archived.available&&(!archived.archiveEnabled||!archived.review))||
    (!archived.available&&archived.review!=null))
  throw Error('サーバー保存状態を確認できません。');
 if(archived.available)return {body:archived,signed:true,serverArchived:true};
 const raw=localStorage.getItem(LOCKED_STORAGE);
 if(raw){
  if(raw.length>650000)throw Error('固定記録が大きすぎます');
  const all=JSON.parse(raw);
  if(!Array.isArray(all)||all.length>360)throw Error('固定記録の形式が違います');
  const selected=all.filter(x=>x&&x.snapshot&&x.snapshot.date===day);
  if(selected.length){
   const res=await fetch('/api/owner-100yen-verify-receipts',{
    method:'POST',credentials:'same-origin',cache:'no-store',
    headers:{'X-Keiba-Request':'private','Content-Type':'application/json','Accept':'application/json'},
    body:JSON.stringify({date:day,receipts:selected})
   });
   const body=await res.json();
   if(!res.ok)throw Error('署名付き記録の検証に失敗しました');
   if(body.serverSigned!==true||body.captureAuditVerified!==false||
      body.officialScheduleVerified!==false||body.officialFeedConnected!==false)
    throw Error('固定記録の検証状態を確認できません');
   return {body,signed:true};
  }
 }
 const res=await fetch('/api/owner-100yen-review?date='+encodeURIComponent(day),{
  cache:'no-store',credentials:'same-origin',
  headers:{'X-Keiba-Request':'private','Accept':'application/json'}});
 const body=await res.json();
 if(!res.ok)throw Error(body.error||'集計を表示できません。');
 return {body,signed:false};
}

// Public official-site observation is deliberately distinct from
// independent JRA certification, immutable prestart picks and simulated ROI.
const JRA_PROBE_VERSION='owner-jra-public-result-probe-1';
const JRA_TRACKS=new Set(['札幌','函館','福島','新潟','東京','中山',
 '中京','京都','阪神','小倉']);
let jraCandidateRequest=0;
function clearJraCandidate(){
 jraCandidateRequest++;
 $('jraResultCandidates').replaceChildren();
 $('jraResultStatus').textContent='未実行。新しい結果候補の照会はしていません。';
 $('jraResultCheck').disabled=false;
}
// Same-response JRA candidate corroboration of derived research counts only.
 // No raw finishing order beyond the existing public payout candidate or
 // new provider requests. Only separately authorized classifications are saved.
const jraFactorReference=new Map();
// Owner-authorized private classification-only log. The one existing JRA
// result read uses POST only when BOTH original local receipts exist.
const JRA_FACTOR_REF_KEY='keiba-nine-owner-jra-factor-reference-v1';
const JRA_FACTOR_REF_VERSION='owner-jra-factor-reference-lock-1';
const JRA_FACTOR_REF_REPORT='owner-jra-factor-reference-review-1';
const JRA_FACTOR_REF_LIMIT=320000;
function jraFactorLocalPair(day,track,race){
 const id=day.replaceAll('-','')+'|'+track+'|'+race,pre=factorPrestartIndex(),
  outcomes=new Map(factorOutcomeHistory(pre).rows.map(r=>[factorIdentity(r.snapshot),r]));
 return pre.has(id)&&outcomes.has(id)?{prestart:pre.get(id),outcome:outcomes.get(id)}:null;
}
async function fetchJraFactorCandidate(day,track,race,url,headers){
 let pair=null;
 try{pair=jraFactorLocalPair(day,track,race);}catch(_){}
 if(pair){
  const response=await fetch('/api/jra/result-factor-candidate',{method:'POST',cache:'no-store',credentials:'same-origin',
   headers:{...headers,'Content-Type':'application/json'},
   body:JSON.stringify({date:day,track,race,url:url||'',factorReceipt:pair.prestart,factorOutcome:pair.outcome})});
  return {response,pair};
 }
 const query='date='+encodeURIComponent(day)+'&track='+encodeURIComponent(track)+'&race='+race+
  (url?'&url='+encodeURIComponent(url):'');
 return {response:await fetch((url?'/api/jra/result-candidate?':'/api/jra/result-auto-candidate?')+query,
  {cache:'no-store',credentials:'same-origin',headers}),pair:null};
}
function jraFactorSignedReceipt(item,pair){
 const p=pair?.prestart?.snapshot,o=pair?.outcome?.snapshot,s=item?.snapshot;
 if(!p||!o||!s||Object.keys(item).sort().join(',')!=='signature,snapshot'||
   Object.keys(s).sort().join(',')!=='actualPurchase,categories,date,formalScoreReady,officialJraVerified,outcomeSignature,prestartSignature,race,researchOnly,track,version'||
   s.version!==JRA_FACTOR_REF_VERSION||s.date!==p.date||s.track!==p.track||s.race!==p.race||
   s.prestartSignature!==pair.prestart.signature||s.outcomeSignature!==pair.outcome.signature||
   typeof item.signature!=='string'||!/^[a-f0-9]{64}$/.test(item.signature)||
   s.researchOnly!==true||s.officialJraVerified!==false||s.formalScoreReady!==false||s.actualPurchase!==false||
   !Array.isArray(s.categories)||s.categories.length!==10||
   !s.categories.some(c=>c==='matched'||c==='different')||
   s.categories.some((c,i)=>!['matched','different','hold'].includes(c)||
     (c==='hold')!==p.horses.some(h=>h.slots[i][0]==='未評価')))
  throw Error('JRA研究分類の形式・元記録不一致');
 return s;
}
function jraFactorSavedIndex(){
 const rows=factorLocalList(JRA_FACTOR_REF_KEY,JRA_FACTOR_REF_LIMIT),index=new Map();
 if(!rows.length)return index;
 const pre=factorPrestartIndex(),out=new Map(factorOutcomeHistory(pre).rows.map(r=>[factorIdentity(r.snapshot),r]));
 for(const row of rows){
  if(!row?.snapshot)throw Error('JRA研究分類不正');
  const id=factorIdentity(row.snapshot);
  jraFactorSignedReceipt(row,{prestart:pre.get(id),outcome:out.get(id)});
  if(index.has(id))throw Error('JRA研究分類重複');
  index.set(id,row);
 }
 return index;
}
function saveJraFactorClassification(receipt,pair){
 const s=jraFactorSignedReceipt(receipt,pair),id=factorIdentity(s),index=jraFactorSavedIndex();
 if(index.has(id))return 'first';
 if(index.size>=360)throw Error('JRA研究分類上限');
 const raw=JSON.stringify([...index.values(),receipt]);
 if(raw.length>JRA_FACTOR_REF_LIMIT)throw Error('JRA研究分類容量');
 localStorage.setItem(JRA_FACTOR_REF_KEY,raw);
 return 'saved';
}
function jraFactorSavedCounts(rows){
 const counts=Array.from({length:10},()=>[0,0,0]);
 for(const {snapshot:s} of rows)s.categories.forEach((c,i)=>counts[i][['matched','different','hold'].indexOf(c)]++);
 return counts;
}
function renderFactorJraSaved(day){
 refreshSignedCalibration();
 const status=$('integratedJraFactorSavedStatus'),host=$('integratedJraFactorSavedRows');
 host.replaceChildren();
 try{
  const all=[...jraFactorSavedIndex().values()],picked=all.filter(r=>r.snapshot.date===day.replaceAll('-',''));
  status.textContent='署名付き分類の保存：選択日 '+picked.length+'R／累計 '+all.length+'R。初回固定・端末内のみ（保存後の署名再検証なし）。';
  if(!all.length)return;
  const a=jraFactorSavedCounts(all),b=jraFactorSavedCounts(picked);
  const t=table(['項目','選択日 R','累計 R'],a.map((v,i)=>[FACTOR_OUTCOME_NAMES[i],b[i].join(' / '),v.join(' / ')]));
  t.classList.add('arc-integrated-table');
  host.append(el('p','一致 / 差異 / 保留（研究評価不足）の順','muted'),t);
 }catch(_){status.textContent='署名付き分類の読取保留。既存記録は削除しません。';}
}
function verifiedJraFactorComparison(report,pair,pre,outcomes){
 const review=report.factorReferenceReview;
 const held=reason=>({kind:'hold',reason,matched:[],different:[],unassessed:[]});
 if(!review||review.version!==JRA_FACTOR_REF_REPORT||review.researchOnly!==true||
   review.officialJraVerified!==false||review.formalScoreReady!==false||
   review.actualPurchase!==false||review.additionalProviderReads!==0)
  return held('サーバーの研究署名確認待ち');
 if(review.status==='record_unverified'&&review.researchReceiptsVerified===false&&review.receipt===null)
  return held('元の研究記録の署名を確認できません');
 if(review.researchReceiptsVerified!==true)return held('研究署名確認待ち');
 if(review.status==='held'&&review.receipt===null){
  const reasons={roster:'全頭馬番・同着確認待ち',timing:'発走時刻・研究記録時刻確認待ち',
   candidate_contract:'JRA候補形式確認待ち',unassessed:'全頭研究評価なし'};
  return held(reasons[review.reason]||'JRA比較条件未確認');
 }
 if(review.status!=='compared'||review.reason!==null)return held('研究分類未確認');
 const current=jraFactorLocalPair(report.date,report.track,report.race);
 if(!current||current.prestart.signature!==pair.prestart.signature||current.outcome.signature!==pair.outcome.signature)
  return held('比較中に元記録が変更されました');
 const s=jraFactorSignedReceipt(review.receipt,current),local=factorJraComparison(report,pre,outcomes);
 if(local.kind==='hold')return local;
 const expected=Array.from({length:10},(_,i)=>local.unassessed.includes(i)?'hold':local.different.includes(i)?'different':'matched');
 if(JSON.stringify(s.categories)!==JSON.stringify(expected))return held('サーバーと端末の分類不一致');
 local.signing='verified';
 try{local.saved=saveJraFactorClassification(review.receipt,current);}
 catch(_){local.saved='held';}
 return local;
}
function factorJraRosterMatches(report,p){
 const r=report.researchRosterCandidate;
 if(report.podiumShape!=='single_third_place'||report.trifectaCandidates.length!==1||
    !r||Object.keys(r).sort().join(',')!=='horseNumberMask,runnerCount'||
    !Number.isInteger(r.runnerCount)||r.runnerCount!==p.runnerCount||
    !Number.isInteger(r.horseNumberMask)||r.horseNumberMask<1||r.horseNumberMask>=2**18)return false;
 const mask=p.horses.reduce((m,h)=>m|(1<<(h.number-1)),0);
 return mask===r.horseNumberMask&&report.trifectaCandidates[0].ticket.every(n=>(mask&(1<<(n-1)))!==0);
}
function factorJraComparison(report,prestart,outcomes,now=Date.now()){
 const id=report.date.replaceAll('-','')+'|'+report.track+'|'+report.race;
 const p=prestart.get(id)?.snapshot;
 const hold=reason=>({kind:'hold',reason,matched:[],different:[],unassessed:[]});
 if(!p)return hold('発走前研究評価なし');
 if(!factorJraRosterMatches(report,p))return hold('全頭馬番構成・同着等の確認待ち');
 const time=report.displayedPostTime;
 if(typeof time!=='string'||!/^(?:[01][0-9]|2[0-3]):[0-5][0-9]$/.test(time))
  return hold('JRA発走時刻未確認');
 const off=Date.parse(report.date+'T'+time+':00+09:00'),captured=factorCalibrationTime(p.capturedAt);
 if(!Number.isFinite(captured)||!Number.isFinite(now)||off!==factorCalibrationTime(p.scheduledOffAt)||
    !(captured<off&&off<now))return hold('発走前保存・発走時刻の一致未確認');
 const o=outcomes.get(id)?.snapshot;
 if(!o)return hold('JRDB暫定成績未照合');
 if(!(factorCalibrationTime(o.observedAt)>=off))return hold('JRDB成績取得時刻未確認');
 const ticket=report.trifectaCandidates[0].ticket,matched=[],different=[],unassessed=[];
 for(let i=0;i<FACTOR_OUTCOME_NAMES.length;i++){
  if(p.horses.some(h=>h.slots[i][0]==='未評価')){unassessed.push(i);continue;}
  const counts=Array.from({length:5},()=>[0,0,0,0]);
  for(const h of p.horses){
   const c=counts[FACTOR_OUTCOME_BANDS.indexOf(h.slots[i][0])],place=ticket.indexOf(h.number);
   c[0]++;
   if(place>=0)for(let k=1;k<=3;k++)c[k]+=Number(place<k);
  }
  (JSON.stringify(counts)===JSON.stringify(o.counts[i])?matched:different).push(i);
 }
 return matched.length||different.length?{kind:different.length?'different':'matched',reason:'',
  matched,different,unassessed}:hold('全頭研究評価のある項目なし');
}
function factorJraComparisonText(c){
 if(c.kind==='hold')return '保留：'+c.reason;
 return '評価帯別件数 一致 '+c.matched.length+'項目／差異 '+c.different.length+
  '項目／未評価含む '+c.unassessed.length+'項目'+(c.different.length?'（'+c.different.map(i=>FACTOR_OUTCOME_NAMES[i]).join('・')+'）':'')+'。'+
  (c.signing==='verified'?'元記録の署名確認済み・'+(c.saved==='saved'?'分類保存':c.saved==='first'?'初回分類保持':'分類保存保留')+'。':'端末内の参考比較・署名未再検証。');
}
function renderFactorJraReference(day){
 renderFactorJraSaved(day);
 const host=$('integratedJraFactorRows'),status=$('integratedJraFactorStatus');
 host.replaceChildren();
 const compact=day.replaceAll('-',''),rows=[...jraFactorReference].filter(([id])=>id.split('|')[0]===compact);
 if(!rows.length){status.textContent='この画面内の参考比較は未実行です。';return;}
 status.textContent='この画面内のJRA候補確認対象 '+rows.length+'R：全比較対象項目一致 '+rows.filter(([,c])=>c.kind==='matched').length+
  'R／差異あり '+rows.filter(([,c])=>c.kind==='different').length+'R／保留 '+rows.filter(([,c])=>c.kind==='hold').length+
  'R。公式確定・正式採点は未認証。';
 for(const [id,c] of rows){
  const [,track,race]=id.split('|'),part=el('div',undefined,'arc-failure-row');
  part.append(el('strong',track+' '+race+'R'),el('p',factorJraComparisonText(c),'muted'));host.append(part);
 }
}
function recordFactorJraReference(report,pair=null){
 let comparison;
 try{
  const p=factorPrestartIndex(),o=new Map(factorOutcomeHistory(p).rows.map(r=>[factorIdentity(r.snapshot),r]));
  comparison=pair?verifiedJraFactorComparison(report,pair,p,o):factorJraComparison(report,p,o);
 }catch(_){comparison={kind:'hold',reason:'端末の研究記録を読取保留',matched:[],different:[],unassessed:[]};}
 return setFactorJraReference(report.date,report.track,report.race,comparison);
}
function setFactorJraReference(day,track,race,comparison){
 const id=day.replaceAll('-','')+'|'+track+'|'+race;
 if(jraFactorReference.size>=360&&!jraFactorReference.has(id))jraFactorReference.delete(jraFactorReference.keys().next().value);
 jraFactorReference.set(id,comparison);
 renderFactorJraReference($('day').value);
 return comparison;
}
function recordFactorJraHold(day,track,race,reason){
 return setFactorJraReference(day,track,race,{kind:'hold',reason,matched:[],different:[],unassessed:[]});
}
if(typeof window!=='undefined'){
 window.addEventListener('storage',refreshSignedCalibration);
 window.addEventListener('focus',refreshSignedCalibration);
 window.addEventListener('pageshow',refreshSignedCalibration);
}
function signedCalibrationRecords(){
 const pre=factorPrestartIndex(),refs=jraFactorSavedIndex(),{rows}=factorOutcomeHistory(pre);
 // A damaged optional context store cannot block the existing grade study.
 let course=new Map();try{course=drawLockIndex();}catch(_){}

 return rows.map(outcome=>{
  const id=factorIdentity(outcome.snapshot);
  return {prestart:pre.get(id),outcome,reference:refs.get(id)||null,courseContext:course.get(id)||null,includeGoing:true};
 }).sort((a,b)=>factorIdentity(a.outcome.snapshot).localeCompare(factorIdentity(b.outcome.snapshot)));
}
function checkedCalibrationBatch(report,records){
 if(!report||report.version!=='owner-jra-calibration-verification-1'||
    report.researchOnly!==true||report.officialJraVerified!==false||report.formalScoreReady!==false||
    report.actualPurchase!==false||report.additionalProviderReads!==0||
    !Array.isArray(report.records)||report.records.length!==records.length)
  throw Error('研究署名の応答不正');
 return report.records.map((v,i)=>{
  const item=records[i];
  const withContext=Object.prototype.hasOwnProperty.call(item,'courseContext');
  const withGoing=item.includeGoing===true;
  const fields=withContext?'categories,courseContext,courseContextSignature,courseContextStatus,index,outcomeSignature,pairVerified,prestartSignature,referenceSignature,referenceStatus':
   'categories,index,outcomeSignature,pairVerified,prestartSignature,referenceSignature,referenceStatus';
  if(!v||Object.keys(v).sort().join(',')!==fields||
     v.index!==i||typeof v.pairVerified!=='boolean'||!['verified','missing','invalid'].includes(v.referenceStatus))
   throw Error('研究署名の応答不正');
  if(!v.pairVerified){
   if(v.referenceStatus!=='invalid'||v.prestartSignature!==null||v.outcomeSignature!==null||
      v.referenceSignature!==null||v.categories!==null)throw Error('未確認記録の応答不正');
  }else{
   if(v.prestartSignature!==item.prestart.signature||v.outcomeSignature!==item.outcome.signature)
    throw Error('元記録の署名不一致');
   if(v.referenceStatus==='verified'){
    if(!item.reference||v.referenceSignature!==item.reference.signature||
       JSON.stringify(v.categories)!==JSON.stringify(item.reference.snapshot.categories))
     throw Error('分類の署名不一致');
   }else if(v.referenceSignature!==null||v.categories!==null||
            (v.referenceStatus==='missing')!==(item.reference===null))throw Error('分類の応答不正');
  }
  if(withContext){
   if(!['verified','missing','invalid'].includes(v.courseContextStatus))throw Error('条件署名の応答不正');
   if(v.courseContextStatus==='verified'){
    const c=v.courseContext,d=item.courseContext?.snapshot;
    if(!v.pairVerified||!d||v.courseContextSignature!==item.courseContext.signature||
       !c||Object.keys(c).sort().join(',')!==(withGoing?'distanceM,going,surface,turn':'distanceM,surface,turn')||
       (withGoing&&(![...KNOWN_GOINGS,'未確認'].includes(c.going)||c.going!==d.going))||
       !['芝','ダート'].includes(c.surface)||!['右','左','直線'].includes(c.turn)||
       !Number.isInteger(c.distanceM)||c.distanceM<800||c.distanceM>3600||
       ['surface','distanceM','turn'].some(k=>c[k]!==d[k]))throw Error('条件署名の不一致');
   }else if(v.courseContext!==null||v.courseContextSignature!==null||
            (!v.pairVerified?v.courseContextStatus!=='invalid':
             (v.courseContextStatus==='missing')!==(item.courseContext===null)))
    throw Error('条件の応答不正');
  }
  return {item,verified:v};
 });
}
// Descriptive within-race group comparison. Only locally shape-validated,
// server signature-confirmed prestart/outcome pairs reach this study.
function factorBandCase(row,index){
 const s=row.snapshot,cells=s.counts[index];
 if(!Array.isArray(cells)||cells.length!==5||cells.some(c=>!Array.isArray(c)||c.length!==4||
    c.some(n=>!Number.isInteger(n)||n<0)||c[1]>c[2]||c[2]>c[3]||c[3]>c[0])||
    [0,1,2,3].some((j)=>cells.reduce((n,c)=>n+c[j],0)!==[s.runnerCount,1,2,3][j])||s.runnerCount<4)
  return {hold:'invalid'};
 if(cells[4][0]!==0)return {hold:'ungraded'};
 const high=cells[0].map((v,j)=>v+cells[1][j]),low=cells[2].map((v,j)=>v+cells[3][j]);
 if(!high[0]||!low[0])return {hold:'single'};
 return {hold:null,date:s.date,high,low};
}
function factorBandSummary(cases){
 const holds={invalid:0,ungraded:0,single:0},days=new Set();
 const metrics={win:{high:0,low:0,better:0,tied:0,worse:0},top3:{high:0,low:0,better:0,tied:0,worse:0}};
 let races=0,hiHeads=0,loHeads=0;
 for(const c of cases){
  if(c.hold){holds[c.hold]++;continue;}
  const h=c.high,l=c.low;
  races++;days.add(c.date);hiHeads+=h[0];loHeads+=l[0];
  for(const [event,col] of [['win',1],['top3',3]]){
   const m=metrics[event],sign=h[col]*l[0]-l[col]*h[0];
   m.high+=h[col]/h[0];m.low+=l[col]/l[0];m[sign>0?'better':sign===0?'tied':'worse']++;
  }
 }
 for(const m of Object.values(metrics)){
  m.high=races?m.high/races:null;m.low=races?m.low/races:null;
  m.delta=races?m.high-m.low:null;
 }
 return {total:cases.length,races,days:days.size,hiHeads,loHeads,holds,metrics,
  show:races>=10&&days.size>=3};
}
function signedFactorBandStudy(rows){
 const byRace=rows.map(row=>Array.from({length:10},(_,i)=>factorBandCase(row,i)));
 const indices=[0,2,3,4];
 const common=byRace.filter(r=>indices.every(i=>r[i].hold===null));
 return {total:rows.length,individual:Array.from({length:10},(_,i)=>factorBandSummary(byRace.map(r=>r[i]))),
  common:{races:common.length,days:new Set(common.map(r=>r[0].date)).size,
   factors:indices.map(i=>({index:i,summary:factorBandSummary(common.map(r=>r[i]))}))}};
}
// No finishing-order reconstruction: the signed grade/outcome receipts retain
// per-factor margins, not the observed joint finish counts. Bound the latter
// conservatively using only the two margins and the prestart group capacities.
function factorJointBounds(c,a,b,k){
 const lower=Math.max(0,a-c.left,b-c.right,a+b-k);
 const upper=Math.min(c.both,a,b,c.neither+a+b-k);
 if(lower>upper)return null;
 return {both:[lower,upper],one:[a+b-2*upper,a+b-2*lower],neither:[k-a-b+lower,k-a-b+upper]};
}
function factorJointCase(prestart,row,indices){
 const s=row.snapshot,p=prestart.get(factorIdentity(s))?.snapshot;
 if(!p||p.runnerCount!==s.runnerCount||p.horses.length!==s.runnerCount)return {hold:'invalid'};
 const checks=indices.map(i=>factorBandCase(row,i));
 if(checks.some(c=>c.hold==='invalid'))return {hold:'invalid'};
 if(checks.some(c=>c.hold==='ungraded'))return {hold:'ungraded'};
 const c={both:0,left:0,right:0,neither:0};
 for(const horse of p.horses){
  const grades=indices.map(i=>horse.slots[i]?.[0]);
  if(grades.some(g=>!['S','A','B','C'].includes(g)))return {hold:'ungraded'};
  const [a,b]=grades.map(g=>g==='S'||g==='A');
  c[a?(b?'both':'left'):(b?'right':'neither')]++;
 }
 const [a,b]=indices.map(i=>s.counts[i][0].map((v,j)=>v+s.counts[i][1][j]));
 if(a[0]!==c.both+c.left||b[0]!==c.both+c.right)return {hold:'invalid'};
 const win=factorJointBounds(c,a[1],b[1],1),top3=factorJointBounds(c,a[3],b[3],3);
 if(!win||!top3)return {hold:'invalid'};
 return {hold:null,date:s.date,counts:c,events:{win,top3}};
}
function factorJointSummary(cases){
 const holds={ungraded:0,invalid:0},heads={both:0,left:0,right:0,neither:0};
 const groups=['both','one','neither'],events=['win','top3'];
 const rates=Object.fromEntries(events.map(e=>[e,{exact:0,ranges:Object.fromEntries(groups.map(g=>[g,[0,0]]))}]));
 const days=new Set();let valid=0,compared=0;
 for(const r of cases){
  if(r.hold){holds[r.hold]++;continue;}
  valid++;
  const c=r.counts;for(const key of Object.keys(heads))heads[key]+=c[key];
  const size={both:c.both,one:c.left+c.right,neither:c.neither};
  // The three rates use identical races and equal race weight.
  if(groups.some(g=>size[g]===0))continue;
  compared++;days.add(r.date);
  for(const event of events){
   const v=r.events[event],m=rates[event];
   if(v.both[0]===v.both[1])m.exact++;
   for(const g of groups)for(let j=0;j<2;j++)m.ranges[g][j]+=v[g][j]/size[g];
  }
 }
 for(const event of events)for(const g of groups){
  const r=rates[event].ranges[g];rates[event].ranges[g]=compared?r.map(x=>x/compared):null;
 }
 const either=heads.both+heads.left+heads.right;
 return {total:cases.length,valid,holds,heads,compared,days:days.size,rates,overlap:either?heads.both/either:null,
  show:compared>=10&&days.size>=3};
}
function signedFactorJointStudy(prestart,rows){
 return [[0,1],[2,3],[3,4]].map(indices=>({indices,summary:factorJointSummary(rows.map(r=>factorJointCase(prestart,r,indices)))}));
}
function signedCalibrationStudy(checked){
 const pre=new Map(),rows=[],refs=[],contexts=new Map();let contextMissing=0,contextInvalid=0;
 for(const {item,verified:v} of checked){
  if(!v.pairVerified)continue;
  const id=factorIdentity(item.outcome.snapshot);
  if(pre.has(id))throw Error('研究成績重複');
  pre.set(id,item.prestart);rows.push(item.outcome);
  if(v.referenceStatus==='verified')refs.push({id,categories:v.categories});
  if(v.courseContextStatus==='verified')contexts.set(id,v.courseContext);
  else if(v.courseContextStatus==='invalid')contextInvalid++;
  else contextMissing++;
 }
 const trainingTargets=new Set(refs.filter(r=>r.categories[0]==='matched').map(r=>r.id));
 const recentTargets=new Set(refs.filter(r=>r.categories[1]==='matched').map(r=>r.id));
 const paceTargets=new Set(refs.filter(r=>r.categories[3]==='matched').map(r=>r.id));
 const courseTargets=new Set(refs.filter(r=>r.categories[2]==='matched').map(r=>r.id));
 const groundTargets=new Set(refs.filter(r=>r.categories[4]==='matched').map(r=>r.id));
 const groundKnown=[...contexts.values()].filter(c=>KNOWN_GOINGS.includes(c.going)).length;
 const common=COMMON_FACTOR_SCOPES.map(scope=>{
  // All selected factors must match, not merely one classification.
  const targets=new Set(refs.filter(r=>scope.indices.every(i=>r.categories[i]==='matched')).map(r=>r.id));
  return {key:scope.key,label:scope.label,all:commonFactorComparison(pre,rows,scope.indices),
   matched:commonFactorComparison(pre,rows,scope.indices,targets)};
 });
 return {pairs:rows.length,references:refs.length,common,bandStudy:signedFactorBandStudy(rows),jointStudy:signedFactorJointStudy(pre,rows),
  training:{all:trainingGradeStudy(pre,rows),matched:trainingGradeStudy(pre,rows,trainingTargets)},
  recent:{all:recentGradeStudy(pre,rows),matched:recentGradeStudy(pre,rows,recentTargets)},
  pace:{all:paceGradeStudy(pre,rows),matched:paceGradeStudy(pre,rows,paceTargets)},
  course:{verified:contexts.size,missing:contextMissing,invalid:contextInvalid,
   zone:courseDistanceGradeStudy(pre,rows,contexts,'zone'),
   exact:courseDistanceGradeStudy(pre,rows,contexts,'exact'),
   matchedZone:courseDistanceGradeStudy(pre,rows,contexts,'zone',courseTargets),
   matchedExact:courseDistanceGradeStudy(pre,rows,contexts,'exact',courseTargets)},
  ground:{known:groundKnown,unknown:contexts.size-groundKnown,all:groundGradeStudy(pre,rows,contexts),
   matched:groundGradeStudy(pre,rows,contexts,groundTargets)},
  factors:FACTOR_OUTCOME_FACTORS.map((_,i)=>{
  const targets=new Set(refs.filter(r=>r.categories[i]==='matched').map(r=>r.id));
  const different=refs.filter(r=>r.categories[i]==='different').length;
  return {matched:targets.size,different,held:rows.length-targets.size-different,
   calibration:factorCalibrationStudy(pre,rows,i,targets)};
 })};
}
function renderCommonFactorScope(title,s){
 const scope=el('details',undefined,'arc-failure-row');
 scope.append(el('summary',title+'｜共通比較 '+s.tested+'/'+s.complete+'R・'+s.days+'日'));
 scope.append(el('p','対象 '+s.total+'R／いずれかの項目が全頭評価なし '+s.gradeHold+'R。共通保留：時刻 '+s.timeHold+'R／同頭数の過去資料なし '+s.historyHold+'R／どれかの評価帯不足 '+s.supportHold+'R（うち照合遅れ '+s.lateHold+'R）。','muted'));
 if(s.show){
  scope.append(el('p','頭数基準の二乗誤差：1着 '+s.baseline.win.toFixed(3)+'／3着内 '+s.baseline.top3.toFixed(3)),
   el('p',s.sampleTargetMet?'件数目安到達・独立検証前':'長期検証の資料不足; 項目別の優劣は未確定。','muted'));
 }else scope.append(el('p','共通の誤差・区別力比較は10R・3日以上まで保留。','muted'));
 const delta=x=>(x>=0?'+':'')+x.toFixed(3);
 const dayText=x=>x.better+'日／同 '+x.tied+'日／悪 '+x.worse+'日';
 for(const f of s.factors){
  const item=el('details');
  item.append(el('summary',FACTOR_OUTCOME_NAMES[f.index]+'｜評価差 '+f.varied+'R'));
  item.append(el('p','評価帯不足 '+f.supportHold+'R（複数項目の重複あり）。','muted'));
  if(s.show)for(const [event,label] of [['win','1着'],['top3','3着内']]){
   const x=f.metrics[event];
   item.append(el('p',label+'：誤差 '+x.loss.toFixed(3)+'／頭数基準からの改善 '+delta(x.improvement)+'／評価順一致度 '+(100*x.order).toFixed(1)+'%'),
    el('p','日別：頭数基準より良 '+dayText(x.daysVsBase)+(f.index===0?'':'｜調教との差 '+delta(x.vsTraining)+'（良 '+dayText(x.daysVsTraining)+'）'),'muted'));
  }
  scope.append(item);
 }
 const paired=el('details');
 paired.append(el('summary','全項目ペア比較・開催日を外した安定性（'+s.pairs.filter(p=>p.ready).length+'/'+s.pairs.length+'組）'),
  el('p','同一Rの単独評価誤差の差（右−左、正なら左の誤差が小さい）。30R・5日以上、両項目が評価差20R以上で表示。各開催日を評価対象から1日ずつ除いて再集計した範囲であり、信頼区間・学習のやり直しではありません。馬別の項目組合せや配点は推定しません。','muted'));
 for(const p of s.pairs){
  const left=FACTOR_OUTCOME_NAMES[p.left],right=FACTOR_OUTCOME_NAMES[p.right];
  const item=el('details');
  item.append(el('summary',left+' vs '+right+'｜'+(p.ready?'比較可能':'資料不足')));
  if(p.ready)for(const [event,label] of [['win','1着'],['top3','3着内']]){
   const x=p.metrics[event];
   const stable=x.stability==='left'?left+'の誤差が小さい':x.stability==='right'?right+'の誤差が小さい':'差の方向は安定せず';
   item.append(el('p',label+'：R等重み '+delta(x.raceMean)+'／日等重み '+delta(x.dayMean)),
    el('p','1日除外範囲 '+delta(x.omittedMin)+' ～ '+delta(x.omittedMax)+'｜'+stable+'。日別：左 '+x.days.left+'日／同 '+x.days.tied+'日／右 '+x.days.right+'日。','muted'));
  }
  paired.append(item);
 }
 scope.append(paired);
 scope.append(el('p','一致度は同評価を0.5とした各Rの順位比較（無差別50%）。誤差は小さいほど良く、改善幅は正なら小さい誤差。同一グループ内だけで比較。異なる項目の重複効果は未測定。','muted'));
 return scope;
}
function renderRecentGradeScope(title,s){
 const scope=el('details',undefined,'arc-failure-row');
 scope.append(el('summary',title+'｜比較 '+s.tested+'/'+s.complete+'R・'+s.days+'日'));
 scope.append(el('p','評価差あり '+s.varied+'R。保留：時刻 '+s.timeHold+'R／過去同頭数なし '+s.historyHold+'R／評価帯の資料不足 '+s.supportHold+'R。うち照合遅れ '+s.lateHold+'R。','muted'));
 const rate=v=>(100*v).toFixed(1)+'%';
 if(s.show){
  for(const [label,event] of [['1着','win'],['3着内','top3']]){
   const [base,free,ordered]=s.metrics[event],delta=free-ordered;
   scope.append(el('p',label+'：頭数基準 '+base.toFixed(3)+'／自由4段階 '+free.toFixed(3)+'／順序制約 '+ordered.toFixed(3)),
    el('p','順序制約の改善幅 '+(delta>=0?'+':'')+delta.toFixed(3)+'／過去資料で評価順の逆転があった対象 '+s.inversions[event]+'R','muted'));
  }
  scope.append(el('p',s.sampleTargetMet?'件数目安到達・独立検証前':'長期検証の資料不足','muted'));
 }else scope.append(el('p','誤差比較は10R・3日以上まで保留。','muted'));
 const ranking=el('details');
 ranking.append(el('summary','評価順と実績の一致度（異なる評価帯の2頭比較）'));
 for(const [title,event] of [['1着','win'],['3着内','top3']]){
  const c=s.concordance[event];
  ranking.append(el('p',title+'：'+c.races+'R・'+c.days+'日／比較可能 '+c.pairs+'組｜'+
   (c.rate===null?'資料不足（10R・3日以上）':'上位評価が好成績 '+rate(c.rate)+'（無差別基準50%）'),'muted'));
 }
 ranking.append(el('p','同評価・両方成功・両方失敗の組は比較せず、各R等重み。的中率ではありません。','muted'));
 scope.append(ranking);
 const grade=el('details');
 grade.append(el('summary','S/A/B/C別の実績（頭数重み）'));
 for(const [i,b] of s.bands.entries()){
  grade.append(el('p',['S','A','B','C'][i]+'：'+b.heads+'頭・'+b.races+'R・'+b.days+'日｜'+
   (b.rates?'1着 '+rate(b.rates[0])+'／3着内 '+rate(b.rates[1]):'資料不足（30頭・10R・3日以上）'),'muted'));
 }
 scope.append(grade);return scope;
}
function renderTrainingGradeScope(title,s){
 const scope=el('details',undefined,'arc-failure-row');
 scope.append(el('summary',title+'｜比較 '+s.tested+'/'+s.complete+'R・'+s.days+'日'));
 scope.append(el('p','S/AまたはB/Cが同居する対象 '+s.split+'R／評価差あり '+s.varied+'R。保留：時刻 '+s.timeHold+'R／過去同頭数なし '+s.historyHold+'R／評価帯の資料不足 '+s.supportHold+'R。うち照合遅れ '+s.lateHold+'R。','muted'));
 if(s.show){
  for(const [label,event] of [['1着','win'],['3着内','top3']]){
   const [base,pooled,detailed]=s.metrics[event],delta=pooled-detailed;
   scope.append(el('p',label+'：頭数基準 '+base.toFixed(3)+'／2段階 '+pooled.toFixed(3)+'／4段階 '+detailed.toFixed(3)),
    el('p','4段階の改善幅（2段階比） '+(delta>=0?'+':'')+delta.toFixed(3),'muted'));
  }
  scope.append(el('p',s.sampleTargetMet?'件数目安到達・独立検証前':'長期検証の資料不足','muted'));
 }else scope.append(el('p','誤差比較は10R・3日以上まで保留。','muted'));
 const grade=el('details');
 grade.append(el('summary','評価帯別の再計算率と実績（頭数重み）'));
 const rate=x=>(100*x).toFixed(1)+'%';
 s.bands.forEach((b,i)=>{
  grade.append(el('p',['S','A','B','C'][i]+'：'+b.heads+'頭・'+b.races+'R・'+b.days+'日｜'+(b.rates?
   '1着 再計算 '+rate(b.rates[0])+'／実績 '+rate(b.rates[1])+'｜3着内 再計算 '+rate(b.rates[2])+'／実績 '+rate(b.rates[3]):
   '資料不足（30頭・10R・3日が必要）'),'muted'));
 });
 scope.append(grade);
 return scope;
}

function renderPaceGradeScope(title,s){
 const scope=el('details',undefined,'arc-failure-row');
 scope.append(el('summary',title+'｜比較 '+s.tested+'/'+s.complete+'R・'+s.days+'日'));
 scope.append(el('p','評価差あり '+s.varied+'R／保留：時刻 '+s.timeHold+'R／過去同頭数なし '+s.historyHold+'R／評価帯の資料不足 '+s.supportHold+'R。うち照合遅れ '+s.lateHold+'R。','muted'));
 if(s.show){
  for(const [label,event] of [['1着','win'],['3着内','top3']]){
   const [base,raw,fit]=s.metrics[event],delta=raw-fit;
   scope.append(el('p',label+'：頭数基準 '+base.toFixed(3)+'／評価帯別 '+raw.toFixed(3)+'／レース内整合 '+fit.toFixed(3)),
    el('p','レース内整合の改善幅（評価帯別比） '+(delta>=0?'+':'')+delta.toFixed(3),'muted'));
  }
  scope.append(el('p',s.sampleTargetMet?'件数目安到達・独立検証前':'長期検証の資料不足','muted'));
 }else scope.append(el('p','誤差比較は10R・3日以上まで保留。','muted'));
 const top=el('details');
 top.append(el('summary','最高評価帯の成績（全同点Rを除く）'));
 const rate=x=>(100*x).toFixed(1)+'%';
 if(s.highestBand){
  const b=s.highestBand;
  top.append(el('p','対象 '+s.varied+'R・'+s.contrastDays+'日／最高評価帯 平均 '+b.meanHeads.toFixed(1)+'頭','muted'),
   el('p','1着が最高評価帯内：実績 '+rate(b.win)+'／頭数基準 '+rate(b.baseline)),
   el('p','3着内に占める最高評価帯：実績 '+rate(b.top3Share)+'／頭数基準 '+rate(b.baseline)));
 }else top.append(el('p','評価差のある比較が10R・3日以上必要。','muted'));
 scope.append(top);return scope;
}

function renderCourseMetricRows(host,s,ground=false){
 if(!s.show){host.append(el('p','誤差比較は10R・3日以上まで保留。','muted'));return;}
 for(const [label,event] of [['1着','win'],['3着内','top3']]){
  const [base,global,conditional]=s.metrics[event],delta=global-conditional;
  host.append(el('p',label+'：頭数基準 '+base.toFixed(3)+(ground?'／同層・全馬場の評価帯 ':'／全条件の評価帯 ')+global.toFixed(3)+(ground?'／同馬場の評価帯 ':'／同条件の評価帯 ')+conditional.toFixed(3)),
   el('p',(ground?'馬場別の改善幅（同層・全馬場比） ':'条件別の改善幅（全条件比） ')+(delta>=0?'+':'')+delta.toFixed(3),'muted'));
 }
 host.append(el('p',s.sampleTargetMet?'件数目安到達・独立検証前':'長期検証の資料不足','muted'));
}
function renderCourseGradeScope(title,s,showGroups,ground=false){
 const scope=el('details',undefined,'arc-failure-row');
 scope.append(el('summary',title+'｜比較 '+s.tested+'/'+s.eligible+'R・'+s.days+'日'));
 scope.append(el('p','全頭評価 '+s.complete+'R／'+(ground?'事前馬場の署名確認なし ':'同時保存の条件なし ')+s.contextHold+'R。保留：時刻 '+s.timeHold+'R／過去同条件なし '+s.historyHold+'R／区分資料不足 '+s.supportHold+'R。うち照合遅れ '+s.lateHold+'R。','muted'));
 if(ground)scope.append(el('p','他馬場の比較資料不足 '+s.contrastHold+'R（保留）。','muted'));
 renderCourseMetricRows(scope,s,ground);
 if(showGroups&&s.groups.length){
  const groupList=el('details');
  groupList.append(el('summary','条件別の資料と誤差（'+s.groups.length+'条件）'));
  for(const g of s.groups){
   const group=el('details');
   group.append(el('summary',g.label+'｜比較 '+g.tested+'/'+g.eligible+'R・'+g.days+'日'));
   renderCourseMetricRows(group,g,ground);groupList.append(group);
  }
  scope.append(groupList);
 }
 return scope;
}

function renderFactorBandResult(s){
 const body=el('div',undefined,'arc-factor-band-result');
 body.append(el('p','比較 '+s.races+'/'+s.total+'R・'+s.days+'日｜S/A '+s.hiHeads+'頭・B/C '+s.loHeads+'頭','muted'));
 if(s.holds.ungraded||s.holds.single||s.holds.invalid)
  body.append(el('p','保留：全頭評価なし '+s.holds.ungraded+'R／片群のみ '+s.holds.single+'R／形式不整合 '+s.holds.invalid+'R','muted'));
 if(!s.show){
  body.append(el('p','割合の表示は10R・3日以上まで保留。','muted'));return body;
 }
 const fmt=v=>(100*v).toFixed(1)+'%',diff=v=>Math.abs(v)<0.0005?'0.0pt':(v>0?'+':'−')+(100*Math.abs(v)).toFixed(1)+'pt';
 for(const [key,label] of [['win','1着'],['top3','3着内']]){
  const m=s.metrics[key];
  body.append(el('p',label+'：S/A '+fmt(m.high)+' ／ B/C '+fmt(m.low)+'（差 '+diff(m.delta)+'）'),
   el('p','R別の率：S/A高 '+m.better+'R／同 '+m.tied+'R／B/C高 '+m.worse+'R','muted'));
 }
 return body;
}
function renderSignedFactorBandStudy(study){
 const section=el('details',undefined,'arc-failure-row');section.id='arcFactorBandStudy';
 section.append(el('summary','S/A評価とB/C評価の同一R比較'),
  el('p','署名確認済み '+study.total+'R。各Rの両群の1着・3着内の割合を各R等重みで平均します。全頭評価かつ両群が存在するRのみ。割合は実績の記述値で、将来の勝率・因果関係・最適配点ではありません。','muted'));
 const common=el('details');common.id='arcFactorBandCommon';
 common.append(el('summary','調教・コース距離・展開脚質・馬場｜共通 '+study.common.races+'/'+study.total+'R・'+study.common.days+'日'),
  el('p','4項目すべてで比較できる同じRのみ。各項目のS/A・B/Cの所属馬は異なる場合があります。','muted'));
 for(const f of study.common.factors){
  const item=el('details',undefined,'arc-factor-band-item');
  item.append(el('summary',FACTOR_OUTCOME_NAMES[f.index]),renderFactorBandResult(f.summary));common.append(item);
 }
 section.append(common);
 const individual=el('details');individual.id='arcFactorBandIndividual';
 individual.append(el('summary','10項目別・各項目の比較対象'),
  el('p','項目によって比較対象Rは異なります。まだ採点していない項目も未評価のまま表示します。','muted'));
 for(const [i,s] of study.individual.entries()){
  const item=el('details',undefined,'arc-factor-band-item');
  item.append(el('summary',FACTOR_OUTCOME_NAMES[i]+'｜比較 '+s.races+'/'+s.total+'R'),renderFactorBandResult(s));individual.append(item);
 }
 section.append(individual);return section;
}
function renderSignedFactorJointStudy(study){
 const section=el('details',undefined,'arc-failure-row');section.id='arcFactorJointStudy';
 section.append(el('summary','2項目のS/A評価の重なり・成績範囲'),
  el('p','署名確認済みの発走前評価と項目別の1着・3着内件数を使用。個別着順は保存されていないため、両項目の高評価馬の実績は件数から成立する保守的な範囲で表示します。範囲は信頼区間・将来の勝率ではありません。','muted'),
  el('p','S/A＝高評価、B/C＝その他。全頭評価済みのRのみ。重複割合は少なくとも片方がS/Aの馬のうち両方S/Aの割合。成績範囲は両方・片方・どちらもなしの3群が存在する同一Rを等重みで比較します。','muted'));
 const pct=v=>(100*v).toFixed(1)+'%';
 const range=v=>Math.abs(v[0]-v[1])<1e-12?pct(v[0]):
  (Math.floor(v[0]*1000+1e-9)/10).toFixed(1)+'%〜'+(Math.ceil(v[1]*1000-1e-9)/10).toFixed(1)+'%';
 for(const {indices,summary:s} of study){
  const item=el('details',undefined,'arc-factor-joint-item');
  item.append(el('summary',indices.map(i=>FACTOR_OUTCOME_NAMES[i]).join(' × ')+'｜全頭評価 '+s.valid+'/'+s.total+'R'),
   el('p','両方S/A '+s.heads.both+'頭／片方のみ '+(s.heads.left+s.heads.right)+'頭／両方B/C '+s.heads.neither+'頭'),
   el('p','内訳：左のみ '+s.heads.left+'頭／右のみ '+s.heads.right+'頭｜重複割合 '+(s.overlap===null?'未集計':pct(s.overlap)),'muted'),
   el('p','保留：全頭評価不足 '+s.holds.ungraded+'R／記録不整合 '+s.holds.invalid+'R','muted'),
   el('p','3群共通 '+s.compared+'/'+s.valid+'R・'+s.days+'日（群が空のR '+(s.valid-s.compared)+'R）','muted'));
  if(s.show){
   for(const [event,label] of [['win','1着'],['top3','3着内']]){
    const m=s.rates[event];
    item.append(el('p',label+'：両方 '+range(m.ranges.both)+'／片方 '+range(m.ranges.one)+'／両方B/C '+range(m.ranges.neither)),
     el('p','集計から件数が一意に定まるR '+m.exact+'/'+s.compared+'R。幅のある値を確定成績にしません。','muted'));
   }
  }else item.append(el('p','成績範囲は3群共通10R・3日以上まで保留。','muted'));
  section.append(item);
 }
 return section;
}
function renderSignedCalibration(checked){
 const host=$('signedCalibrationRows'),status=$('signedCalibrationStatus'),s=signedCalibrationStudy(checked);
 host.replaceChildren();
 status.textContent='元記録 署名確認 '+s.pairs+'/'+checked.length+'R／分類署名確認 '+s.references+'R。未確認の元記録 '+(checked.length-s.pairs)+'Rは集計外。公式確定前の研究です。';
 const common=el('details',undefined,'arc-failure-row');
 common.append(el('summary','評価項目間の同一R比較'));
 for(const group of s.common){
  const section=el('details');
  section.append(el('summary',group.label+'｜比較 '+group.all.tested+'R'),
   renderCommonFactorScope('署名確認済み全対象',group.all),
   renderCommonFactorScope('全対象項目のJRA候補一致（事後選択）',group.matched));
  common.append(section);
 }
 host.append(common,renderSignedFactorBandStudy(s.bandStudy));
 host.append(renderSignedFactorJointStudy(s.jointStudy));
 const training=el('details',undefined,'arc-failure-row');
 training.append(el('summary','調教評価の区別力（4段階と2段階）'),
  renderTrainingGradeScope('署名確認済み全対象',s.training.all),
  renderTrainingGradeScope('JRA候補の調教一致対象（事後選択・参考）',s.training.matched));
 host.append(training);
 const recent=el('details',undefined,'arc-failure-row');
 recent.append(el('summary','近走評価の順序・区別力検証'),
  renderRecentGradeScope('署名確認済み全対象',s.recent.all),
  renderRecentGradeScope('JRA候補の近走一致対象（事後選択・参考）',s.recent.matched));
 host.append(recent);
 const pace=el('details',undefined,'arc-failure-row');
 pace.append(el('summary','展開・脚質のレース内整合と最高評価帯'),
  renderPaceGradeScope('署名確認済み全対象',s.pace.all),
  renderPaceGradeScope('JRA候補の展開一致対象（事後選択・参考）',s.pace.matched));
 host.append(pace);
 const course=el('details',undefined,'arc-failure-row'),c=s.course;
 course.append(el('summary','コース・距離の同条件検証｜条件署名確認 '+c.verified+'R'),
  el('p','署名確認済み元記録内：条件未保存・読取保留 '+c.missing+'R／同時刻・馬番構成・署名不一致等 '+c.invalid+'R。（条件不明はこの比較に使わない）','muted'),
  renderCourseGradeScope('芝ダート・距離帯（全対象）',c.zone,true),
  renderCourseGradeScope('競馬場・距離・回り（全対象）',c.exact,true),
  renderCourseGradeScope('芝ダート・距離帯（JRA候補一致・事後選択）',c.matchedZone,false),
  renderCourseGradeScope('競馬場・距離・回り（JRA候補一致・事後選択）',c.matchedExact,false));
 host.append(course);
 const ground=el('details',undefined,'arc-failure-row'),g=s.ground;
 ground.append(el('summary','馬場の同条件検証｜事前馬場確認 '+g.known+'R'),
  el('p','同時保存の条件署名確認済みのうち馬場未確認 '+g.unknown+'R。事後の馬場は補完しません。','muted'),
  renderCourseGradeScope('芝ダート・距離帯・頭数・事前馬場（全対象）',g.all,true,true),
  renderCourseGradeScope('同条件（JRA候補の馬場一致・事後選択）',g.matched,false,true));
 host.append(ground);
 for(let i=0;i<s.factors.length;i++){
  const {matched,different,held,calibration:f}=s.factors[i],part=el('details',undefined,'arc-failure-row');
  part.append(el('summary',FACTOR_OUTCOME_NAMES[i]+'｜一致対象 '+matched+'R｜比較 '+f.tested+'R'));
  part.append(el('p','差異 '+different+'R／未評価・分類なし・分類署名未確認 '+held+'R（署名確認済み元記録内）。','muted'),
   el('p','後日比較 '+f.tested+'R・'+f.days+'日／評価差 '+f.varied+'R。比較保留 '+(matched-f.tested)+'R。','muted'));
  if(f.show){
   const delta=f.baseline-f.loss;
   part.append(el('p','頭数基準 '+f.baseline.toFixed(3)+'／研究評価 '+f.loss.toFixed(3)+'／改善幅 '+(delta>=0?'+':'')+delta.toFixed(3)));
  }else part.append(el('p','誤差比較は10R・3日以上まで保留。','muted'));
  host.append(part);
 }
}
if(typeof window!=='undefined'){
 window.addEventListener('storage',refreshDrawCalibration);
 window.addEventListener('focus',refreshDrawCalibration);
 window.addEventListener('pageshow',refreshDrawCalibration);
}
$('drawCalibrationVerify').onclick=async()=>{
 const btn=$('drawCalibrationVerify'),status=$('drawCalibrationStatus'),host=$('drawCalibrationRows');
 if(btn.disabled)return;
 btn.disabled=true;host.replaceChildren();drawCalibrationSource=null;
 try{
  const source=drawCalibrationSourceKey(),locks=drawLockIndex(),outcomes=drawOutcomeIndex(locks);
  const records=[...outcomes].map(([id,outcome])=>({prestart:locks.get(id),outcome}));
  if(!records.length){status.textContent='端末内に照合済みの枠・斤量研究記録がありません。追加照会なし。';return;}
  status.textContent='研究署名と過去日の成績を確認中（追加取得なし）。';
  const result=await fetch('/api/owner-draw-weight-calibration',{method:'POST',credentials:'same-origin',cache:'no-store',
   headers:{'X-Keiba-Request':'private','Content-Type':'application/json','Accept':'application/json'},body:JSON.stringify({records})});
  if(!result.ok)throw Error('枠斤量の検証保留');
  const report=checkedDrawCalibration(await result.json(),records.length);
  if(source!==drawCalibrationSourceKey())throw Error('保存記録が変わりました');
  renderDrawCalibration(report);drawCalibrationSource=source;
 }catch(_){host.replaceChildren();status.textContent='枠・斤量の時系列検証を保留しました。既存記録は変更しません。';}
 finally{btn.disabled=false;}
};

$('factorJointDaySave').onclick=saveJointDayArchive;
$('factorJointArchiveVerify').onclick=verifyJointDayArchive;
window.addEventListener('storage',event=>{if(event.key===JOINT_DAY_KEY||event.key===null)refreshJointDayArchive();});
$('factorContributionArchiveVerify').onclick=async()=>{
 const btn=$('factorContributionArchiveVerify'),status=$('factorContributionArchiveStatus'),host=$('factorContributionArchiveRows');
 if(btn.disabled)return;
 const seq=++contributionArchiveRequest;
 btn.disabled=true;host.replaceChildren();status.textContent='保存集計の署名を確認中…';
 try{
  const {raw,records}=contributionArchiveLocal();
  if(!records.length)throw Error('未保存');
  const response=await fetch('/api/owner-factor-contribution-archive-verify',{
   method:'POST',cache:'no-store',credentials:'same-origin',
   headers:{'X-Keiba-Request':'private','Content-Type':'application/json','Accept':'application/json'},
   body:JSON.stringify({records})
  });
  if(!response.ok)throw Error('署名未確認');
  const report=await response.json();
  if(seq!==contributionArchiveRequest)return;
  if(localStorage.getItem(FACTOR_CONTRIBUTION_ARCHIVE_KEY)!==raw)throw Error('集計変更');
  renderVerifiedContributionArchive(report,records);
 }catch(_){if(seq===contributionArchiveRequest){host.replaceChildren();status.textContent='署名確認を保留。既存記録は変更・削除していません。';}}
 finally{if(seq===contributionArchiveRequest)btn.disabled=false;}
};
if(typeof window!=='undefined')window.addEventListener('storage',e=>{
 if(e.key===FACTOR_CONTRIBUTION_ARCHIVE_KEY||e.key===null)renderContributionArchiveLocal();
});
$('signedCalibrationVerify').onclick=async()=>{
 const btn=$('signedCalibrationVerify'),status=$('signedCalibrationStatus'),host=$('signedCalibrationRows');
 if(btn.disabled)return;
 btn.disabled=true;host.replaceChildren();signedCalibrationSource=null;
 try{
  const source=signedCalibrationSourceKey(),records=signedCalibrationRecords(),checked=[];
  if(!records.length){status.textContent='端末内に照合済み研究記録がありません。追加照会なし。';return;}
  for(let i=0;i<records.length;i+=12){
   status.textContent='研究署名を確認中 '+i+'/'+records.length+'R（追加取得なし）。';
   const batch=records.slice(i,i+12);
   const response=await fetch('/api/owner-verify-jra-factor-study',{method:'POST',credentials:'same-origin',cache:'no-store',
    headers:{'X-Keiba-Request':'private','Content-Type':'application/json','Accept':'application/json'},body:JSON.stringify({records:batch})});
   if(!response.ok)throw Error('研究署名確認保留');
   checked.push(...checkedCalibrationBatch(await response.json(),batch));
   if(source!==signedCalibrationSourceKey())throw Error('保存記録が変わりました');
  }
  renderSignedCalibration(checked);signedCalibrationSource=source;
 }catch(_){host.replaceChildren();status.textContent='研究署名の確認を保留しました。既存記録は変更しません。';}
 finally{btn.disabled=false;}
};

$('integratedJraFactorLink').onclick=()=>{
 let target=$('jraResultCandidatePanel');
 for(let n=target;n;n=n.parentElement)if(n.tagName==='DETAILS')n.open=true;
};
function jraResultUrlIdentity(url){
 const m=/^https:\/\/(?:www\.jra\.go\.jp|jra\.jp|app\.jra\.jp|sp\.jra\.jp)\/JRADB\/accessS\.html\?CNAME=(?:pw01sde|sw01sde)(?:01|10)(0[1-9]|10)(20\d{2})(?:0[1-9]|1[0-2])(?:0[1-9]|1[0-2])(0[1-9]|1[0-2])(20\d{6})(?:\/|%2[fF])[0-9A-Fa-f]{2}$/.exec(url);
 if(!m||m[2]!==m[4].slice(0,4))return null;
 const date=m[4].slice(0,4)+'-'+m[4].slice(4,6)+'-'+m[4].slice(6,8);
 if(!validDay(date))return null;
 const tracks=['札幌','函館','福島','新潟','東京','中山','中京','京都','阪神','小倉'];
 return {date,track:tracks[Number(m[1])-1],race:Number(m[3])};
}
$('jraResultUseUrl').onclick=()=>{
 clearJraCandidate();
 const identity=jraResultUrlIdentity($('jraResultUrl').value.trim());
 if(!identity){
  $('jraResultStatus').textContent='JRA公式結果ページのURL形式を確認してください。照会はしていません。';
  return;
 }
 if(identity.date!==$('day').value){
  $('jraResultStatus').textContent='URLの開催日 '+identity.date+' と選択日が異なります。開催日を確認してください。照会はしていません。';
  return;
 }
 $('jraResultTrack').value=identity.track;
 $('jraResultRace').value=String(identity.race);
 $('jraResultStatus').textContent=identity.track+identity.race+'Rを設定しました。結果はまだ照会していません。';
};
function validateJraCandidate(obj,day,track,race){
 if(!obj||obj.version!==JRA_PROBE_VERSION||
    obj.date!==day||obj.track!==track||obj.race!==race||
    obj.sourceHostAllowlisted!==true||
    obj.visibleRaceIdentityMatched!==true||
    obj.payoutLayoutParsed!==true||obj.podiumChecked!==true||
    obj.payoutMatchesDisplayedPodium!==true||
    obj.officialJraVerified!==false||
    obj.sourceAuthenticityAttested!==false||
    obj.finalityVerified!==false||obj.refundsVerified!==false||
    obj.settlementReady!==false||obj.officialRoiPercent!==null||
    obj.actualPurchase!==false||obj.researchOnly!==true||
    obj.changesExistingReceipts!==false||
    obj.changesExistingRoi!==false||obj.sourceReadCount!==1||
    !Array.isArray(obj.trifectaCandidates)||
    !Array.isArray(obj.trioCandidates)||
    obj.trifectaCandidates.length<1||obj.trifectaCandidates.length>18||
    obj.trioCandidates.length<1||obj.trioCandidates.length>18||
    !['single_third_place','third_place_dead_heat',
      'first_place_dead_heat','second_place_dead_heat'].includes(obj.podiumShape)||
    obj.matchingTrifectaCount!==obj.trifectaCandidates.length||
    obj.matchingTrioCount!==obj.trioCandidates.length)
   throw Error('Unverified result candidate');
 for(const [kind,rows] of [
  ['3連単',obj.trifectaCandidates],['3連複',obj.trioCandidates]]){
  const seen=new Set();
  for(const row of rows){
   if(!row||Object.keys(row).sort().join(',')!=='payoutYen,ticket'||
      !Array.isArray(row.ticket)||row.ticket.length!==3||
      row.ticket.some(n=>!Number.isInteger(n)||n<1||n>18)||
      new Set(row.ticket).size!==3||
      !Number.isInteger(row.payoutYen)||row.payoutYen<100||
      row.payoutYen>1000000000)
    throw Error('Malformed result candidate');
   const normalized=kind==='3連複'
    ?[...row.ticket].sort((a,b)=>a-b):row.ticket;
   if(kind==='3連複'&&row.ticket.join(',')!==normalized.join(','))
    throw Error('Noncanonical trio');
   const key=normalized.join('-');
   if(seen.has(key))throw Error('Repeated result candidate');
   seen.add(key);
  }
 }
 // A displayed podium must imply the same unordered three-horse
 // combinations as the exact 3連単 rows. Independent browser check
 // rejects a forged payout even if the server claims podiumChecked=true.
 const derived=new Set(obj.trifectaCandidates.map(row=>
  row.ticket.slice().sort((a,b)=>a-b).join('-')));
 const reported=new Set(obj.trioCandidates.map(row=>row.ticket.join('-')));
 if(derived.size!==reported.size||derived.size!==obj.trioCandidates.length||
    [...derived].some(key=>!reported.has(key))||
    (obj.podiumShape==='single_third_place'&&obj.trifectaCandidates.length!==1)||
    (obj.podiumShape!=='single_third_place'&&obj.trifectaCandidates.length<2))
  throw Error('Result podium and payout candidate mismatch');
 return obj;
}
// Only the server can confirm an HMAC signed *prestart* receipt.
// Never compare browser-edited picks to public result candidates as an
// apparent hit. This does not certify a JRA result or add virtual returns.
function localResearch79(day){
 const raw=localStorage.getItem('keiba-nine-owner-research6-draft-receipts-v1');
 if(raw&&raw.length>2200000)throw Error('Research79 storage size');
 const all=JSON.parse(raw||'[]');
 if(!Array.isArray(all)||all.length>360)throw Error('Research79 storage shape');
 return all.filter(x=>x?.snapshot?.date===day.replaceAll('-',''));
}
const autoReviewedDays=new Set();
const researchDaySummaries=new Map();
function researchDayKey(day,records){
 return day+'|'+records.map(row=>row.signature).sort().join('|');
}
async function showResearch79Index(day){
 const seq=request;
 const box=$('research79Index');
 try{
  const records=localResearch79(day);
  if(!records.length)return;
  if(records.length>36)throw Error('Too many daily receipts');
  const tracks=new Map();
  for(const {snapshot:{track,race}} of records){
   if(!JRA_TRACKS.has(track)||!Number.isInteger(race)||race<1||race>12)
    throw Error('Invalid research race');
   if(!tracks.has(track))tracks.set(track,new Set());
   if(tracks.get(track).has(race))throw Error('Duplicate research race');
   tracks.get(track).add(race);
  }
  const section=el('section');
  const notice=el('p','保存時の署名を確認中…');
  section.append(el('h2','この端末の79点研究記録候補（'+records.length+'R）'),notice);
  for(const [track,races] of tracks){
   const group=el('p');
   group.append(el('strong',track+' '));
   for(const race of [...races].sort((a,b)=>a-b)){
    const link=el('a',race+'R');
    link.href='?date='+day+'&mode=research79&track='+encodeURIComponent(track)+'&race='+race;
    group.append(link,el('span',' '));
   }
   group.className='research-race-links';
   section.append(group);
  }
  box.append(section);
  try{
   await verifyResearch79Batch(day.replaceAll('-',''),records);
   if(seq!==request||$('day').value!==day)return;
   const points=records.reduce((sum,row)=>sum+row.snapshot.points,0);
   notice.textContent='発走前の署名を確認：'+records.length+'R・'+points+
    '点（1点100円で'+yen(points*100)+'）。レースを選んで結果を照合できます。';
   const button=el('button','保存済み全Rをまとめて参考照合');
   button.type='button';
   const result=el('div');
   section.append(button,result);
   button.onclick=()=>reviewResearch79Day(day,records,seq,button,result);
   const key=researchDayKey(day,records);
   const previous=researchDaySummaries.get(key);
   if(previous){
    renderResearchDaySummary(result,previous);
    notice.textContent+=' この画面内で確認済みの参考照合を再表示しました。';
   }
   // Once per selected day per open page, after the entire day has elapsed.
   // No polling, no paid reads, no storage mutation. Same-day reviews
   // automatically run only after all saved scheduled starts + 30 minutes.
   const latest=Math.max(...records.map(row=>Date.parse(row.snapshot.scheduledOffAt)));
   const today=new Date().toLocaleDateString('sv-SE',{timeZone:'Asia/Tokyo'});
   const age=(Date.parse(today+'T12:00:00Z')-Date.parse(day+'T12:00:00Z'))/86400000;
   if(document.visibilityState!=='hidden'&&Number.isFinite(latest)&&
      age>=0&&age<=7&&Date.now()>=latest+1800000&&!previous&&!autoReviewedDays.has(day)){
    autoReviewedDays.add(day);
    notice.textContent+=' 保存済み全Rの参考照合を自動開始します。';
    await reviewResearch79Day(day,records,seq,button,result);
   }

  }catch(_){notice.textContent='保存時の署名は未確認です。仮想収支には算入していません。';}
 }catch(_){box.append(el('p','この端末の79点研究記録の一覧を読み取れませんでした。'));}
}
async function verifyResearch79Batch(compact,chosen){
 if(chosen.some(row=>!Number.isInteger(row.snapshot.points)||row.snapshot.points<1||
    row.snapshot.points>40||row.snapshot.amountYen!==row.snapshot.points*100))
  throw Error('Invalid research79 points');
 const body=JSON.stringify({date:compact,receipts:chosen});
 if(new TextEncoder().encode(body).length>250000)throw Error('Research79 batch too large');
 const res=await fetch('/api/owner-research6-draft-verify',{
  method:'POST',cache:'no-store',credentials:'same-origin',
  headers:{'X-Keiba-Request':'private','Content-Type':'application/json','Accept':'application/json'},
  body
 });
 if(!res.ok)throw Error('Research79 verification failed');
 const v=await res.json();
 if(!v||v.version!=='owner-research6-draft-verify-1'||v.serverSigned!==true||
    v.recordCount!==chosen.length||v.researchOnly!==true||v.privateOwnerOnly!==true||
    v.officialJraVerified!==false||v.independentJraScheduleVerified!==false||
    v.formalPredictionReady!==false||v.resultComparisonReady!==false||
    v.bettingReady!==false||v.actualPurchase!==false||v.autoPurchase!==false)
  throw Error('Contradictory research79 verification');
}
async function matchJraCandidateToResearch79(report,day,track,race,seq){
 const compact=day.replaceAll('-','');
 const chosen=localResearch79(day).filter(x=>x.snapshot.track===track&&x.snapshot.race===race);
 if(!chosen.length)return {kind:'no_receipt',text:'この端末に選択Rの79点固定予想はありません。結果候補だけ表示しています。'};
 if(chosen.length!==1)throw Error('Duplicate research79 receipt');
 const entry=chosen[0];
 const picks=research79Picks(entry);
 await verifyResearch79Batch(compact,chosen);
 if(seq!==jraCandidateRequest)return null;
 return compareResearch79Candidate(report,entry.snapshot,picks);
}
function research79Picks(entry){
 const p=entry.snapshot;
 if(typeof entry.signature!=='string'||!/^[a-f0-9]{64}$/.test(entry.signature)||
    p.version!=='owner-research6-draft-receipt-1'||
    p.sourceKind!=='prestart-unverified-research6-79-draft'||
    p.policyVersion!=='research-6'||p.researchWeight!==79||
    p.remainingUnassessedWeight!==21||p.researchOnly!==true||
    p.officialJraVerified!==false||p.predictionReady!==false||p.actualPurchase!==false||
    !Number.isInteger(p.points)||p.points<1||p.points>40||
    p.amountYen!==p.points*100||!Array.isArray(p.tickets)||p.tickets.length!==p.points||
    p.tickets.some(t=>!Array.isArray(t)||t.length!==3||new Set(t).size!==3||
     t.some(n=>!Number.isInteger(n)||n<1||n>18))||
    !Number.isFinite(Date.parse(p.capturedAt))||!Number.isFinite(Date.parse(p.scheduledOffAt))||
    Date.parse(p.capturedAt)>=Date.parse(p.scheduledOffAt)||Date.now()<Date.parse(p.scheduledOffAt))
  throw Error('Invalid or not yet off research79 receipt');
 const picks=new Set(p.tickets.map(t=>t.join('-')));
 if(picks.size!==p.points)throw Error('Duplicate research79 tickets');
 return picks;
}
const RESULT_TIME_PENDING='JRA発走時刻表示より前の署名を確認できず、参考照合を保留しました。';
function signedBeforeJraPost(report,signedAt){
 const time=report.displayedPostTime;
 if(typeof time!=='string'||!/^(?:[01][0-9]|2[0-3]):[0-5][0-9]$/.test(time))return false;
 const signed=Date.parse(signedAt),off=Date.parse(report.date+'T'+time+':00+09:00');
 return signed<off&&off<Date.now();
}
function compareResearch79Candidate(report,p,picks){
 if(!signedBeforeJraPost(report,p.capturedAt))
  return {kind:'timing_pending',text:RESULT_TIME_PENDING};
 const matched=report.trifectaCandidates.filter(x=>picks.has(x.ticket.join('-')));
 const stakeYen=p.points*100,candidateReturnedYen=matched.reduce((sum,row)=>sum+row.payoutYen,0);
 if(!Number.isSafeInteger(candidateReturnedYen)||candidateReturnedYen<0||
    candidateReturnedYen>18000000000)throw Error('Unsafe arithmetic');
 return {kind:'matched',source:'この端末の固定79点研究予想',points:p.points,matched,
  candidateCount:report.trifectaCandidates.length,stakeYen,candidateReturnedYen,
  candidateDifferenceYen:candidateReturnedYen-stakeYen};
}
function renderResearchDaySummary(holder,summary){
 const {checked,total,hits,stake,returned,rows,totalStake}=summary;
 holder.replaceChildren(el('p','未確定の参考照合：'+checked+'/'+total+'R、候補一致 '+hits+'R、保留 '+(total-checked)+'R。','pending'),
    el('p',checked?'確認できた候補のみ：仮想投資 '+yen(stake)+'／候補払戻 '+yen(returned)+'（返還0円と仮定）。':'比較できた結果候補はありません。','muted'),
    el('p','公式確定・返還未認証。公式回収率・実購入・保存記録には反映しません。','muted'),
    table(['レース','状態','参考投資','候補払戻'],rows),
    el('p','固定済み全Rの仮想投資 '+yen(totalStake)+'／照合保留分 '+yen(totalStake-stake)+'。保留分は候補集計に含めません。','muted'));
}
function confirmedRefundNumbers(report,day,track,race){
 const numbers=report.displayedRefundHorseNumbers, nonstarters=report.nonstarterNumberCandidates;
 if(report.date!==day||report.track!==track||report.race!==race||
    report.officialJraVerified!==false||report.settlementReady!==false||
    !Array.isArray(numbers)||numbers.length<1||numbers.length>18||
    !Array.isArray(nonstarters)||numbers.length!==nonstarters.length||
    new Set(numbers).size!==numbers.length||
    !numbers.every(n=>Number.isInteger(n)&&n>=1&&n<=18&&nonstarters.includes(n)))return [];
 return numbers;
}
async function reviewResearch79Day(day,records,seq,button,holder){
 const active=()=>seq===request&&$('day').value===day;
 if(!active()||button.disabled)return;
 button.disabled=true;
 holder.replaceChildren(el('p','保存済み予想を確認し、JRA結果リンクをまとめて探索中…','muted'));
 const headers={'X-Keiba-Request':'private','Accept':'application/json'};
 try{
  const eligible=[],future=[];
  for(const entry of records){
   const p=entry.snapshot;
   if(Date.parse(p.scheduledOffAt)>Date.now()){
    future.push([p.track+p.race+'R','発走予定・保留','—','—']);
    continue;
   }
   eligible.push({entry,picks:research79Picks(entry)});
  }
  if(!eligible.length){
   holder.replaceChildren(el('p','発走予定時刻を過ぎた固定予想はありません。'));
   return;
  }
  // The index's entire receipt batch was already server-verified.
  // Reverify immediately before the explicit review action.
  await verifyResearch79Batch(day.replaceAll('-',''),records);
  if(!active())return;
  const races=eligible.map(({entry:{snapshot:p}})=>({track:p.track,race:p.race}));
  const res=await fetch('/api/jra/day-result-links',{
   method:'POST',cache:'no-store',credentials:'same-origin',
   headers:{...headers,'Content-Type':'application/json'},body:JSON.stringify({date:day,races})
  });
  if(!res.ok)throw Error('Result links unavailable');
  const report=await res.json();
  if(!active())return;
  if(!report||report.version!=='owner-jra-day-result-links-1'||report.date!==day||
     report.raceCount!==races.length||!Array.isArray(report.races)||report.races.length!==races.length||
     report.officialJraVerified!==false||report.settlementReady!==false||report.officialRoiPercent!==null||
     report.researchOnly!==true||report.newJrdbRequests!==0||report.changesExistingReceipts!==false||
     !Number.isInteger(report.indexReadCount)||report.indexReadCount<0||report.indexReadCount>8)
   throw Error('Invalid result index');
  const links=new Map();
  for(const row of report.races){
   const key=row?.track+'|'+row?.race;
   if(links.has(key)||!races.some(p=>p.track===row?.track&&p.race===row?.race))
    throw Error('Result link identity mismatch');
   if(row.status==='pending'&&row.officialResultUrl===null){links.set(key,null);continue;}
   if(row.status!=='link_found'||typeof row.officialResultUrl!=='string')
    throw Error('Invalid result link');
   const id=jraResultUrlIdentity(row.officialResultUrl);
   if(!id||id.date!==day||id.track!==row.track||id.race!==row.race)
    throw Error('Result link mismatch');
   links.set(key,row.officialResultUrl);
  }
  const found=[...links.values()].filter(Boolean).length;
  if(report.linksFound!==found||report.pendingRaces!==races.length-found)
   throw Error('Result link count mismatch');
  const rows=[];
  let checked=0,hits=0,stake=0,returned=0;
  let sourceDenied=report.officialSourceAccess==='denied';
  // Sequential, bounded to the signed daily set, no retry or paid API.
  for(const {entry,picks} of eligible){
   if(!active())return;
   const p=entry.snapshot,label=p.track+p.race+'R',url=links.get(p.track+'|'+p.race);
   holder.replaceChildren(el('p','参考照合中 '+(rows.length+1)+'/'+eligible.length+'R（未確定）','muted'));
   if(rows.length)holder.append(table(['レース','状態','参考投資','候補払戻'],rows));
   if(sourceDenied){rows.push([label,'JRA取得拒否・結果待ち','—','—']);continue;}
   if(!url){rows.push([label,'結果リンク未確認','—','—']);continue;}
   try{
    const {response,pair}=await fetchJraFactorCandidate(day,p.track,p.race,url,headers);
    if(!active())return;
    if(!response.ok){
     const deferred=[409,503].includes(response.status)?await response.json():null;
     if(!active())return;
     if(response.status===503&&deferred?.code==='official_source_access_denied'){
      recordFactorJraHold(day,p.track,p.race,'JRA取得拒否');
      sourceDenied=true;
      rows.push([label,'JRA取得拒否・結果待ち','—','—']);
      continue;
     }
     let status='結果確認待ち';
     if(deferred?.code==='refund_review_required'){
      status='返還確認待ち';
      const numbers=deferred.nonstarterNumberCandidates;
      if(deferred.date===day&&deferred.track===p.track&&deferred.race===p.race&&
         deferred.officialJraVerified===false&&deferred.settlementReady===false&&
         Array.isArray(numbers)&&numbers.length>0&&numbers.length<=18&&
         new Set(numbers).size===numbers.length&&numbers.every(n=>Number.isInteger(n)&&n>=1&&n<=18)){
       if(signedBeforeJraPost(deferred,p.capturedAt)){
        const affected=p.tickets.filter(ticket=>ticket.some(n=>numbers.includes(n))).length;
        const refund=confirmedRefundNumbers(deferred,day,p.track,p.race);
        status+=refund.length?'（JRA返還馬番 '+refund.join('・')+'／参考返還 '+yen(affected*100)+'）':
         '（取消・除外馬番 '+numbers.join('・')+' を含む '+affected+'点／'+yen(affected*100)+'相当）';
       }else status=RESULT_TIME_PENDING;
      }
     }
     recordFactorJraHold(day,p.track,p.race,status.startsWith('返還確認待ち')?'取消・除外・返還確認待ち':'JRA結果候補確認待ち');
     rows.push([label,status,'—','—']);
     continue;
    }
    const candidate=validateJraCandidate(await response.json(),day,p.track,p.race);
    if(!active())return;
    recordFactorJraReference(candidate,pair);
    const compared=compareResearch79Candidate(candidate,p,picks);
    if(compared.kind==='timing_pending'){rows.push([label,compared.text,'—','—']);continue;}
    checked++;hits+=Number(compared.matched.length>0);
    stake+=compared.stakeYen;returned+=compared.candidateReturnedYen;
    rows.push([label,compared.matched.length?'候補一致':'候補不一致',yen(compared.stakeYen),yen(compared.candidateReturnedYen)]);
   }catch(_){if(active())recordFactorJraHold(day,p.track,p.race,'JRA結果候補確認待ち');rows.push([label,'結果確認待ち','—','—']);}
  }
  if(!active())return;
  const totalStake=records.reduce((sum,row)=>sum+row.snapshot.points*100,0);
  const summary={checked,total:records.length,hits,stake,returned,totalStake,rows:[...rows,...future]};
  // Reuse only in-memory observations for exactly the same verified signatures.
  // Bound retention and never persist or certify results.
  if(researchDaySummaries.size>=8&&!researchDaySummaries.has(researchDayKey(day,records)))
   researchDaySummaries.delete(researchDaySummaries.keys().next().value);
  researchDaySummaries.set(researchDayKey(day,records),summary);
  renderResearchDaySummary(holder,summary);
 }catch(_){
  if(active())holder.replaceChildren(el('p','全Rの参考照合を安全に実行できませんでした。予想・収支は無変更です。','muted'));
 }finally{if(active())button.disabled=false;}
}
async function verifiedJraDraft(day,track,race,seq){
 const label=track+'|'+race;
 const {receipts,source}=await signedForPreliminary(day,label);
 if(seq!==jraCandidateRequest)return null;
 const expected=expectedPreliminaryRaces(receipts,day);
 if(!expected.has(label))
  return {kind:'no_receipt',text:'このレースの署名付き発走前3連単は未登録です。結果候補だけ表示しています。'};
 const chosen=receipts.filter(x=>x.snapshot.track===track&&x.snapshot.race===race);
 if(chosen.length!==1)throw Error('Race receipt mismatch');
 const res=await fetch('/api/owner-100yen-verify-receipts',{
  method:'POST',cache:'no-store',credentials:'same-origin',
  headers:{'X-Keiba-Request':'private','Content-Type':'application/json',
           'Accept':'application/json'},
  body:JSON.stringify({date:day,receipts:chosen})
 });
 if(!res.ok)throw Error('Signed receipt verification unavailable');
 const result=await res.json();
 if(seq!==jraCandidateRequest)return null;
 const review=result?.review;
 const raceRow=review?.races?.[0];
 if(result.available!==true||result.serverSigned!==true||
    result.captureAuditVerified!==false||
    result.officialScheduleVerified!==false||
    result.officialFeedConnected!==false||
    review?.actualPurchase!==false||review?.unitYen!==100||
    review?.reviewedRaces!==0||review?.pendingRaces!==1||
    review?.roiPercent!==null||review?.totalInvestedYen!==0||
    review?.totalReturnedYen!==0||
    !Array.isArray(review?.races)||review.races.length!==1||
    raceRow?.date!==day||raceRow?.track!==track||raceRow?.race!==race||
    raceRow?.status!=='pending'||raceRow?.trioPoints!==0||
    raceRow?.trifectaPoints!==expected.get(label))
  throw Error('Unsigned or contradictory receipt review');
 const picks=new Set(chosen[0].snapshot.trifectaTickets.map(x=>x.join('-')));
 if(picks.size!==raceRow.trifectaPoints)throw Error('Ticket count mismatch');
 return {kind:'verified',source,picks,lockedAt:chosen[0].snapshot.lockedAt};
}
async function matchJraCandidateToLockedDraft(report,day,track,race,seq){
 const saved=await verifiedJraDraft(day,track,race,seq);
 if(!saved||saved.kind!=='verified')return saved;
 if(!signedBeforeJraPost(report,saved.lockedAt))
  return {kind:'timing_pending',text:RESULT_TIME_PENDING};
 const {source,picks}=saved;
 const matched=report.trifectaCandidates.filter(x=>picks.has(x.ticket.join('-')));
 // Scenario only: a valid prestart HMAC receipt and a non-final,
 // unverified *single-page* JRA payout candidate. Assume no refunds.
 // Never promote this arithmetic to officially settled 100円 ROI.
 const stakeYen=picks.size*100;
 const candidateReturnedYen=matched.reduce((sum,row)=>sum+row.payoutYen,0);
 const candidateDifferenceYen=candidateReturnedYen-stakeYen;
 if(!Number.isSafeInteger(stakeYen)||stakeYen<100||stakeYen>4800||
    !Number.isSafeInteger(candidateReturnedYen)||
    candidateReturnedYen<0||candidateReturnedYen>18000000000||
    !Number.isSafeInteger(candidateDifferenceYen))
  throw Error('Unsafe unverified candidate arithmetic');
 return {kind:'matched',source,points:picks.size,matched,
  candidateCount:report.trifectaCandidates.length,
  stakeYen,candidateReturnedYen,candidateDifferenceYen};
}
// In-flight response belongs to the old selection. Reset on every change,
 // including typing a replacement URL before the first request completes.
 for(const id of ['jraResultMode','jraResultTrack','jraResultRace','jraResultUrl']){
  $(id).onchange=clearJraCandidate;
  $(id).oninput=clearJraCandidate;
 }
 $('jraResultCheck').onclick=async()=>{
 if($('jraResultCheck').disabled)return;
 const seq=++jraCandidateRequest,day=$('day').value,
  track=$('jraResultTrack').value,
  race=Number($('jraResultRace').value),
  url=$('jraResultUrl').value.trim(),mode=$('jraResultMode').value||'legacy',
  button=$('jraResultCheck');
 $('jraResultCandidates').replaceChildren();
 const today=new Date().toLocaleDateString('sv-SE',{timeZone:'Asia/Tokyo'});
 if(!['legacy','research79'].includes(mode)||!validDay(day)||day>today||!JRA_TRACKS.has(track)||
    !Number.isInteger(race)||race<1||race>12||
    url.length>500||(url&&(!/^https:\/\/(?:www\.jra\.go\.jp|jra\.jp|app\.jra\.jp|sp\.jra\.jp)\/JRADB\/accessS\.html\?CNAME=/.test(url)||
    url.includes('#')))){
  $('jraResultStatus').textContent=
   '当日または過去の開催日・競馬場・1〜12Rを確認してください。';
  return;
 }
 const identity=jraResultUrlIdentity(url);
 if(url&&(!identity||identity.date!==day||identity.track!==track||identity.race!==race)){
  $('jraResultStatus').textContent='URLと選択した開催日・競馬場・Rが一致しません。URLから競馬場・Rを設定するか、開催日を確認してください。照会はしていません。';
  return;
 }
 button.disabled=true;
 $('jraResultStatus').textContent='JRA公式結果を確認中。固定済みの予想や収支は変更しません。';
 try{
  const {response:res,pair}=await fetchJraFactorCandidate(day,track,race,url,
   {'X-Keiba-Request':'private','Accept':'application/json'});
  if(!res.ok){
   if(res.status===409||res.status===503){
    const deferred=await res.json();
    if(seq!==jraCandidateRequest)return;
    if(deferred?.code==='result_link_pending'&&deferred.officialJraVerified===false&&deferred.settlementReady===false){
     recordFactorJraHold(day,track,race,'JRA結果リンク未確認');
     $('jraResultStatus').textContent='JRA公式結果リンクはまだ確認できません。結果照合を保留し、予想・収支は変更しません。';
     return;
    }
    if(deferred?.code==='official_source_access_denied'&&
       deferred.officialJraVerified===false&&deferred.settlementReady===false){
     recordFactorJraHold(day,track,race,'JRA取得拒否');
     $('jraResultStatus').textContent='JRA公式サイトがサーバーからの取得を拒否しました。結果待ちとして保留し、予想・収支は変更しません。';
     return;
    }
    if(deferred?.code==='refund_review_required'&&deferred.officialJraVerified===false&&deferred.settlementReady===false){
     recordFactorJraHold(day,track,race,'取消・除外・返還確認待ち');
     $('jraResultStatus').textContent='取消・除外・返還等の表示があるため結果照合は保留。';
     const refund=confirmedRefundNumbers(deferred,day,track,race);
     if(!refund.length)return;
     const holder=$('jraResultCandidates');
     holder.append(el('p','JRA返還馬番 '+refund.join('・'),'pending'));
     try{
      let picks,signedAt;
      if(mode==='research79'){
       const chosen=localResearch79(day).filter(x=>x.snapshot.track===track&&x.snapshot.race===race);
       if(chosen.length!==1)return;
       picks=research79Picks(chosen[0]);
       signedAt=chosen[0].snapshot.capturedAt;
       await verifyResearch79Batch(day.replaceAll('-',''),chosen);
      }else{
       const saved=await verifiedJraDraft(day,track,race,seq);
       if(!saved||saved.kind!=='verified')return;
       picks=saved.picks;
       signedAt=saved.lockedAt;
      }
      if(seq!==jraCandidateRequest)return;
      if(!signedBeforeJraPost(deferred,signedAt)){
       holder.append(el('p',RESULT_TIME_PENDING,'pending'));return;
      }
      const affected=[...picks].filter(ticket=>ticket.split('-').some(n=>refund.includes(Number(n)))).length;
      holder.append(el('p','発走前の署名付き3連単 '+affected+'点／参考返還 '+yen(affected*100),'pending'));
     }catch(_){
      if(seq===jraCandidateRequest)holder.append(el('p','発走前の署名付き固定予想を確認できませんでした。','pending'));
     }
     return;
    }
   }
   throw Error('Official page unavailable');
  }
  const report=validateJraCandidate(await res.json(),day,track,race);
  if(seq!==jraCandidateRequest)return;
  const holder=$('jraResultCandidates');
  const factorReference=recordFactorJraReference(report,pair);
  holder.append(el('p',track+race+'R｜JRA形式の払戻候補。'+
    '最終確定・返還・実購入・100円仮想収支は未確認。'+
    '研究採点とJRDB暫定成績の参考照合：'+factorJraComparisonText(factorReference)+'（JRA公式確定ではありません）','muted'));
  for(const [name,rows] of [
   ['3連単',report.trifectaCandidates],['3連複',report.trioCandidates]]){
   for(const row of rows){
    holder.append(el('p',name+' '+row.ticket.join('－')+
     '：100円あたり '+yen(row.payoutYen)+'（候補）','muted'));
   }
  }
  // Optional same-tap comparison uses the already saved prestart
  // HMAC receipt. It never triggers JRDB reads or writes results/ROI.
  let matchState='固定済み予想との比較は保留。';
  try{
   const compared=mode==='research79'?
    await matchJraCandidateToResearch79(report,day,track,race,seq):
    await matchJraCandidateToLockedDraft(report,day,track,race,seq);
   if(seq!==jraCandidateRequest)return;
   if(compared?.kind==='matched'){
    matchState=compared.source+'の署名付き3連単'+compared.points+
      '点と比較：結果候補 '+compared.candidateCount+
      '組中、予想内 '+compared.matched.length+'組（未確定）。';
    holder.append(el('p',matchState,'pending'));
    for(const entry of compared.matched)
     holder.append(el('p','候補一致：'+entry.ticket.join('－')+
      '／100円あたり候補払戻 '+yen(entry.payoutYen),'muted'));
    // The amount is NOT an official return, official ROI, actual purchase
    // or an archived result: render transiently for this single race only.
    const difference=(compared.candidateDifferenceYen>=0?'+':'−')+
     yen(Math.abs(compared.candidateDifferenceYen));
    holder.append(el('p',
     '【未確定・参考計算】発走前固定の3連単 '+compared.points+
     '点×100円＝'+yen(compared.stakeYen)+
     '。表示したJRA払戻候補がすべて最終有効・返還0円と仮定した場合、'+
     '参考払戻 '+yen(compared.candidateReturnedYen)+
     '／参考差額 '+difference+'。'+
     '最終結果・返還は未認証。公式回収率と記録には一切算入しません。','pending'));
    if(!compared.matched.length)
     holder.append(el('p',
      '一致する3連単候補はありません（結果が最終確定した証拠ではありません）。','muted'));
   }else if(compared?.kind==='no_receipt'||compared?.kind==='timing_pending'){
    matchState=compared.text;
    holder.append(el('p',matchState,'muted'));
   }
  }catch(_){
   if(seq!==jraCandidateRequest)return;
   holder.append(el('p',
    '署名付き発走前記録を確認できず、予想との一致は判定保留です。','muted'));
  }
  if(seq!==jraCandidateRequest)return;
  $('jraResultStatus').textContent='JRA形式の着順と払戻候補を照合。'+
   matchState+' 正式的中・実購入・仮想収支には反映していません。';
 }catch(_){
  if(seq===jraCandidateRequest){
   recordFactorJraHold(day,track,race,'JRA結果候補確認待ち');
   $('jraResultStatus').textContent=
    'JRA結果ページの候補を安全に確認できませんでした。'+
    '公式ページを直接確認してください。予想・収支は無変更です。';
  }
 }finally{
  if(seq===jraCandidateRequest)button.disabled=false;
 }
};

let request=0;
function validDay(day){
 if(typeof day!=='string'||!/^20\d{2}-\d{2}-\d{2}$/.test(day))return false;
 const d=new Date(day+'T12:00:00Z');
 return Number.isFinite(d.valueOf())&&d.toISOString().slice(0,10)===day;
}
let resultReportsRequest=0;
const resultReportsButton=$('jraResultReports');
resultReportsButton.onclick=async()=>{
 const day=$('day').value, seq=++resultReportsRequest;
 const status=$('jraResultReportsStatus'), list=$('jraResultReportLinks');
 list.replaceChildren();
 if(!validDay(day)){status.textContent='開催日を選んでください。';return;}
 resultReportsButton.disabled=true;
 status.textContent='JRAの成績表一覧を確認中…';
 try{
  const res=await fetch('/api/jra/result-report-links?date='+encodeURIComponent(day),{
   cache:'no-store',credentials:'same-origin',
   headers:{'X-Keiba-Request':'private','Accept':'application/json'}
  });
  const data=await res.json();
  if(seq!==resultReportsRequest)return;
  if(!res.ok){
   status.textContent='掲載状況はJRA公式一覧でご確認ください。';return;
  }
  const base='https://www.jra.go.jp/datafile/seiseki/report/'+day.slice(0,4)+'/';
  if(data.date!==day||data.pdfContentsRead!==false||data.settlementReady!==false||
     !Array.isArray(data.links)||data.links.length>10)throw Error();
  const seen=new Set();
  const items=data.links.map(row=>{
   if(!JRA_TRACKS.has(row.track)||seen.has(row.track)||
      typeof row.url!=='string'||!row.url.startsWith(base)||
      row.url.slice(base.length,base.length+5)!==day.slice(0,4)+'-'||
      !/^20[0-9]{2}-[1-9][0-9]?[a-z]+[1-9][0-9]?\.pdf$/.test(row.url.slice(base.length)))
    throw Error();
   seen.add(row.track);
   const link=el('a',row.track+' 成績表PDF');
   link.href=row.url;link.target='_blank';link.rel='noopener noreferrer';
   const item=el('li');item.append(link);return item;
  });
  list.replaceChildren(...items);
  status.textContent=items.length?'JRA公式PDFを '+items.length+'場分確認しました。':
   '選択日の成績表PDFはまだ一覧で確認できません。';
 }catch(_){
  if(seq===resultReportsRequest)status.textContent='JRA成績表一覧を確認できませんでした。';
 }finally{if(seq===resultReportsRequest)resultReportsButton.disabled=false;}
};
function recentWeekendDate(targetDay,now=new Date()){
 const tokyo=now.toLocaleDateString('sv-SE',{timeZone:'Asia/Tokyo'});
 const d=new Date(tokyo+'T12:00:00Z');
 if(!Number.isFinite(d.valueOf())||!validDay(tokyo))throw Error('日付を確認できません');
 const delta=(d.getUTCDay()-targetDay+7)%7;
 d.setUTCDate(d.getUTCDate()-delta);
 return d.toISOString().slice(0,10);
}
const query=typeof location!=='undefined'&&typeof location.search==='string'?location.search:'';
const selected=/^\?date=(20\d{2}-\d{2}-\d{2})(?:&mode=research79&track=([^&]{1,90})&race=([1-9]|1[0-2])|&track=([^&]{1,90})(?:&race=([^&]{1,16}))?)?$/.exec(query);
let fromForecast=selected&&validDay(selected[1])?selected[1]:null;
let resultTrack=null,resultRace=0;
if(fromForecast&&selected[4]){
 try{const track=decodeURIComponent(selected[4]);if(JRA_TRACKS.has(track)){
  resultTrack=track;
  if(/^(?:[1-9]|1[0-2])$/.test(selected[5]))resultRace=Number(selected[5]);
 }}catch(_){}
}
if(fromForecast&&selected[2]){
 let track='';
 try{track=decodeURIComponent(selected[2]);}catch(_){}
 if(JRA_TRACKS.has(track)){
  resultTrack=track;
  $('jraResultMode').value='research79';
  $('jraResultTrack').value=track;
  $('jraResultRace').value=selected[3];
  $('jraResultCandidatePanel').open=true;
 }else fromForecast=null;
}
const today=new Date().toLocaleDateString('sv-SE',{timeZone:'Asia/Tokyo'});
let archiveReviewRequest=0;
let archiveCheckRequest=0;
const archiveCheckButton=$('archiveConnectionCheck'), archiveCheckResult=$('archiveConnectionResult');
archiveCheckButton.onclick=async()=>{
 const day=$('day').value, now=++archiveCheckRequest;
 if(!validDay(day))return;
 archiveCheckButton.disabled=true;
 archiveCheckResult.textContent='署名付きの保存記録を確認中…';
 const check=async(is79)=>{
  try{
   const response=await fetch('/api/owner-prestart-storage-status?date='+encodeURIComponent(day)+
     (is79?'&kind=research79':''),{credentials:'same-origin',cache:'no-store',
      headers:{'X-Keiba-Request':'private','Accept':'application/json'}});
   const data=await response.json();
   if(!response.ok)return data?.code==='archive_sheets_authorization_required'?
    'Apps ScriptでSheetsへのアクセス許可が必要':'確認できません';
   if(data.version!==(is79?'owner-research79-storage-status-1':'owner-prestart-storage-status-2')||
      data.date!==day||data.providerRequests!==0||data.actualPurchase!==false||
      data.officialJraVerified!==false)return '確認できません';
   if(data.archiveEnabled===false)return '未設定';
   const count=data.verifiedServerSignedRaceCount;
   if(data.archiveEnabled!==true||!Number.isInteger(count)||count<0||count>36)
    return '確認できません';
   return count?'署名確認 '+count+'R':'保存0R';
  }catch(_){return '確認できません';}
 };
 const [basic,research]=await Promise.all([check(false),check(true)]);
 if(now!==archiveCheckRequest||day!==$('day').value)return;
 archiveCheckResult.textContent='2項目：'+basic+' ／ 79点：'+research;
 archiveCheckButton.disabled=false;
};

let mailReviewRequest=0,mailReviewStopped=false;
let formalHeroReviewed=false,mailHeroReport=null;
function setMailStatus(message){
 $('arcMailStatus').textContent=message;$('arcMailHeroStatus').textContent=message;
}
function setMailButtons(disabled){
 for(const id of ['arcMailReview','arcOfficialHeroRefresh','arcReferenceHeroRefresh','arcMailResultReview','arcAnalysisWeek'])$(id).disabled=disabled;
 for(const id of ['arcAnalysisExtend','arcAnalysisExtend28'])$(id).disabled=disabled||$(id).hidden;
 $('arcAnalysisTarget').disabled=disabled;
 $('arcAnalysisCohort').disabled=disabled;
 const save=$('arcAllocationArchiveSave');if(save)save.disabled=disabled||save.getAttribute?.('data-available')!=='1';
}
function referenceHitStat(label,hits,total){
 if(!total)return stat(label,'未集計');
 const x=el('div',undefined,'stat'),value=el('strong',undefined,'arc-hit-stat');
 value.append(el('span',pct(hits/total*100),'arc-hit-rate'),el('span','（'+hits+'/'+total+'R）','arc-hit-count'));
 x.append(el('small',label),value);return x;
}
function selectedReferencePlans(rows,choice){
 const [stage,mode]=choice.split('-');
 return rows.map(r=>r[stage]).filter(Boolean).map(p=>mode==='adaptive'&&p.adaptive?p.adaptive:p);
}
function syncReferenceHero(){
 const panel=$('arcReferenceHero'),official=$('arcOfficialHero'),summary=$('arcReferenceHeroSummary');
 const report=mailHeroReport?.day===$('day').value?mailHeroReport:null;
 const show=Boolean(!formalHeroReviewed&&report&&(report.saved.preday||report.saved.final));
 panel.hidden=!show;official.hidden=show;$('arcOfficialHeroRefresh').hidden=formalHeroReviewed;
 $('arcMailResultReview').hidden=show&&report?.source==='jrdb_result_mail';
 $('arcReferenceHeroRefresh').textContent=report?.source==='jrdb_result_mail'?'成績メールで更新':'JRA結果ページで更新';
 summary.replaceChildren();
 if(!show)return;
 const select=$('arcHeroPlan'),choice=select.value,stage=choice.split('-')[0];
 const valid=['final-adaptive','final-original','preday-adaptive','preday-original'];
 if(!valid.includes(choice)||!report.saved[stage])return;
 const checked=selectedReferencePlans(report.rows,choice).filter(p=>p.status==='candidate_compared');
 const saved=report.saved[stage],stake=checked.reduce((n,p)=>n+p.points*100,0),
  returned=checked.reduce((n,p)=>n+p.candidateReturnedYen,0),hits=checked.filter(p=>p.candidateHit).length;
 const profit=stat('参考仮想収支',checked.length?signedYen(returned-stake):'未集計');
 if(checked.length&&returned!==stake)profit.className+=' '+(returned>stake?'arc-profit-positive':'arc-profit-negative');
 const roi=stat('参考回収率',stake?pct(returned/stake*100):'未集計');
 if(stake&&returned>stake)roi.className+=' arc-profit-positive';
 summary.append(profit,stat('参考仮想投資',checked.length?yen(stake):'未集計'),
  stat('参考仮想払戻',checked.length?yen(returned):'未集計'),roi,
  referenceHitStat('3連単参考的中率',hits,checked.length));
 $('arcReferenceHeroCoverage').textContent=(report.source==='jrdb_result_mail'?'JRDB成績メール・JRA公式未照合。':'JRA結果ページ参考照合。')+'保存 '+saved+'R／照合 '+checked.length+'R／未照合 '+(saved-checked.length)+'R。未照合・未保存のRは対象外。';
}
function publishReferenceHero(rows,saved,source='jra_result_page'){
 const previous=mailHeroReport;
 mailHeroReport={day:$('day').value,rows,saved,source};
 const select=$('arcHeroPlan');
 for(const option of select.options)option.disabled=!saved[option.value.split('-')[0]];
 if(!previous||previous.day!==mailHeroReport.day||select.selectedOptions[0]?.disabled){
  const finalChecked=selectedReferencePlans(rows,'final-adaptive').some(p=>p.status==='candidate_compared');
  const predayChecked=selectedReferencePlans(rows,'preday-adaptive').some(p=>p.status==='candidate_compared');
  select.value=finalChecked||(!predayChecked&&saved.final)?'final-adaptive':'preday-adaptive';
 }
 syncReferenceHero();
}
$('arcHeroPlan').onchange=syncReferenceHero;
$('arcOfficialHeroRefresh').onclick=()=> $('arcMailReview').onclick();
$('arcReferenceHeroRefresh').onclick=()=>mailHeroReport?.source==='jrdb_result_mail'?$('arcMailResultReview').onclick():$('arcMailReview').onclick();
const mailReviewDays=new Set();
const mailStages=['preday','final'];
function resetMailReference(){
 mailReviewRequest++;
 mailHeroReport=null;syncReferenceHero();resetMethodAnalysis();setMailButtons(false);
 setMailStatus('前情・直前の自動保存後に確認できます。');
 $('arcMailPair').textContent='両段階の発走前固定記録と結果が必要です。未集計は0%ではありません。';
 for(const id of ['arcMailPreHit','arcMailFinalHit'])$(id).textContent='未集計';
 for(const id of ['arcMailPreBar','arcMailFinalBar','arcMailSummary','arcMailRows'])$(id).replaceChildren();
 $('arcMailDetails').hidden=true;
 $('arcMailRaceFilter').value='all';$('arcMailRaceStatus').textContent='';
 $('arcMailArchiveCoverageStatus').textContent='固定記録の取得後に表示します。';
 $('arcMailArchiveCoverageRows').replaceChildren();
}
const mailCoverageLabels={hit:'的中候補',candidate_missing:'候補馬漏れ',winner_missing:'1着候補漏れ',order_missing:'2・3着候補漏れ',multiple_results:'複数の結果候補'};
const mailCoverageKeys=['candidate_missing','winner_missing','order_missing','multiple_results'];
function validMailPool(p,stage){
 const cover=p.podiumCovered, outside=p.paddockOutsidePodium;
 if(cover!==undefined&&cover!==null){
  if(p.status!=='candidate_compared'||!Number.isInteger(cover)||cover<0||cover>3||
     (p.candidateHit&&cover!==3)||
     (p.coverageReason==='candidate_missing'&&cover===3)||
     (['winner_missing','order_missing'].includes(p.coverageReason)&&cover!==3))return false;
 }
 if(outside!==undefined&&outside!==null&&
    (stage!=='final'||p.status!=='candidate_compared'||!Number.isInteger(cover)||
     !Array.isArray(outside)||outside.length>3-cover||new Set(outside).size!==outside.length||
     outside.some(n=>!Number.isInteger(n)||n<1||n>18)))return false;
 return true;
}
function validAllocationStudy(p){
 if(p.allocationStudy===undefined)return true;
 const a=p.allocationStudy,keys=['cap200','cap300'];
 if(!a||Object.keys(a).sort().join(',')!=='cap200,cap300,status,version'||
    a.version!=='arc-same-budget-allocation-1'||p.status!=='candidate_compared'||
    !['compared','missing_index','rank_tie','multiple_results'].includes(a.status))return false;
 if(a.status!=='compared')return keys.every(k=>a[k]===null);
 for(const [i,key] of keys.entries()){
  const cap=i+2,v=a[key];
  if(!v||Object.keys(v).sort().join(',')!=='candidateHit,candidateReturnedYen,points'||
     v.points!==Math.ceil(p.points/cap)||typeof v.candidateHit!=='boolean'||
     !Number.isSafeInteger(v.candidateReturnedYen)||v.candidateReturnedYen<0||
     v.candidateHit!==(v.candidateReturnedYen>0))return false;
  if(v.candidateHit&&(!p.candidateHit||p.candidateReturnedYen<=0||
     v.candidateReturnedYen%p.candidateReturnedYen!==0||
     v.candidateReturnedYen/p.candidateReturnedYen>cap))return false;
 }
 if(p.candidateHit){
  const pair=keys.map(k=>a[k].candidateReturnedYen/p.candidateReturnedYen);
  if(!Array.from({length:p.points},(_,i)=>i).some(i=>
      pair.every((v,j)=>v===Math.min(j+2,Math.max(0,p.points-i*(j+2))))))return false;
 }
 return true;
}
function checkedMailRow(r){
 const states=['race_not_started','result_pending','source_access_pending','refund_pending','timing_pending','candidate_compared'];
 const valid=p=>p&&Number.isInteger(p.points)&&p.points>=1&&p.points<=48&&
   states.includes(p.status)&&
   (p.coverageReason===undefined||(p.status==='candidate_compared'?
     Object.prototype.hasOwnProperty.call(mailCoverageLabels,p.coverageReason)&&
       (p.coverageReason==='hit')===p.candidateHit:p.coverageReason===null))&&(p.status==='candidate_compared'?
   typeof p.candidateHit==='boolean'&&Number.isSafeInteger(p.candidateReturnedYen)&&p.candidateReturnedYen>=0&&
    (p.candidateHit?p.candidateReturnedYen>=100:p.candidateReturnedYen===0):
   p.candidateHit===null&&p.candidateReturnedYen===null);
 return r&&JRA_TRACKS.has(r.track)&&Number.isInteger(r.race)&&r.race>=1&&r.race<=12&&
  mailStages.every(s=>{const p=r[s];return p===null||(valid(p)&&validMailPool(p,s)&&validAllocationStudy(p)&&
    (p.adaptive===undefined||(valid(p.adaptive)&&validAllocationStudy(p.adaptive)&&p.adaptive.adaptive===undefined)));})&&
    (r.preday!==null||r.final!==null);
}
function mailValue(n){return n===null?'—':n.toLocaleString('ja-JP')+'円';}
function mailCoverageCounts(checked){
 const known=checked.filter(p=>typeof p.coverageReason==='string');
 return [known.length?known.length+'R':'—',...mailCoverageKeys.map(k=>known.length?
  known.filter(p=>p.coverageReason===k).length+'R':'—')];
}
function appendMailPoolComparison(host,rows){
 const pairs=rows.filter(r=>Number.isInteger(r.preday?.podiumCovered)&&Number.isInteger(r.final?.podiumCovered));
 const pad=rows.filter(r=>Array.isArray(r.final?.paddockOutsidePodium));
 const heading=document.createElement('h3');heading.textContent='前情→直前の候補選定検証';host.append(heading);
 const t=document.createElement('table');t.className='arc-mail-review-table';
 const h=t.createTHead().insertRow();
 for(const title of ['候補の検証','レース数']){const th=document.createElement('th');th.textContent=title;h.append(th);}
 const b=t.createTBody();
 const data=[['同一R比較対象',pairs.length?pairs.length+'R':'未集計'],
  ['上位3頭の捕捉数が増加',pairs.length?pairs.filter(r=>r.final.podiumCovered>r.preday.podiumCovered).length+'R':'—'],
  ['上位3頭の捕捉数が減少',pairs.length?pairs.filter(r=>r.final.podiumCovered<r.preday.podiumCovered).length+'R':'—'],
  ['上位3頭の捕捉数が同数',pairs.length?pairs.filter(r=>r.final.podiumCovered===r.preday.podiumCovered).length+'R':'—'],
  ['パドック注目馬の候補漏れ（3着内）',pad.length?pad.filter(r=>r.final.paddockOutsidePodium.length>0).length+'/'+pad.length+'R':'未集計']];
 for(const [label,value] of data){const tr=b.insertRow();tr.insertCell().textContent=label;tr.insertCell().textContent=value;}
 host.append(t);
 const note=document.createElement('p');note.className='muted';
 note.textContent='各段階で発走前に固定した候補と結果ページの上位3頭を比較。同着など複数の着順候補・結果保留は対象外。パドック注目は直前の保存記録に基づき、補正単独の効果ではありません。';
 host.append(note);
}
// Use only a complete, validated snapshot of both archive stages; no extra requests.
function mailStageArchiveCoverage(rows,saved,complete){
 if(complete!==true||!Array.isArray(rows)||rows.length>36||!saved||
    !mailStages.every(s=>Number.isInteger(saved[s])&&saved[s]>=0&&saved[s]<=36))return null;
 const seen=new Set(),groups=new Map(),onlyPreday=[],onlyFinal=[];
 let both=0,pre=0,fin=0;
 for(const r of rows){
  if(!checkedMailRow(r))return null;
  const key=r.track+'|'+r.race;
  if(seen.has(key))return null;
  seen.add(key);
  if(!groups.has(r.track))groups.set(r.track,{track:r.track,both:0,predayOnly:[],finalOnly:[]});
  const g=groups.get(r.track);
  if(r.preday)pre++;
  if(r.final)fin++;
  if(r.preday&&r.final){both++;g.both++;}
  else if(r.preday){onlyPreday.push(r.track+r.race+'R');g.predayOnly.push(r.race);}
  else{onlyFinal.push(r.track+r.race+'R');g.finalOnly.push(r.race);}
 }
 if(pre!==saved.preday||fin!==saved.final)return null;
 const byTrack=[...groups.values()].sort((a,b)=>a.track.localeCompare(b.track,'ja'));
 for(const g of byTrack){g.predayOnly.sort((a,b)=>a-b);g.finalOnly.sort((a,b)=>a-b);}
 return {total:rows.length,both,pre,fin,predayOnly:onlyPreday.length,finalOnly:onlyFinal.length,byTrack};
}
function renderMailStageArchiveCoverage(rows,saved,complete){
 const status=$('arcMailArchiveCoverageStatus'),host=$('arcMailArchiveCoverageRows');
 host.replaceChildren();
 const report=mailStageArchiveCoverage(rows,saved,complete);
 if(!report){status.textContent='一覧が未確認または取得途中です。保存漏れは判定しません。';return;}
 if(!report.total){status.textContent='確認できた発走前固定記録はありません。開催の有無・両段階の保存漏れは未確認です。';return;}
 status.textContent='両段階 '+report.both+'/'+report.total+'R ／ 前情のみ '+report.predayOnly+'R ／ 直前のみ '+report.finalOnly+'R';
 const note=el('p','「前情のみ」は直前未確認、「直前のみ」は前情未確認。結果の照合状況は無関係です。両段階とも記録がないR、開催総数、未確認の原因は判定できません。','muted');
 host.append(note);
 const table=document.createElement('table');table.className='arc-mail-review-table';
 const head=table.createTHead().insertRow();
 for(const title of ['競馬場','両段階','前情のみ','直前のみ']){
  const th=document.createElement('th');th.textContent=title;head.append(th);
 }
 const body=table.createTBody(),races=ns=>ns.length?ns.map(n=>n+'R').join('・'):'—';
 for(const g of report.byTrack){
  const tr=body.insertRow();
  for(const v of [g.track,g.both+'R',races(g.predayOnly),races(g.finalOnly)])tr.insertCell().textContent=v;
 }
 host.append(table);
}
// Only validated, already obtained reference rows are filtered; never infer
// an absent race, a final payout, or a missing record from an incomplete list.
function mailRaceMatches(r,filter){
 const originals=mailStages.map(s=>r[s]);
 const plans=originals.flatMap(p=>p?[p,...(p.adaptive?[p.adaptive]:[])]:[]);
 switch(filter){
  case 'pending':return plans.some(p=>p.status!=='candidate_compared');
  case 'missing':return originals.some(p=>p===null);
  case 'miss':return plans.some(p=>p.status==='candidate_compared'&&p.candidateHit===false);
  case 'paired':return originals.every(p=>p?.status==='candidate_compared');
  case 'all':return true;
  default:return plans.some(p=>p.status===filter);
 }
}
function mailRaceForecastLink(day,track,race){
 if(!validDay(day)||!JRA_TRACKS.has(track)||!Number.isInteger(race)||race<1||race>12)return null;
 const a=el('a','予想を見る','arc-mail-race-link');
 a.href='/owner-preday-forecast?date='+encodeURIComponent(day)+'&track='+encodeURIComponent(track)+'&race='+race;
 a.setAttribute('aria-label',day+' '+track+race+'Rの予想を見る');
 return a;
}
function appendMailRaceForecastLink(host,day,track,race){
 const link=mailRaceForecastLink(day,track,race);if(link)host.append(link);
}
function filterMailRaces(){
 const filter=$('arcMailRaceFilter').value;
 const host=$('arcMailRows'),table=host.querySelector('table');
 const rows=table?Array.from(table.tBodies[0].rows):[];
 let count=0;
 for(const tr of rows){
  tr.hidden=filter!=='all'&&!tr.dataset.filters.split(' ').includes(filter);
  if(!tr.hidden)count++;
 }
 const source=host.dataset.source==='jrdb_result_mail'?'JRDB成績メール':'JRA結果ページ';
 $('arcMailRaceStatus').textContent=rows.length?
  source+'・参考照合：'+count+'/'+rows.length+'R（'+(host.dataset.complete==='true'?'確認済み固定記録の一覧':'取得済みの範囲のみ・一覧未完了')+'）'+
  (filter==='paired'?'・原案の両段階':filter==='miss'||filter==='pending'?'・原案・可変案のいずれか':''):'';
}
function paintMailReview(rows,saved,source='jra_result_page',archiveComplete=false){
 renderMailStageArchiveCoverage(rows,saved,archiveComplete);
 publishReferenceHero(rows,saved,source);
 publishMethodDay(rows,source);
 const paired=rows.filter(r=>mailStages.every(s=>r[s]?.status==='candidate_compared'));
 for(const [s,hitId,barId] of [['preday','arcMailPreHit','arcMailPreBar'],['final','arcMailFinalHit','arcMailFinalBar']]){
  const hits=paired.filter(r=>r[s].candidateHit).length;
  $(barId).replaceChildren();
  $(hitId).textContent=paired.length?(hits*100/paired.length).toFixed(1)+'% ('+hits+'/'+paired.length+'R)':'未集計';
  if(paired.length){const fill=document.createElement('span');fill.className='arc-mail-bar-fill';fill.style.width=(hits*100/paired.length)+'%';$(barId).append(fill);}
 }
 $('arcMailPair').textContent=paired.length?'同じ'+paired.length+'Rの比較。直前の総合・パドック反映前後。':'同じレースで両段階を照合できた記録はまだありません。';
 const host=$('arcMailSummary');host.replaceChildren();
 const table=document.createElement('table');table.className='arc-mail-review-table';
 const head=table.createTHead().insertRow();
 for(const title of ['参考集計','前情','直前']){const th=document.createElement('th');th.textContent=title;head.append(th);}
 const body=table.createTBody();
 const stats=mailStages.map(s=>{
  const checked=rows.filter(r=>r[s]?.status==='candidate_compared').map(r=>r[s]);
  const stake=checked.reduce((sum,p)=>sum+p.points*100,0);
  const returned=checked.reduce((sum,p)=>sum+p.candidateReturnedYen,0);
  const hits=checked.filter(p=>p.candidateHit).length;
  return [saved[s]+'R',checked.length+'R',saved[s]-checked.length+'R',checked.length?hits+'R':'—',
   mailValue(checked.length?stake:null),mailValue(checked.length?returned:null),
   mailValue(checked.length?returned-stake:null),stake?(100*returned/stake).toFixed(1)+'%':'—',...mailCoverageCounts(checked)];
 });
 for(const [i,title] of ['保存済み','照合済み','保留','的中候補','仮想投資','仮想払戻','参考収支','参考回収率','敗因分析対象',...mailCoverageKeys.map(k=>mailCoverageLabels[k])].entries()){
  const row=body.insertRow();for(const val of [title,stats[0][i],stats[1][i]])row.insertCell().textContent=val;
 }
 host.append(table);
 if(source==='jra_result_page')appendMailPoolComparison(host,rows);
 else{const note=document.createElement('p');note.className='muted';note.textContent='JRDB成績メールによる参考照合。成績の元データ・着順は転送しません。分類のない旧記録は未分類として扱います。';host.append(note);}
 const adaptiveHeading=document.createElement('h3');adaptiveHeading.textContent='ARC可変案 vs JRDB原案';
 host.append(adaptiveHeading);
 for(const s of mailStages){
  const savedAdaptive=rows.filter(r=>r[s]?.adaptive);
  const pairs=savedAdaptive.filter(r=>r[s].status==='candidate_compared'&&r[s].adaptive.status==='candidate_compared');
  const note=document.createElement('p');note.className='muted';
  note.textContent=(s==='preday'?'前情':'直前')+'：変更案の保存 '+savedAdaptive.length+'R／同じRの比較 '+pairs.length+'R';
  host.append(note);
  if(!pairs.length)continue;
  const at=document.createElement('table');at.className='arc-mail-review-table';
  const ah=at.createTHead().insertRow();
  for(const title of ['同一R','JRDB原案','ARC可変案']){const th=document.createElement('th');th.textContent=title;ah.append(th);}
  const ab=at.createTBody();
  const vals=[false,true].map(alt=>{
   const checked=pairs.map(r=>alt?r[s].adaptive:r[s]);
   const stake=checked.reduce((n,p)=>n+p.points*100,0);
   const received=checked.reduce((n,p)=>n+p.candidateReturnedYen,0);
   const hits=checked.filter(p=>p.candidateHit).length;
   return [(hits*100/pairs.length).toFixed(1)+'% ('+hits+'/'+pairs.length+'R)',mailValue(stake),mailValue(received),
      mailValue(received-stake),(100*received/stake).toFixed(1)+'%',...mailCoverageCounts(checked)];
  });
  for(const [i,label] of ['的中率候補','仮想投資','仮想払戻','参考収支','参考回収率','敗因分析対象',...mailCoverageKeys.map(k=>mailCoverageLabels[k])].entries()){
   const tr=ab.insertRow();for(const v of [label,vals[0][i],vals[1][i]])tr.insertCell().textContent=v;
  }
  host.append(at);
 }
 const explanation=document.createElement('p');explanation.className='muted';
 explanation.textContent='発走前に固定された変更案だけを同一時点の原案と比較します。未保存・変更なし・結果保留は比較対象外です。確定収支には含めません。敗因は候補馬漏れ→1着候補漏れ→2・3着候補漏れの順に1件だけ分類します。同着などで理由が異なる場合は別集計です。';
 host.append(explanation);
 const detail=$('arcMailRows');detail.replaceChildren();$('arcMailDetails').hidden=!rows.length;
 detail.dataset.source=source;detail.dataset.complete=String(archiveComplete);
 const selectedDay=$('day').value;
 $('arcMailRaceFilter').value='all';
 if(rows.length){
  const rt=document.createElement('table');rt.className='arc-mail-review-table';
  const header=rt.createTHead().insertRow();
  for(const text of ['R','前情','直前']){const th=document.createElement('th');th.textContent=text;header.append(th);}
  const rb=rt.createTBody();
  const labels={race_not_started:'発走前',result_pending:'結果待ち',source_access_pending:'取得待ち',refund_pending:'返還保留',timing_pending:'時刻保留'};
  for(const r of rows){
   const tr=rb.insertRow(),raceCell=tr.insertCell();raceCell.textContent=r.track+r.race+'R';
   tr.dataset.filters=Array.from($('arcMailRaceFilter').options).map(o=>o.value).filter(f=>mailRaceMatches(r,f)).join(' ');
   appendMailRaceForecastLink(raceCell,selectedDay,r.track,r.race);
   for(const s of mailStages){const p=r[s],c=tr.insertCell();
    c.textContent=!p?'固定記録未確認':p.status==='candidate_compared'?
     (mailCoverageLabels[p.coverageReason]||(p.candidateHit?'的中候補':'不的中候補'))+' '+mailValue(p.candidateReturnedYen-p.points*100):labels[p.status];
    if(Number.isInteger(p?.podiumCovered)){
     const cover=document.createElement('small');cover.style.display='block';
     cover.textContent='上位3頭中 '+p.podiumCovered+'頭捕捉';
     c.append(cover);
    }
    if(Array.isArray(p?.paddockOutsidePodium)&&p.paddockOutsidePodium.length){
     const missed=document.createElement('small');missed.style.display='block';
     missed.textContent='候補外の注目馬：'+p.paddockOutsidePodium.map(n=>n+'番').join('・');
     c.append(missed);
    }
    if(p?.adaptive){
     const a=p.adaptive,alt=document.createElement('small');
     alt.style.display='block';
     alt.textContent='可変 '+a.points+'点：'+(a.status==='candidate_compared'?
       (mailCoverageLabels[a.coverageReason]||(a.candidateHit?'的中候補':'不的中候補'))+' '+mailValue(a.candidateReturnedYen-a.points*100):labels[a.status]);
     c.append(alt);
    }
   }
  }
  detail.append(rt);
 }
 filterMailRaces();
}
$('arcMailRaceFilter').onchange=filterMailRaces;
$('arcMailReview').onclick=async()=>{
 const day=$('day').value;
 resetMailReference();const seq=mailReviewRequest;
 
 if(!validDay(day)||Date.parse(today)-Date.parse(day)>7*86400000||Date.parse(day)-Date.parse(today)>86400000){
  setMailStatus('過去7日以内または明日の開催日を選択してください。');return;
 }
 setMailButtons(true);setMailStatus('前情・直前の固定記録を確認中…');
 let offset=0,revision=null,total=null,saved=null,rows=[],seen=new Set(),denied=false;
 try{
  while(true){
   const res=await fetch('/api/owner-mail-reference-review?date='+encodeURIComponent(day)+'&offset='+offset+(revision?'&revision='+revision:''),
    {credentials:'same-origin',cache:'no-store',headers:{'X-Keiba-Request':'private','Accept':'application/json'}});
   if(seq!==mailReviewRequest||day!==$('day').value)return;
   if(!res.ok){
    if(res.status===503){setMailStatus('自動保存の有効化・GAS接続を確認してください。既存の収支には影響ありません。');return;}
    if(res.status===409){setMailStatus('保存記録が増えました。もう一度更新してください。');return;}
    throw Error();
   }
   const b=await res.json();
   if(seq!==mailReviewRequest||day!==$('day').value)return;
   if(b?.version!=='arc-mail-reference-review-batch-v1'||b.date!==day||b.offset!==offset||
      !/^[0-9a-f]{64}$/.test(b.archiveRevision)||revision!==null&&b.archiveRevision!==revision||
      !Number.isInteger(b.archiveRaceCount)||b.archiveRaceCount<offset||b.archiveRaceCount>36||
      total!==null&&b.archiveRaceCount!==total||!b.savedCounts||
      mailStages.some(s=>!Number.isInteger(b.savedCounts[s])||b.savedCounts[s]<0||b.savedCounts[s]>b.archiveRaceCount||
       saved&&saved[s]!==b.savedCounts[s])||
      !Array.isArray(b.races)||b.races.length!==Math.min(4,b.archiveRaceCount-offset)||
      b.nextOffset!==(offset+b.races.length<b.archiveRaceCount?offset+b.races.length:null)||
      !['denied','available_or_unchecked'].includes(b.sourceAccess)||
      b.researchOnly!==true||b.officialJraVerified!==false||b.settlementReady!==false||
      b.actualPurchase!==false||b.changesExistingReceipts!==false||b.newJrdbRequests!==0)throw Error();
   revision=b.archiveRevision;total=b.archiveRaceCount;saved=b.savedCounts;
   for(const r of b.races){if(!checkedMailRow(r)||seen.has(r.track+'|'+r.race))throw Error();
    seen.add(r.track+'|'+r.race);rows.push(r);}
   if(mailStages.some(s=>rows.filter(r=>r[s]!==null).length>saved[s]))throw Error();
   if(b.sourceAccess==='denied'){denied=true;mailReviewStopped=true;break;}
   if(b.nextOffset===null){
    if(mailStages.some(s=>rows.filter(r=>r[s]!==null).length!==saved[s]))throw Error();
    break;
   }
   offset=b.nextOffset;setMailStatus('結果ページと照合中（'+rows.length+'/'+total+'R）…');
  }
  if(!total){renderMailStageArchiveCoverage(rows,saved,!denied);setMailStatus('保存済み参考予想は未確認です（自動保存の有効化・受信状況を確認）。');return;}
  paintMailReview(rows,saved,'jra_result_page',!denied&&rows.length===total);
  setMailStatus(denied?'JRA結果ページへのアクセス制限により未確認分は保留です。':'保存済みの参考予想だけ照合しました。未確認分は集計対象外です。');
 }catch(_){if(seq===mailReviewRequest)setMailStatus('参考照合を確認できませんでした。既存の記録は変更しません。');}
 finally{if(seq===mailReviewRequest)setMailButtons(false);}
};


/* Same race/date cohort: no raw results, no generated picks, no storage.
   Mail-based multi-day review is read-only: sequential, up to 28 dates per explicit action,
   at most 365 dates per in-memory report. No persistent or background data collection. */
const methodRangeTargets=[28,90,180,365];
let methodRequest=0,methodDay=null,methodWeek=null,methodScope='day',methodTarget=28;
const methodPlans=[
 {label:'前情 JRDB',stage:'preday',adaptive:false},
 {label:'前情 ARC',stage:'preday',adaptive:true},
 {label:'直前 JRDB',stage:'final',adaptive:false},
 {label:'直前 ARC',stage:'final',adaptive:true}
];
function methodSelect(row,method){
 const plan=row[method.stage];
 return method.adaptive&&plan?.adaptive?plan.adaptive:plan;
}
function resetMethodAnalysis(){
 methodRequest++;methodDay=null;methodWeek=null;methodScope='day';
 methodTarget=28;$('arcAnalysisTarget').value='28';
 $('arcAnalysisCohort').value='paired';renderMethodAnalysis();
}
function publishMethodDay(rows,source){
 methodRequest++;methodWeek=null;methodScope='day';
 methodDay={day:$('day').value,source,rows:rows.map(r=>({...r,reviewDay:$('day').value})),requested:1,completed:1,withRecords:rows.length?1:0,start:$('day').value,stopped:false};
 renderMethodAnalysis();
}
function methodMetric(rows,method){
 const plans=rows.map(row=>methodSelect(row,method)),n=plans.length;
 const points=plans.reduce((s,p)=>s+p.points,0),stake=points*100,
  returned=plans.reduce((s,p)=>s+p.candidateReturnedYen,0),
  hits=plans.filter(p=>p.candidateHit).length;
 return {points,stake,returned,hits,n,changed:method.adaptive?rows.filter(r=>!!r[method.stage].adaptive).length:0};
}
function methodFailureMetric(rows,method){
 const plans=rows.map(row=>methodSelect(row,method)).filter(Boolean);
 const compared=plans.filter(p=>p.status==='candidate_compared');
 const missed=compared.filter(p=>p.candidateHit===false);
 const reasons=Object.fromEntries(mailCoverageKeys.map(k=>[k,missed.filter(p=>p.coverageReason===k).length]));
 const classified=Object.values(reasons).reduce((n,v)=>n+v,0);
 return {saved:plans.length,compared:compared.length,pending:plans.length-compared.length,
  hits:compared.length-missed.length,missed:missed.length,reasons,unclassified:missed.length-classified};
}
function renderMethodFailures(report){
 const host=$('arcFailureBreakdown');host.replaceChildren();
 if(!report){host.append(el('p','結果照合後に集計します。','muted'));return;}
 for(const method of methodPlans){
  const m=methodFailureMetric(report.rows,method);
  const part=el('div',undefined,'arc-failure-row');
  part.append(el('strong',method.label));
  if(!m.saved){part.append(el('p','保存記録なし・未集計','muted'));}
  else{
   part.append(el('p','保存 '+m.saved+'R／照合 '+m.compared+'R／保留 '+m.pending+'R','muted'));
   if(!m.compared){part.append(el('p','結果未集計','muted'));}
   else{
    part.append(el('p','的中 '+m.hits+'R／不的中 '+m.missed+'R'));
    if(m.missed){
     const labels=mailCoverageKeys.map(k=>mailCoverageLabels[k]+' '+m.reasons[k]+'R');
     part.append(el('p',labels.join('／')+'／未分類 '+m.unclassified+'R','muted'));
    }
   }
  }
  host.append(part);
 }
}
// Only actual frozen adaptive plans participate in this paired diagnostic.
function changeDiagnostic(rows,stage){
 const saved=rows.map(r=>r[stage]).filter(p=>p?.adaptive);
 const paired=saved.filter(p=>p.status==='candidate_compared'&&p.adaptive.status==='candidate_compared');
 const a=paired.filter(p=>p.candidateHit&&!p.adaptive.candidateHit).length;
 const b=paired.filter(p=>!p.candidateHit&&p.adaptive.candidateHit).length;
 const both=paired.filter(p=>p.candidateHit&&p.adaptive.candidateHit).length;
 const resolved=p=>p.candidateHit||['winner_missing','order_missing'].includes(p.coverageReason);
 return {saved:saved.length,paired:paired.length,originalOnly:a,adaptiveOnly:b,both,
  neither:paired.length-a-b-both,
  coverageResolved:paired.filter(p=>p.coverageReason==='candidate_missing'&&resolved(p.adaptive)).length,
  coverageLost:paired.filter(p=>resolved(p)&&p.adaptive.coverageReason==='candidate_missing').length};
}
function failureLabel(plan){
 if(!plan)return '未保存';
 if(plan.status!=='candidate_compared')return '未照合';
 if(plan.candidateHit)return '的中';
 return mailCoverageLabels[plan.coverageReason]||'未分類';
}
function failureDetailRows(rows,stage,filter){
 const selected=[];
 for(const r of rows){
  const original=r[stage];
  if(original?.status!=='candidate_compared')continue;
  const arc=original.adaptive||original;
  if(arc.status!=='candidate_compared')continue;
  let matches=false;
  if(filter==='all')matches=true;
  else if(filter==='original_only')matches=original.candidateHit&&!arc.candidateHit;
  else if(filter==='adaptive_only')matches=!original.candidateHit&&arc.candidateHit;
  else if(filter==='unclassified')matches=!arc.candidateHit&&!mailCoverageKeys.includes(arc.coverageReason);
  else matches=!arc.candidateHit&&arc.coverageReason===filter;
  if(matches)selected.push({day:r.reviewDay,track:r.track,race:r.race,
   original:failureLabel(original),arc:failureLabel(arc),changed:!!original.adaptive});
 }
 return selected.sort((a,b)=>b.day.localeCompare(a.day)||a.track.localeCompare(b.track,'ja')||a.race-b.race);
}
function renderMethodDiagnostics(report){
 const host=$('arcChangeDiagnostics'),details=$('arcFailureDetails'),list=$('arcFailureDetailRows');
 host.replaceChildren();list.replaceChildren();
 details.hidden=!report;
 $('arcFailureDetailStatus').textContent='';
 if(!report){host.append(el('p','結果照合後に検証します。','muted'));return;}
 for(const stage of mailStages){
  const m=changeDiagnostic(report.rows,stage);
  const part=el('div',undefined,'arc-failure-row');
  part.append(el('strong',stage==='preday'?'前情':'直前'));
  part.append(el('p','実可変案 '+m.saved+'R／同一R照合 '+m.paired+'R','muted'));
  if(!m.paired)part.append(el('p','比較可能な可変案は未集計','muted'));
  else{
   part.append(el('p','JRDBのみ的中 '+m.originalOnly+'R／ARCのみ的中 '+m.adaptiveOnly+'R'));
   part.append(el('p','両方的中 '+m.both+'R／両方不的中 '+m.neither+'R','muted'));
   part.append(el('p','候補馬漏れ解消 '+m.coverageResolved+'R／新たな候補馬漏れ '+m.coverageLost+'R（分類確認分）','muted'));
  }
  host.append(part);
 }
 renderFailureDetails(report);
}
function renderFailureDetails(report){
 const list=$('arcFailureDetailRows');list.replaceChildren();
 if(!report)return;
 const stage=$('arcFailureStage').value==='preday'?'preday':'final';
 const filter=$('arcFailureFilter').value||'candidate_missing';
 const rows=failureDetailRows(report.rows,stage,filter);
 $('arcFailureDetailStatus').textContent=rows.length?'該当 '+rows.length+'R（照合済みのみ）':'該当Rなし（未照合は対象外）';
 if(rows.length>100)$('arcFailureDetailStatus').textContent+='・最新100件を表示（集計は全件）';
 for(const r of rows.slice(0,100)){
  const part=el('div',undefined,'arc-failure-detail-row');
  part.append(el('strong',r.day.slice(5).replace('-','/')+' '+r.track+r.race+'R'));
  part.append(el('p','JRDB：'+r.original+' → ARC：'+r.arc+(r.changed?'（可変案）':'（原案を使用）'),'muted'));
  appendMailRaceForecastLink(part,r.day,r.track,r.race);
  list.append(part);
 }
}
function onFailureFilter(){
 const report=methodScope==='week'?methodWeek:methodDay;
 renderFailureDetails(report?.day===$('day').value?report:null);
}
$('arcFailureStage').onchange=onFailureFilter;
$('arcFailureFilter').onchange=onFailureFilter;
// Same date/venue/race/source and the same four-method cohort as the main table.
function methodPairedRows(report,strict){
 const paired=report.rows.filter(r=>methodPlans.every(m=>methodSelect(r,m)?.status==='candidate_compared'));
 return {paired,rows:strict?paired.filter(r=>r.preday.adaptive&&r.final.adaptive):paired};
}
function stageTransitionRows(rows,adaptive){
 // Preserve the saved category; multiple result candidates and legacy
 // unclassified misses are not identified failure causes.
 const stageCauseCode=plan=>plan.candidateHit===true?'hit':
  ['candidate_missing','winner_missing','order_missing','multiple_results'].includes(plan.coverageReason)?plan.coverageReason:'unclassified';
 const selected=[];
 const known=p=>p.candidateHit===true||['candidate_missing','winner_missing','order_missing'].includes(p.coverageReason);
 const covers=p=>p.candidateHit===true||['winner_missing','order_missing'].includes(p.coverageReason);
 for(const r of rows){
  const a=methodSelect(r,{stage:'preday',adaptive}),b=methodSelect(r,{stage:'final',adaptive});
  if(a?.status!=='candidate_compared'||b?.status!=='candidate_compared'||
     typeof a.candidateHit!=='boolean'||typeof b.candidateHit!=='boolean')continue;
  const transition=a.candidateHit?(b.candidateHit?'both_hit':'lost'):(b.candidateHit?'gained':'both_miss');
  const coverageKnown=known(a)&&known(b);
  selected.push({day:r.reviewDay,track:r.track,race:r.race,transition,
    preLabel:failureLabel(a),finalLabel:failureLabel(b),preCause:stageCauseCode(a),finalCause:stageCauseCode(b),
    preAdaptive:adaptive&&!!r.preday.adaptive,finalAdaptive:adaptive&&!!r.final.adaptive,
    prePoints:a.points,finalPoints:b.points,pointDelta:b.points-a.points,
    preNet:a.candidateReturnedYen-100*a.points,finalNet:b.candidateReturnedYen-100*b.points,
    netDelta:(b.candidateReturnedYen-100*b.points)-(a.candidateReturnedYen-100*a.points),
    coverageKnown,coverageResolved:coverageKnown&&a.coverageReason==='candidate_missing'&&covers(b),
    coverageLost:coverageKnown&&covers(a)&&b.coverageReason==='candidate_missing'});
 }
 return selected.sort((a,b)=>b.day.localeCompare(a.day)||a.track.localeCompare(b.track,'ja')||a.race-b.race);
}
function stageTransitionMetric(rows,adaptive){
 const pairs=stageTransitionRows(rows,adaptive);
 const counts=Object.fromEntries(['gained','lost','both_hit','both_miss'].map(k=>[k,pairs.filter(r=>r.transition===k).length]));
 return {...counts,n:pairs.length,coverageKnown:pairs.filter(r=>r.coverageKnown).length,
  coverageResolved:pairs.filter(r=>r.coverageResolved).length,coverageLost:pairs.filter(r=>r.coverageLost).length,
  preAdaptive:pairs.filter(r=>r.preAdaptive).length,finalAdaptive:pairs.filter(r=>r.finalAdaptive).length,
  pointDelta:pairs.reduce((n,r)=>n+r.pointDelta,0),netDelta:pairs.reduce((n,r)=>n+r.netDelta,0)};
}
function stageTransitionFilter(rows,adaptive,filter){
 return stageTransitionRows(rows,adaptive).filter(r=>filter==='all'||(filter==='coverage_resolved'?r.coverageResolved:
  filter==='coverage_lost'?r.coverageLost:r.transition===filter));
}
function stageCauseKey(r){return r.preCause+'>'+r.finalCause;}
function stageCauseGroups(transitions){
 const groups=new Map();
 for(const r of transitions){
  if(!r.preCause||!r.finalCause)continue;
  const key=stageCauseKey(r);
  if(!groups.has(key))groups.set(key,{key,label:r.preLabel+' → '+r.finalLabel,count:0});
  groups.get(key).count++;
 }
 return [...groups.values()].sort((a,b)=>b.count-a.count||a.key.localeCompare(b.key));
}
function stageBothMissSummary(transitions){
 const known=new Set(['candidate_missing','winner_missing','order_missing']);
 const summary={same:0,changed:0,unknown:0,total:0};
 for(const r of transitions){
  if(r.transition!=='both_miss')continue;
  summary.total++;
  if(!known.has(r.preCause)||!known.has(r.finalCause))summary.unknown++;
  else if(r.preCause===r.finalCause)summary.same++;
  else summary.changed++;
 }
 return summary;
}
function stageCauseOptions(transitions,keep){
 const select=$('arcStageCauseFilter'),previous=keep?select.value:'all';
 const groups=stageCauseGroups(transitions);
 select.replaceChildren();
 const all=el('option','すべて（'+transitions.length+'R）');all.value='all';select.append(all);
 for(const group of groups){
  const option=el('option',group.label+'（'+group.count+'R）');option.value=group.key;select.append(option);
 }
 select.disabled=!groups.length;
 select.value=groups.some(g=>g.key===previous)?previous:'all';
 return select.value;
}
function stageSigned(n,digits=0){
 const rounded=Number(Math.abs(n).toFixed(digits));
 return (rounded===0?'':n>0?'+':'−')+rounded.toLocaleString('ja-JP',{minimumFractionDigits:digits,maximumFractionDigits:digits});
}
function renderStageTransitionDetails(rows,keepCause=false){
 const host=$('arcStageTransitionRows'),status=$('arcStageTransitionStatus');
 host.replaceChildren();
 const adaptive=$('arcStageTransitionMethod').value!=='jrdb';
 const filter=$('arcStageTransitionFilter').value||'gained';
 const outcomes=stageTransitionFilter(rows,adaptive,filter);
 const cause=stageCauseOptions(outcomes,keepCause);
 const matches=cause==='all'?outcomes:outcomes.filter(r=>stageCauseKey(r)===cause);
 status.textContent=rows.length?(matches.length?'該当 '+matches.length+'/'+rows.length+'R':'該当Rなし（同一R '+rows.length+'R）'):'同一R未集計';
 if(matches.length>100)status.textContent+='・最新100件を表示（集計は全件）';
 for(const r of matches.slice(0,100)){
  const part=el('div',undefined,'arc-failure-detail-row');
  part.append(el('strong',r.day.slice(5).replace('-','/')+' '+r.track+r.race+'R'));
  part.append(el('p','前情：'+r.preLabel+' → 直前：'+r.finalLabel));
  part.append(el('p',r.prePoints+'点 → '+r.finalPoints+'点（'+stageSigned(r.pointDelta)+'点）／参考収支差 '+stageSigned(r.netDelta)+'円','muted'));
  if(adaptive)part.append(el('p','前情 '+(r.preAdaptive?'可変案':'原案')+'／直前 '+(r.finalAdaptive?'可変案':'原案'),'muted'));
  appendMailRaceForecastLink(part,r.day,r.track,r.race);
  host.append(part);
 }
}
function renderStageTransitions(report,rows){
 const host=$('arcStageTransitions'),details=$('arcStageTransitionDetails');
 host.replaceChildren();details.hidden=!report||!rows.length;
 $('arcStageTransitionRows').replaceChildren();$('arcStageTransitionStatus').textContent='';
 stageCauseOptions([],false);
 if(!report||!rows.length){
  host.append(el('p','両段階の同一Rが照合できるまで未集計。','muted'));return;
 }
 for(const adaptive of [false,true]){
  const m=stageTransitionMetric(rows,adaptive),part=el('div',undefined,'arc-failure-row');
  part.append(el('strong',adaptive?'ARC（可変案優先）':'JRDB原案'));
  if(!m.n){part.append(el('p','未集計','muted'));host.append(part);continue;}
  part.append(el('p','同一R '+m.n+'R｜外れ→的中 '+m.gained+'R／的中→外れ '+m.lost+'R'));
  part.append(el('p','両段階的中 '+m.both_hit+'R／両段階不的中 '+m.both_miss+'R','muted'));
  part.append(el('p','的中率差 '+stageSigned((m.gained-m.lost)*100/m.n,1)+'pt／平均点数差 '+stageSigned(m.pointDelta/m.n,1)+'点／参考収支差 '+stageSigned(m.netDelta)+'円','muted'));
  part.append(el('p',m.coverageKnown?
    '候補馬漏れ解消 '+m.coverageResolved+'R／新たな候補馬漏れ '+m.coverageLost+'R（分類確認 '+m.coverageKnown+'/'+m.n+'R）':
    '候補漏れの変化は未集計（分類確認 0/'+m.n+'R）','muted'));
  const failures=stageBothMissSummary(stageTransitionRows(rows,adaptive));
  if(failures.total){
   part.append(el('p','両段階不的中の分類：同じ '+failures.same+'R／異なる '+failures.changed+'R／分類確認不能 '+failures.unknown+'R（'+failures.total+'R）','muted'));
  }
  if(adaptive)part.append(el('p','実可変案：前情 '+m.preAdaptive+'/'+m.n+'R／直前 '+m.finalAdaptive+'/'+m.n+'R','muted'));
  host.append(part);
 }
 renderStageTransitionDetails(rows);
}
function onStageTransitionFilter(keepCause=false){
 const report=methodScope==='week'?methodWeek:methodDay;
 const rows=report?.day===$('day').value?methodPairedRows(report,$('arcAnalysisCohort').value==='strict').rows:[];
 renderStageTransitionDetails(rows,keepCause);
}
$('arcStageTransitionMethod').onchange=()=>onStageTransitionFilter(false);
$('arcStageTransitionFilter').onchange=()=>onStageTransitionFilter(false);
$('arcStageCauseFilter').onchange=()=>onStageTransitionFilter(true);

function allocationStudyMetrics(rows,stage){
 const plans=rows.map(r=>r[stage]?.adaptive||r[stage]).filter(Boolean);
 const count={pending:0,legacy:0,missing_index:0,rank_tie:0,multiple_results:0,invalid:0};
 const compared=[];
 for(const p of plans){
  if(p.status!=='candidate_compared'){count.pending++;continue;}
  if(!validAllocationStudy(p)){count.invalid++;continue;}
  const a=p.allocationStudy;
  if(!a){count.legacy++;continue;}
  if(a.status!=='compared'){count[a.status]++;continue;}
  compared.push(p);
 }
 const stake=compared.reduce((n,p)=>n+p.points*100,0);
 const stats=[['100円均等（フォーメーション／バラ）',null],['200円上限集中','cap200'],['300円上限集中','cap300']].map(([label,key])=>{
  const values=compared.map(p=>key?p.allocationStudy[key]:p);
  return {label,stake,points:values.reduce((n,p)=>n+p.points,0),
    hits:values.filter(p=>p.candidateHit).length,returned:values.reduce((n,p)=>n+p.candidateReturnedYen,0)};
 });
 return {saved:plans.length,n:compared.length,count,stats};
}
// Month buckets are derived from actually fetched calendar days, never guessed race days.
function allocationStudyMonths(report,stage){
 const dates=methodRangeDates(report.day,report.completed);
 const months=new Map(),observed=new Set(dates);
 for(const date of dates){
  const key=date.slice(0,7);
  if(!months.has(key))months.set(key,{month:key,fetched:0,rows:[]});
  months.get(key).fetched++;
 }
 for(const row of report.rows){
  const key=row.reviewDay?.slice(0,7);
  if(observed.has(row.reviewDay)&&months.has(key))months.get(key).rows.push(row);
 }
 return [...months.values()].map(({month,fetched,rows})=>({month,fetched,...allocationStudyMetrics(rows,stage)}));
}
function renderAllocationStudy(report){
 const host=$('arcAllocationRows');if(!host)return;
 host.replaceChildren();
 renderAllocationArchive(report);
 if(!report){host.append(el('p','結果照合後に比較できます。','muted'));return;}
 const labels={pending:'結果保留',legacy:'旧形式',missing_index:'指数なし',rank_tie:'境界同点',multiple_results:'複数結果候補',invalid:'不正形式'};
 const fetchedStart=report.completed?methodRangeDates(report.day,report.completed).at(-1):null;
 host.append(el('p',(fetchedStart?(fetchedStart===report.day?report.day:fetchedStart+'〜'+report.day):'未取得')+
  '｜取得 '+report.completed+'日・保存あり '+report.withRecords+'日','muted'));
 host.append(el('p','ARC可変案優先・同じR／前情と直前は別集計。'+(report.source==='jrdb_result_mail'?'JRDB成績メールによる参考値。':'JRA結果ページの参考値。'),'muted'));
 for(const stage of mailStages){
  const m=allocationStudyMetrics(report.rows,stage),part=el('div',undefined,'arc-failure-row');
  part.append(el('h3',(stage==='preday'?'前情':'直前')+'｜同額比較 '+m.n+'/'+m.saved+'R'));
  part.append(el('p',Object.entries(m.count).map(([k,v])=>labels[k]+' '+v+'R').join('／'),'muted'));
  if(!m.n)part.append(el('p','比較可能な記録なし。旧GAS版では配分集計が返らない場合があります。','muted'));
  else{
   part.append(el('p','各案の仮想投資 '+mailValue(m.stats[0].stake)+'（同額）'));
   part.append(table(['配分','的中候補','平均点','参考回収率','参考収支'],m.stats.map(v=>[
    v.label,v.hits+'/'+m.n+'R',(v.points/m.n).toFixed(1),
    (100*v.returned/v.stake).toFixed(1)+'%',mailValue(v.returned-v.stake)])));
  }
  if(report.completed>1){
   const months=allocationStudyMonths(report,stage);
   if(months.length){
    const details=el('details',undefined,'arc-failure-details');
    details.append(el('summary','月別の参考回収率・対象数'));
    details.append(table(['月（取得日数）','比較/保存R','均等100円','上限200円','上限300円'],months.map(v=>[
     v.month+'（'+v.fetched+'日）',v.n+'/'+v.saved,v.stats[0].stake? (100*v.stats[0].returned/v.stats[0].stake).toFixed(1)+'%':'—',
     v.stats[1].stake?(100*v.stats[1].returned/v.stats[1].stake).toFixed(1)+'%':'—',
     v.stats[2].stake?(100*v.stats[2].returned/v.stats[2].stake).toFixed(1)+'%':'—'])));
    details.append(el('p','取得日数は暦日。比較0Rの月は回収率未集計。未取得・未保存・保留レースは不的中と扱いません。','muted'));
    part.append(details);
   }
  }
  host.append(part);
 }
}
// Owner-local aggregate-only archive. It is unsigned reference research, not
// the signed prestart ledger. All writes require a deliberate owner tap.
const ALLOCATION_ARCHIVE_KEY='arc-owner-allocation-daily-summary-v1';
const ALLOCATION_ARCHIVE_VERSION='arc-allocation-daily-summary-v1';
const ALLOCATION_ARCHIVE_MAX=1096,ALLOCATION_ARCHIVE_CAP=850000;
const ALLOCATION_HOLDS=['pending','legacy','missing_index','rank_tie','multiple_results','invalid'];
const ALLOCATION_LABELS=['均等100円','上限200円','上限300円'];
function allocationArchiveExact(obj,keys){
 return obj&&typeof obj==='object'&&!Array.isArray(obj)&&
  Object.keys(obj).sort().join(',')===keys.slice().sort().join(',');
}
function validAllocationArchiveStage(s){
 if(!allocationArchiveExact(s,['saved','n','holds','points','hits','returned'])||
    !Number.isInteger(s.saved)||s.saved<0||s.saved>36||
    !Number.isInteger(s.n)||s.n<0||s.n>s.saved||
    !allocationArchiveExact(s.holds,ALLOCATION_HOLDS)||
    Object.values(s.holds).some(x=>!Number.isInteger(x)||x<0||x>36)||
    Object.values(s.holds).reduce((a,b)=>a+b,0)!==s.saved-s.n)return false;
 if(![s.points,s.hits,s.returned].every(v=>Array.isArray(v)&&v.length===3&&
    v.every(x=>Number.isSafeInteger(x)&&x>=0)))return false;
 const [base,p2,p3]=s.points;
 if(base<s.n||base>s.n*48||p2<Math.ceil(base/2)||p2>base||p3<Math.ceil(base/3)||p3>p2||
    (!s.n&&base!==0)||Math.max(...s.hits)>s.n||s.hits[1]>s.hits[0]||s.hits[2]>s.hits[0])return false;
 for(let i=0;i<3;i++){
  if(s.points[i]<s.n||s.returned[i]%10||s.returned[i]<100*s.hits[i]||
     s.returned[i]>s.hits[i]*1000000000*(i+1)||
     (!s.hits[i]&&s.returned[i]!==0)||
     s.returned[i]>s.returned[0]*(i+1))return false;
 }
 return true;
}
function validAllocationArchiveDay(d){
 return allocationArchiveExact(d,['date','preday','final'])&&validDay(d.date)&&d.date<today&&
  mailStages.every(s=>validAllocationArchiveStage(d[s]))&&mailStages.some(s=>d[s].n>0);
}
function allocationArchiveStage(rows,stage){
 const m=allocationStudyMetrics(rows,stage);
 return {saved:m.saved,n:m.n,holds:m.count,points:m.stats.map(x=>x.points),
  hits:m.stats.map(x=>x.hits),returned:m.stats.map(x=>x.returned)};
}
function allocationArchiveDays(report){
 if(!report||report.source!=='jrdb_result_mail'||!Number.isInteger(report.completed)||
    report.completed<1||report.completed>365||!Array.isArray(report.rows))throw Error('未取得');
 const dates=methodRangeDates(report.day,report.completed);
 if(dates.length!==report.completed)throw Error('日数不一致');
 const groups=new Map(dates.map(d=>[d,[]])),seen=new Set();
 for(const r of report.rows){
  const id=r.reviewDay+'|'+r.track+'|'+r.race;
  if(!groups.has(r.reviewDay)||seen.has(id)||!checkedMailRow(r))throw Error('日別対象不一致');
  seen.add(id);groups.get(r.reviewDay).push(r);
 }
 if([...groups.values()].filter(rows=>rows.length).length!==report.withRecords)throw Error('保存日数不一致');
 const records=[];let skipped=0;
 for(const [date,rows] of groups){
  if(date>=today){skipped++;continue;}
  const d={date,preday:allocationArchiveStage(rows,'preday'),final:allocationArchiveStage(rows,'final')};
  // Never freeze an empty day or day with no compatible comparison.
  if(!mailStages.some(s=>d[s].n>0)){skipped++;continue;}
  if(!validAllocationArchiveDay(d))throw Error('日別集計形式不正');
  records.push(d);
 }
 return {records,skipped};
}
function readAllocationArchive(){
 const raw=localStorage.getItem(ALLOCATION_ARCHIVE_KEY);
 if(raw&&raw.length>ALLOCATION_ARCHIVE_CAP)throw Error('日別集計容量上限');
 const value=raw===null?{version:ALLOCATION_ARCHIVE_VERSION,days:[]}:JSON.parse(raw);
 if(!allocationArchiveExact(value,['version','days'])||value.version!==ALLOCATION_ARCHIVE_VERSION||
    !Array.isArray(value.days)||value.days.length>ALLOCATION_ARCHIVE_MAX)throw Error('日別集計形式不正');
 const seen=new Set();
 for(const d of value.days){
  if(!validAllocationArchiveDay(d)||seen.has(d.date))throw Error('日別集計形式不正');
  seen.add(d.date);
 }
 return {raw,days:value.days};
}
function mergeAllocationArchive(existing,incoming){
 const days=[...existing],map=new Map(existing.map(d=>[d.date,d]));
 let added=0,unchanged=0,conflicts=0;
 for(const d of incoming){
  if(!validAllocationArchiveDay(d))throw Error('日別集計形式不正');
  if(map.has(d.date)){
   if(JSON.stringify(map.get(d.date))===JSON.stringify(d))unchanged++;
   else conflicts++;
   continue;
  }
  if(days.length>=ALLOCATION_ARCHIVE_MAX)throw Error('日別集計件数上限');
  days.push(d);map.set(d.date,d);added++;
 }
 days.sort((a,b)=>a.date.localeCompare(b.date));
 const raw=JSON.stringify({version:ALLOCATION_ARCHIVE_VERSION,days});
 if(raw.length>ALLOCATION_ARCHIVE_CAP)throw Error('日別集計容量上限');
 return {days,raw,added,unchanged,conflicts};
}
function totalAllocationArchive(days,stage){
 const sum={saved:0,n:0,points:[0,0,0],hits:[0,0,0],returned:[0,0,0],
  holds:Object.fromEntries(ALLOCATION_HOLDS.map(k=>[k,0]))};
 for(const d of days){
  const s=d[stage];
  sum.saved+=s.saved;sum.n+=s.n;
  for(const key of ['points','hits','returned'])for(let i=0;i<3;i++)sum[key][i]+=s[key][i];
  for(const k of ALLOCATION_HOLDS)sum.holds[k]+=s.holds[k];
 }
 return {...sum,stake:sum.points[0]*100};
}
function renderAllocationArchive(report,note=''){
 const host=$('arcAllocationArchiveRows'),status=$('arcAllocationArchiveStatus'),button=$('arcAllocationArchiveSave');
 if(!host||!status||!button)return;
 host.replaceChildren();
 const available=!!(report?.source==='jrdb_result_mail'&&report.completed>0&&report.rows.length);
 button.setAttribute('data-available',available?'1':'0');button.disabled=!available||$('arcAnalysisWeek').disabled;
 try{
  const {days}=readAllocationArchive();
  const sorted=[...days].sort((a,b)=>a.date.localeCompare(b.date));
  status.textContent=days.length?'端末保存 '+days.length+'日（'+sorted[0].date+'〜'+sorted.at(-1).date+'、日付は連続とは限りません）。':'端末保存 0日。';
  if(note)status.textContent+=' '+note;
  if(!days.length)return;
  host.append(el('p','初回集計・端末内の参考累計（JRDB成績メール、JRA公式未照合、署名なし）。未保存・未比較日は不的中に含めません。','muted'));
  const months=new Map();
  for(const d of sorted){
   const k=d.date.slice(0,7);
   if(!months.has(k))months.set(k,[]);
   months.get(k).push(d);
  }
  for(const stage of mailStages){
   const m=totalAllocationArchive(days,stage),part=el('div',undefined,'arc-failure-row');
   part.append(el('h3',(stage==='preday'?'前情':'直前')+'・端末累計 '+m.n+'/'+m.saved+'R'));
   if(m.n)part.append(table(['配分','的中候補','仮想投資','参考回収率','参考収支'],ALLOCATION_LABELS.map((label,i)=>[
    label,m.hits[i]+'/'+m.n+'R（'+(100*m.hits[i]/m.n).toFixed(1)+'%）',mailValue(m.stake),
    (100*m.returned[i]/m.stake).toFixed(1)+'%',mailValue(m.returned[i]-m.stake)])));
   else part.append(el('p','比較可能な記録なし。','muted'));
   const detail=el('details',undefined,'arc-failure-details');detail.append(el('summary','保存済み日別集計の月別累計'));
   detail.append(table(['月（保存日数）','比較/保存R',...ALLOCATION_LABELS],[...months].reverse().map(([month,records])=>{
    const v=totalAllocationArchive(records,stage);
    return [month+'（'+records.length+'日）',v.n+'/'+v.saved,...v.returned.map((y,i)=>v.stake?(100*v.hits[i]/v.n).toFixed(1)+'% / '+(100*y/v.stake).toFixed(1)+'%':'—')];
   })));
   detail.append(el('p','各配分の数値は的中率 / 参考回収率。','muted'));
   part.append(detail);host.append(part);
  }
 }catch(_){
  button.setAttribute('data-available','0');button.disabled=true;
  status.textContent='端末保存の形式・容量を確認できません。既存の記録は変更していません。';
 }
}
$('arcAllocationArchiveSave').onclick=()=>{
 const report=methodScope==='week'?methodWeek:methodDay;
 if($('arcAllocationArchiveSave').disabled||report?.day!==$('day').value||
    $('arcAnalysisWeek').disabled)return;
 try{
  const old=readAllocationArchive(),{records,skipped}=allocationArchiveDays(report);
  const next=mergeAllocationArchive(old.days,records);
  if(next.added){
   if(localStorage.getItem(ALLOCATION_ARCHIVE_KEY)!==old.raw)throw Error('別画面の集計が変更されました');
   localStorage.setItem(ALLOCATION_ARCHIVE_KEY,next.raw);
   if(localStorage.getItem(ALLOCATION_ARCHIVE_KEY)!==next.raw)throw Error('保存未確認');
  }
  renderAllocationArchive(report,'新規 '+next.added+'日／同一 '+next.unchanged+'日／差分あり '+next.conflicts+'日（初回維持）／対象外 '+skipped+'日。');
 }catch(_){renderAllocationArchive(report,'今回の追加保存は確認できません。既存の記録は変更しません。');}
};
function renderMethodAnalysis(){
 const isWeek=methodScope==='week',report=isWeek?methodWeek:methodDay,host=$('arcAnalysisTable');
 $('arcAnalysisDay').setAttribute('aria-pressed',String(!isWeek));
 $('arcAnalysisWeek').setAttribute('aria-pressed',String(isWeek&&(!report||report.requested<=7)));
 const dayValue=$('day').value,goal=methodRangeDates(dayValue,methodTarget);
 const completed=isWeek&&report?.day===dayValue?report.completed:0;
 const retry=isWeek&&report?.day===dayValue&&report.completed<report.requested;
 const canExtend=isWeek&&report?.day===dayValue&&completed<goal.length;
 const locked=$('arcAnalysisWeek').disabled;
 for(const [id,size] of [['arcAnalysisExtend',7],['arcAnalysisExtend28',28]]){
  const button=$(id),available=canExtend&&(size===7||(!retry&&goal.length-completed>7));
  button.hidden=!available;button.disabled=!available||locked;
  button.textContent=retry?'未取得日を再開（最大7日）':'次の'+Math.min(size,Math.max(0,goal.length-completed))+'日を追加';
 }
 $('arcAnalysisRangeCoverage').textContent=goal.length?
  '目標 '+goal[goal.length-1]+'〜'+dayValue+'｜取得 '+completed+'/'+goal.length+'日'+
  (goal.length<methodTarget?'（現在の過去366日制限内）':'')+
  (isWeek&&report?'・保存あり '+report.withRecords+'日・保存なし '+(completed-report.withRecords)+'日':'')+
  '。未取得・未保存日は成績の集計対象外。通常は画面内のみ（日別配分集計は任意で端末保存）。':
  '過去366日以内の開催日を選択してください。';
 host.replaceChildren();$('arcAnalysisNotes').textContent='';
 const day=$('day').value;
 renderAllocationStudy(report?.day===day?report:null);
 renderMethodFailures(report?.day===day?report:null);
 renderMethodDiagnostics(report?.day===day?report:null);
 if(!report||report.day!==day){
  renderStageTransitions(null,[]);
  $('arcAnalysisStatus').textContent='結果照合後、同じレースで比較できます。';return;
 }
 const strict=$('arcAnalysisCohort').value==='strict';
 const {paired,rows}=methodPairedRows(report,strict);
 renderStageTransitions(report,rows);
 const source=report.source==='jrdb_result_mail'?'JRDB成績メール・JRA公式未照合':'JRA結果ページ参考照合';
 const oldest=report.completed?methodRangeDates(report.day,report.completed).at(-1):null;
 const period=isWeek?(oldest?oldest+'〜'+report.day:'未取得')+'｜取得 '+report.completed+'/'+report.requested+'日・保存あり '+report.withRecords+'日'+(report.stopped?'（未取得日あり・通信停止・未取得日は集計対象外）':report.completed<report.requested?'（未取得日あり）':'')+'。':day+'。';
 $('arcAnalysisStatus').textContent=period+' '+source+'。同一R '+rows.length+'R（全'+paired.length+'R中）。';
 if(!rows.length){
  $('arcAnalysisNotes').textContent='同じ条件で4方式を比較できる記録がありません。未集計は0%ではありません。';return;
 }
 const table=document.createElement('table');table.className='arc-method-table';
 const h=table.createTHead().insertRow();
 for(const title of ['方式','的中率','平均点','回収率','収支(円)']){
  const th=document.createElement('th');th.textContent=title;h.append(th);
 }
 const body=table.createTBody();
 for(const m of methodPlans){
  const v=methodMetric(rows,m),tr=body.insertRow(),name=tr.insertCell();
  name.textContent=m.label;
  if(m.adaptive){
   const note=el('small','可変 '+v.changed+'/'+v.n+'R','arc-method-changed');name.append(note);
  }
  const hit=tr.insertCell();hit.textContent=pct(v.hits/v.n*100);
  hit.append(el('small',v.hits+'/'+v.n+'R','arc-method-changed'));
  tr.insertCell().textContent=(v.points/v.n).toFixed(1);
  tr.insertCell().textContent=pct(v.returned/v.stake*100);
  const net=v.returned-v.stake,profit=tr.insertCell();
  profit.textContent=(net>0?'+':net<0?'−':'')+Math.abs(net).toLocaleString('ja-JP');
  if(net!==0)profit.className=net>0?'arc-method-positive':'arc-method-negative';
 }
 host.append(table);
 $('arcAnalysisNotes').textContent=strict?'実際に両段階で可変案が保存されたRの比較。比較対象以外のRは含めません。':
  'ARCは前情・直前それぞれの可変案優先方式。可変案がないRは同段階のJRDB原案を使用し、可変案数を明示します。独立した新予想ではありません。';
}
function validateMailResultComparison(b,day){
 if(b?.version!=='arc-mail-result-comparison-v1'||b.date!==day||b.source!=='jrdb_result_mail'||
    b.researchOnly!==true||b.officialJraVerified!==false||b.settlementReady!==false||
    b.actualPurchase!==false||b.changesExistingReceipts!==false||b.newJrdbRequests!==0||
    !Array.isArray(b.races)||b.races.length>36||!b.savedCounts||
    mailStages.some(s=>!Number.isInteger(b.savedCounts[s])||b.savedCounts[s]<0||b.savedCounts[s]>36))throw Error();
 const seen=new Set();
 for(const r of b.races){
  if(!checkedMailRow(r)||seen.has(r.track+'|'+r.race))throw Error();
  seen.add(r.track+'|'+r.race);
 }
 if(mailStages.some(s=>b.races.filter(r=>r[s]!==null).length!==b.savedCounts[s]))throw Error();

 return b;
}
$('arcAnalysisCohort').onchange=()=>{if(methodScope!=='week'||methodWeek)renderMethodAnalysis();};
$('arcAnalysisDay').onclick=()=>{
 if(methodScope!=='week')return;
 methodRequest++;methodScope='day';setMailButtons(false);renderMethodAnalysis();
};
function methodRangeDates(day,limit){
 const dates=[];
 if(!validDay(day)||day>today||Date.parse(today)-Date.parse(day)>366*86400000)return dates;
 for(let i=0;i<Math.min(limit,365);i++){
  const date=new Date(Date.parse(day)-i*86400000).toISOString().slice(0,10);
  if(Date.parse(today)-Date.parse(date)<=366*86400000)dates.push(date);
 }
 return dates;
}
$('arcAnalysisTarget').onchange=()=>{
 const value=Number($('arcAnalysisTarget').value);
 // Shrinking a live report would silently drop already observed dates. Use the
 // one-day button to reset it, then select a smaller range deliberately.
 if(!methodRangeTargets.includes(value)||(methodScope==='week'&&methodWeek&&
    methodRangeDates(methodWeek.day,value).length<methodWeek.requested)){
  $('arcAnalysisTarget').value=String(methodTarget);
  $('arcAnalysisRangeCoverage').textContent='期間を短くする場合は「選択日」に戻ってから目標期間を選び直してください。';
  return;
 }
 methodTarget=value;renderMethodAnalysis();
};
async function loadMethodRange(extend,batch=7){
 const day=$('day').value;
 if($('arcAnalysisWeek').disabled)return;
 if(!validDay(day)||day>today||Date.parse(today)-Date.parse(day)>366*86400000){
  $('arcAnalysisStatus').textContent='過去366日以内の開催日を選択してください。';return;
 }
 const previous=extend&&methodScope==='week'&&methodWeek?.day===day?methodWeek:null;
 if(extend&&!previous)return;
 const goal=methodRangeDates(day,methodTarget);
 const size=extend&&batch===28&&previous.completed===previous.requested?28:7;
 const limit=Math.min(goal.length,previous?(previous.completed<previous.requested?previous.requested:previous.requested+size):7);
 const dates=methodRangeDates(day,limit);
 let rows=previous?[...previous.rows]:[],completed=previous?.completed||0,withRecords=previous?.withRecords||0,stopped=false;
 if(completed>=dates.length)return;
 // One request at a time. No subsequent batch without a new intentional click.
 const seq=++methodRequest;
 methodScope='week';methodWeek=previous;renderMethodAnalysis();
 setMailButtons(true);
 try{
  for(const date of dates.slice(completed,completed+size)){
   if(seq!==methodRequest||$('day').value!==day)return;
   $('arcAnalysisStatus').textContent='JRDB成績メールで集計中 '+completed+'/'+goal.length+'日（今回 '+dates.length+'日まで）…';
   let result;
   // Reuse the already verified response for the selected date; never merge JRA with mail source.
   if(date===day&&methodDay?.day===day&&methodDay.source==='jrdb_result_mail'){
    result=methodDay.rows;
   }else{
    const response=await fetch('/api/owner-mail-result-comparison?date='+encodeURIComponent(date),{
     credentials:'same-origin',cache:'no-store',headers:{'X-Keiba-Request':'private','Accept':'application/json'}});
    if(seq!==methodRequest||$('day').value!==day)return;
    if(!response.ok)throw Error();
    const data=validateMailResultComparison(await response.json(),date);
    if(seq!==methodRequest||$('day').value!==day)return;
    result=data.races;
   }
   completed++;if(result.length)withRecords++;
   rows.push(...result.map(r=>({...r,reviewDay:date}))); // keep race identity across days
  }
 }catch(_){stopped=true;}
 finally{
  if(seq===methodRequest&&$('day').value===day){
   methodWeek={day,source:'jrdb_result_mail',rows,requested:dates.length,completed,withRecords,start:dates[dates.length-1],stopped};
   setMailButtons(false);renderMethodAnalysis();
   if(stopped)$('arcAnalysisNotes').textContent+=' 読み取れなかった日は集計対象外です。未取得日を再開する場合は手動で押してください。';
  }
 }
}
$('arcAnalysisWeek').onclick=()=>loadMethodRange(false);
$('arcAnalysisExtend').onclick=()=>loadMethodRange(true);
$('arcAnalysisExtend28').onclick=()=>loadMethodRange(true,28);

async function loadMailResultComparison(){
 const day=$('day').value;
 resetMailReference();const seq=mailReviewRequest;
 if(!validDay(day)||day>today||Date.parse(today)-Date.parse(day)>366*86400000){
  setMailStatus('過去366日以内の開催日を選択してください。');return false;
 }
 setMailButtons(true);setMailStatus('JRDB成績メールと固定済み予想を照合中…');
 try{
  const res=await fetch('/api/owner-mail-result-comparison?date='+encodeURIComponent(day),{
   credentials:'same-origin',cache:'no-store',headers:{'X-Keiba-Request':'private','Accept':'application/json'}});
  if(seq!==mailReviewRequest||day!==$('day').value)return false;
  if(!res.ok){setMailStatus('成績メール照合を確認できません。GAS対応版の有効化を確認してください。');return false;}
  const b=await res.json();
  if(seq!==mailReviewRequest||day!==$('day').value)return false;
  validateMailResultComparison(b,day);
  if(!b.races.length){renderMailStageArchiveCoverage(b.races,b.savedCounts,true);setMailStatus('この日の発走前固定記録はありません。後から作成はしません。');return true;}
  paintMailReview(b.races,b.savedCounts,'jrdb_result_mail',true);
  setMailStatus('JRDB成績メールで参考照合。成績未受信・返還等は保留。正式なJRA照合ではありません。');
  return true;
 }catch(_){if(seq===mailReviewRequest)setMailStatus('成績メール照合を確認できませんでした。保存記録は変更しません。');return false;}
 finally{if(seq===mailReviewRequest)setMailButtons(false);}
}
$('arcMailResultReview').onclick=loadMailResultComparison;
function autoMailReference(day){
 if($('arcMailReferencePanel').getAttribute('data-auto-mail-reference')!=='1'||
    automaticReferenceStopped||!validDay(day)||day>today||Date.parse(today)-Date.parse(day)>366*86400000||
    mailReviewDays.has(day)||$('arcMailReview').disabled||document.visibilityState==='hidden')return;
 mailReviewDays.add(day);
 return loadMailResultComparison().then(ok=>{
  if(!ok&&!mailReviewStopped&&$('day').value===day&&!$('arcMailReview').disabled&&Date.parse(today)-Date.parse(day)<=7*86400000)
   return $('arcMailReview').onclick();
 });
}
function resetArchiveReview(){
 archiveReviewRequest++;
 archiveCheckRequest++;
 archiveCheckButton.disabled=false;
 archiveCheckResult.textContent='';
 $('archive79Review').disabled=false;
 $('archive79Status').textContent='';
}
$('archive79Review').onclick=async()=>{
 const day=$('day').value, compact=day.replaceAll('-',''), output=$('archive79Status');
 const seq=++archiveReviewRequest;
 if(!validDay(day)||day>today||Date.parse(today)-Date.parse(day)>7*86400000){
  output.textContent='本日から7日前までの開催日を選んでください。';return;
 }
 const button=$('archive79Review');
 button.disabled=true;
 let offset=0, total=null, compared=0, pending=0, returned=0, pendingStake=0, refund=0;
 let revision=null;
 let hits=0, comparedStake=0;
 const validStake=(yen,races)=>Number.isSafeInteger(yen)&&yen%100===0&&
  yen>=races*100&&yen<=races*4800;
 let refundRacePayout=0;
 output.textContent='サーバーの発走前記録を確認中…';
 try{
  while(true){
   const query='date='+compact+'&offset='+offset+(revision?'&revision='+revision:'');
   const response=await fetch('/api/owner-research79-archive-review?'+query,
    {credentials:'same-origin',cache:'no-store',headers:{'X-Keiba-Request':'private','Accept':'application/json'}});
   const batch=await response.json();
   if(seq!==archiveReviewRequest||day!==$('day').value)return;
   if(!response.ok){
    if(batch.archiveEnabled===false){output.textContent='79点予想のサーバー保存は無効です。';return;}
    if(!offset&&response.status===409&&batch.code==='archive_races_not_started'){
     output.textContent='保存したレースの発走予定時刻を過ぎてから照合できます。';return;
    }
    if(response.status===409&&batch.code==='archive_changed'){
     output.textContent='照合中に保存記録が変わりました。もう一度、最初から照合してください。';return;
    }
    throw Error();
   }
   const count=batch.archiveRaceCount, size=batch.batchRaceCount;
   if(batch.version!=='owner-research79-archive-reference-batch-1'||batch.date!==compact||
      typeof batch.archiveRevision!=='string'||!(/^[0-9a-f]{64}$/).test(batch.archiveRevision)||
      (revision!==null&&batch.archiveRevision!==revision)||
      batch.offset!==offset||!Number.isInteger(count)||count<offset||count>36||
      (total!==null&&total!==count)||size!==Math.min(4,count-offset)||
      !Number.isInteger(batch.comparedRaces)||batch.comparedRaces<0||batch.comparedRaces>size||
      batch.pendingRaces!==size-batch.comparedRaces||
      !Number.isInteger(batch.candidateHitRaces)||batch.candidateHitRaces<0||batch.candidateHitRaces>batch.comparedRaces||
      !validStake(batch.pendingStakeYen,batch.pendingRaces)||
      !validStake(batch.comparedStakeYen,batch.comparedRaces)||
      batch.batchFixedStakeYen!==batch.pendingStakeYen+batch.comparedStakeYen||
      !['denied','available_or_unchecked'].includes(batch.officialSourceAccess)||
      !Number.isSafeInteger(batch.displayedRefundYen)||batch.displayedRefundYen<0||
      batch.displayedRefundYen>batch.pendingStakeYen||
      (batch.refundRaceCandidatePayoutYen!==undefined&&
       (!Number.isSafeInteger(batch.refundRaceCandidatePayoutYen)||batch.refundRaceCandidatePayoutYen<0))||
      (batch.comparedRaces===0?batch.candidateReturnedYen!==null:
        !Number.isSafeInteger(batch.candidateReturnedYen)||
        batch.candidateReturnedYen<batch.candidateHitRaces*100||
        (!batch.candidateHitRaces&&batch.candidateReturnedYen!==0))||
      batch.nextOffset!==(offset+size<count?offset+size:null)||batch.settlementReady!==false||
      batch.officialJraVerified!==false||batch.officialRoiPercent!==null)throw Error();
   revision=batch.archiveRevision;
   total=count; compared+=batch.comparedRaces; pending+=batch.pendingRaces;
   hits+=batch.candidateHitRaces; comparedStake+=batch.comparedStakeYen;
   returned+=batch.candidateReturnedYen||0; pendingStake+=batch.pendingStakeYen; refund+=batch.displayedRefundYen;
   refundRacePayout+=batch.refundRaceCandidatePayoutYen||0;
   offset+=size;
   output.textContent=count===0?'この日のサーバー保存記録は0Rです。':
    '保存'+count+'R中 '+offset+'R確認｜参考照合 '+compared+'R・参考払戻 '+
    (compared?yen(returned):'未集計')+'｜返還・結果待ち '+pending+'R（仮想投資 '+yen(pendingStake)+'）'+(refund?'｜JRA返還表示からの参考返還 '+yen(refund):'');
   if(compared)output.textContent+='｜照合分のみ 一致 '+hits+'/'+compared+'R・仮想投資 '+
    yen(comparedStake)+'・参考収支 '+yen(returned-comparedStake)+'・参考回収率 '+
    (100*returned/comparedStake).toFixed(1)+'%';
   if(refundRacePayout)output.textContent+='｜返還対象レースの参考払戻 '+yen(refundRacePayout);
   if(batch.officialSourceAccess==='denied'){
    automaticReferenceStopped=true;
    output.textContent+='｜JRA公式サイトがサーバー取得を拒否｜残り '+(count-offset)+'R未照合';
    break;
   }
   if(batch.nextOffset===null)break;
  }
 }catch(_){
  if(seq===archiveReviewRequest)output.textContent=offset?output.textContent+'。残りの照合は未完了です。':
   '保存記録またはJRA結果を取得できませんでした。';
 }finally{if(seq===archiveReviewRequest)button.disabled=false;}
};
const automaticReferenceDays=new Set();
let automaticReferenceStopped=false;
function autoReviewArchive(day){
 // Only configured owner storage, elapsed days, one pass per date and page.
 // A denied public source stops all subsequent automatic attempts on this page.
 if($('arcReferencePanel').getAttribute('data-auto-reference')!=='1'||
    automaticReferenceStopped||!validDay(day)||day>=today||
    Date.parse(today)-Date.parse(day)>7*86400000||
    automaticReferenceDays.has(day)||$('archive79Review').disabled)return;
 automaticReferenceDays.add(day);
 return $('archive79Review').onclick();
}
const dayOfWeek=new Date(today+'T12:00:00Z').getUTCDay();
function updateDateNavigation(){
 const day=$('day').value;
 const suffix=validDay(day)?'?date='+encodeURIComponent(day)+(JRA_TRACKS.has(resultTrack)?'&track='+encodeURIComponent(resultTrack)+(resultRace?'&race='+resultRace:''):''):'';
 $('arcResultForecastLink').href='/owner-preday-forecast'+suffix;
 $('arcResultCurrentLink').href='/owner-100yen-review'+suffix;
}
$('day').value=fromForecast||recentWeekendDate(dayOfWeek===6?6:0);
showFactorOutcomeHistory($('day').value);
 showDrawOutcomes($('day').value);showBodyOutcomes($('day').value);showPaddockOutcomes($('day').value);showPedigreeOutcomes($('day').value);showStaffCohortOutcomes($('day').value);showRotationCohortOutcomes($('day').value);renderIntegratedStudy($('day').value);
updateDateNavigation();
$('day').onchange=(event)=>{
 resultTrack=null;resultRace=0;updateDateNavigation();
 resultReportsRequest++;resultReportsButton.disabled=false;
 $('jraResultReportsStatus').textContent='';
 $('jraResultReportLinks').replaceChildren();
 request++;resetArchiveReview();resetMailReference();$('load').disabled=false;clear();
 $('status').textContent='開催日を選んで確認してください。';
 clearPreliminary();clearJraCandidate();
 // A native date selection loads the existing read-only review directly.
 // Programmatic reset (weekend shortcuts) still delegates to one explicit load.
 if(event?.type==='change'&&validDay($('day').value))return $('load').onclick();
};
function chooseRecentWeekend(weekday){
 $('day').value=recentWeekendDate(weekday);
 $('day').onchange();
 $('load').onclick();
}
$('recentSaturday').onclick=()=>chooseRecentWeekend(6);
$('recentSunday').onclick=()=>chooseRecentWeekend(0);
$('load').onclick=async()=>{
 const seq=++request,day=$('day').value,button=$('load');updateDateNavigation();clear();
 if(!validDay(day)){
  $('status').textContent='開催日を選択してください。';return;}
 button.disabled=true;$('status').textContent='本人用の固定済み予想を確認中…';
 try{
  const {body,signed,serverArchived}=await readReport(day);
  if(seq!==request||$('day').value!==day)return;
  if(!body.available){
   $('accuracyCoverage').textContent='この日の精度検証は未集計です。';
   showResearch79Index(day);
   $('status').textContent='正式収支用の固定記録は未登録または未確認です。保存済み参考予想の仮想収支は別枠で表示します。';
   return;
  }
  draw(body.review,day,signed);
  showResearch79Index(day);
  $('status').textContent=serverArchived?
   '非公開サーバーに保存した署名付き研究記録。公式発走時刻と結果は未照合・実購入ではありません。':
   signed?
    '端末内のサーバー署名付き研究記録。別端末への永続保存とは異なります。公式発走時刻と結果は未照合・実購入ではありません。':
    '保存済みのプレビューを読み込みました。発走前の独立監査・公式結果は未接続です。';
 }catch(_){if(seq===request)$('status').textContent='安全な集計ができませんでした。予想・購入記録には影響しません。';}
 finally{if(seq===request){button.disabled=false;Promise.resolve(autoReviewArchive(day)).finally(()=>{if(seq===request)autoMailReference(day);});}}
};
// Review only already frozen research records. Opening may initiate one
// bounded public result comparison for an elapsed signed day, never a paid
// JRDB call, forecast generation, purchase or storage write.
if(document.visibilityState!=='hidden')$('load').onclick();
})();"""

# Approved result navigation; preserve read-only review semantics.
CSS += ".arc-result-win5{display:inline-flex;align-items:center;min-height:44px;padding:0 8px;color:#a8dfff}.arc-owner-bottom a[aria-current=page]{box-shadow:inset 0 0 12px #248bff66;text-shadow:0 0 8px #79caff}"

# Compact, reference-aligned result card; only verified results populate values.
CSS += """
.arc-total{border:1px solid #4ba995;border-radius:13px;background:radial-gradient(ellipse at 90% 0%,#16474b 0,transparent 54%),linear-gradient(150deg,#0e292f,#081825);padding:12px}
.arc-total h2{font-size:18px;margin-bottom:0}
.arc-total .summary{grid-template-columns:repeat(2,minmax(0,1fr));gap:0}
.arc-total .stat,.arc-total .stat:first-child{padding:7px 5px;background:transparent;border:0;border-radius:0;min-width:0}
.arc-total .stat:first-child{padding:0 5px 8px;border-bottom:1px solid #456375}
.arc-total .stat:first-child small{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}
.arc-total .stat:first-child strong{font-size:clamp(32px,9.4vw,48px);line-height:1.25;letter-spacing:-.035em}
.arc-total .stat:not(:first-child){border-bottom:1px solid #39586a}
.arc-total .stat:nth-last-child(-n+2){border-bottom:0}
.arc-total .stat:nth-child(2n+1):not(:first-child){border-left:1px solid #39586a;padding-left:11px}
.arc-total .stat strong{font-size:clamp(17px,5.2vw,25px);line-height:1.4}
.arc-total .stat small{font-size:11px;line-height:1.4}
.arc-total .arc-profit-positive strong{color:#77f0a5}
.arc-total .arc-profit-negative strong{color:#ff969f}
.arc-total #coverage{font-size:11px;margin:5px 0 0}
.arc-race-results{background:none;border:0;padding:0;margin:10px 0}
.arc-result-tracks{gap:6px;margin-bottom:4px}
.arc-result-tracks button{min-height:44px;min-width:56px;flex:1 1 0%}
.arc-compact-results{border:1px solid #45647e;border-collapse:separate;border-spacing:0;border-radius:10px;overflow:hidden;background:#0c1b2b;table-layout:fixed}
.arc-compact-results th,.arc-compact-results td{padding:7px 4px;text-align:center;font-size:clamp(11px,3.4vw,15px);white-space:normal;overflow-wrap:anywhere;border-bottom:1px solid #324c63;border-right:1px solid #324c63}
.arc-compact-results th{background:#1b3249;font-size:12px;color:#deedfb}
.arc-compact-results th:first-child{width:20%}.arc-compact-results th:nth-child(2){width:29%}.arc-compact-results th:nth-child(3){width:22%}.arc-compact-results th:last-child{width:29%}
.arc-compact-results th:last-child,.arc-compact-results td:last-child{border-right:0;text-align:right;padding-right:7px}
.arc-compact-results tr:last-child td{border-bottom:0}
.arc-result-hit{color:#82e9a6;font-weight:800}.arc-result-miss{color:#ff9ca5;font-weight:800}.arc-result-pending{color:#b9c9db}
.arc-paddock-effect{padding:11px;margin:10px 0}.arc-paddock-effect h2{margin-bottom:8px}
.arc-paddock-row{display:flex;justify-content:space-between;align-items:center;gap:8px;padding:6px 0;border-top:1px solid #365473;font-size:13px}.arc-paddock-row strong{color:#c2d1e1}
.arc-paddock-effect p{margin:5px 0 0;font-size:11px}
@media(max-width:360px){.arc-result-tracks button{min-width:56px;padding:5px 3px}.arc-total .stat small{font-size:10px}}
"""

# Reference comparison layout: empty tracks indicate missing evidence, never zero percent.
CSS += """
.arc-paddock-row{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:5px 8px;padding:9px 0;border-top:0}
.arc-paddock-row strong{white-space:nowrap;font-size:13px}
.arc-paddock-track{grid-column:1/-1;height:14px;border-radius:6px;border:1px dashed #587790;background:#0a1829}
.arc-paddock-effect p{line-height:1.6}
.arc-date-strip #load,.arc-date-strip input{min-height:44px}
.arc-owner-bottom a:nth-child(1)::before{content:'⌂'}.arc-owner-bottom a:nth-child(2)::before{content:'☷'}
.arc-owner-bottom a[aria-current=page]{background:linear-gradient(180deg,#1769bd,#103b72);color:#fff;box-shadow:inset 0 0 0 1px #69bfff,0 0 10px #268cff66}
main{padding-bottom:calc(104px + env(safe-area-inset-bottom,0px))}
"""

# Accessible, visible date shortcuts above the result card.
CSS += ".weekend-actions{gap:6px;margin:2px 0 4px}.weekend-actions button{margin:0;min-height:44px;padding:6px 4px;background:#173b60;border:1px solid #5187b3;color:#e7f4ff;border-radius:8px}.weekend-actions button:focus-visible{outline:2px solid #9bd8ff;outline-offset:2px}"

# Missing fixed records are visible without inventing a scheduled race or settlement.
CSS += ".arc-result-scope{caption-side:top;padding:5px 3px;color:#b7cde0;font-size:11px;text-align:left;line-height:1.5}.arc-result-unrecorded td{background:#101d2d;color:#a5b9cc}.arc-result-unrecorded td:nth-child(3){font-size:clamp(10px,3vw,12px)}"

# The selected R is navigation only; every recorded and unconfirmed row remains visible.
CSS += ".arc-result-race-picker:not([hidden]){display:flex;align-items:center;gap:8px;margin:4px 0;color:#c9e0f5}.arc-result-race-picker select{min-height:44px;min-width:88px;border:1px solid #5187b3;background:#173b60;color:#e7f4ff;border-radius:8px;padding:4px 8px}.arc-compact-results tr[aria-current=true] td{background:#244c70;box-shadow:inset 0 2px #69bfff,inset 0 -2px #69bfff}"

# Reference design refresh: no fabricated settlement or paddock metrics.
CSS += "\n/* ARC OWNER reference layout: compact iPhone dashboard, same safe data. */\nbody{background:radial-gradient(ellipse at 50% -18%,#193853 0,transparent 48%),#050d17;color:#edf7ff;font:15px/1.45 -apple-system,BlinkMacSystemFont,\"Hiragino Sans\",system-ui,sans-serif}\nmain{padding:8px 9px calc(86px + env(safe-area-inset-bottom,0px))}\n.arc-owner-brand{gap:4px;min-height:66px;padding:4px 10px 8px;border:0;border-bottom:1px solid #334d66;border-radius:0;background:linear-gradient(110deg,#07101c,#0a1729 75%,#07101c)}\n.arc-owner-brand>div{min-width:0;text-align:center}.arc-owner-brand strong{font-size:clamp(24px,6.9vw,38px);line-height:1.05;font-weight:900;letter-spacing:.02em;text-shadow:0 0 5px #87d1ff,0 0 15px #187bff}\n.arc-owner-brand small{font-size:10px;letter-spacing:.34em;line-height:1.3;color:#e0f1ff;margin-top:3px}\n.arc-horse-mark{width:62px;height:44px;flex:0 1 62px;filter:drop-shadow(0 0 7px #319bff)}\n.arc-owner-brand>span{padding:6px 10px;min-width:51px;text-align:center;font-size:15px;font-weight:800;letter-spacing:.1em;border-radius:8px;background:#0c2542;box-shadow:inset 0 0 12px #2884d82e}\n.arc-date-strip{margin:8px 0;padding:7px 9px;min-height:48px;border:1px solid #344b62;border-radius:10px;background:linear-gradient(160deg,#101e2c,#071420);font-size:clamp(15px,4vw,19px);box-shadow:0 2px 5px #0005}\n.arc-owner-bottom{padding:5px 8px calc(6px + env(safe-area-inset-bottom,0px));gap:6px;background:linear-gradient(180deg,#0a1826,#050b13);border:1px solid #334b60;border-bottom:0;border-radius:14px 14px 0 0;box-shadow:0 -3px 16px #02080c99}\n.arc-owner-bottom a{font-size:12px;line-height:1.1;min-height:52px;gap:3px}.arc-owner-bottom a::before{font-size:23px;line-height:1}\n.arc-owner-bottom a[aria-current=page]{color:#77ceff;background:radial-gradient(ellipse at center,#17548e 0,#0a1b2c 76%);box-shadow:none;text-shadow:0 0 11px #41adff}\n\n.arc-owner-brand>span{background:#0b2a28;border-color:#63d69a;color:#a7f2be;box-shadow:inset 0 0 10px #41af7750}\n.arc-date-strip input{padding:5px;font-size:14px}.arc-date-strip label{font-size:12px}.arc-date-strip #load{padding:5px 8px;font-size:13px;border-radius:7px}.arc-result-win5{padding:0 2px;font-size:11px}\n.arc-review-state{font-size:10px;line-height:1.3;margin:3px 0;color:#c2d6e6}#status{font-size:11px;line-height:1.4;margin:2px 0}\n.arc-total{position:relative;overflow:hidden;isolation:isolate;margin:8px 0 12px;padding:12px 12px 9px;border:1px solid #63d9ac;border-radius:10px;background:radial-gradient(ellipse at 90% 13%,#1c647063,transparent 55%),linear-gradient(140deg,#0d2c31,#081821 65%);box-shadow:inset 0 0 16px #26ab8038,0 2px 10px #0006}\n.arc-total h2{position:relative;font-size:17px;letter-spacing:.02em;line-height:1.4;margin:0 0 5px}\n.arc-hero-horse{position:absolute;z-index:-1;right:9px;top:7px;width:clamp(90px,30vw,140px);height:80px;opacity:.45;filter:drop-shadow(0 0 12px #6ac6ef);pointer-events:none}\n.arc-total .stat:first-child{padding:3px 1px 8px}.arc-total .stat:first-child strong{font-size:clamp(31px,10.6vw,53px);line-height:1.18;letter-spacing:-.04em;font-weight:900;text-shadow:0 0 10px #0d6f5755}\n.arc-total .stat:not(:first-child){padding:6px 1px 7px}.arc-total .stat:nth-child(2n+1):not(:first-child){padding-left:10px}\n.arc-total .stat strong{font-size:clamp(17px,5.15vw,25px);line-height:1.3;font-weight:850}.arc-total .stat small{font-size:10px;line-height:1.4;color:#cae3ed}\n.arc-total .arc-profit-positive strong{color:#72f59b}.arc-total .arc-profit-negative strong{color:#ff9da4}.arc-total #coverage{font-size:10px}\n.arc-result-tracks{display:flex;gap:5px;margin:5px 0 8px}.arc-result-tracks button{flex:1 1 0;min-width:0;min-height:44px;padding:8px 4px;margin:0;background:linear-gradient(#20374e,#102234);border:1px solid #526c84;color:#f0f7ff;font-size:clamp(14px,4.5vw,20px);border-radius:8px}\n.arc-result-tracks button[aria-pressed=true]{background:linear-gradient(#178cff,#0753bc);border-color:#83d4ff;box-shadow:inset 0 0 9px #62baff44,0 0 8px #2385f044}\n.arc-result-race-picker:not([hidden]){font-size:12px;margin:0 0 4px}.arc-result-race-picker select{max-width:102px;font-size:12px}\n.arc-compact-results{border:1px solid #466079;border-radius:9px;background:#0a1723}\n.arc-compact-results th{font-size:12px;background:linear-gradient(#253b4e,#152836)}\n.arc-compact-results td{font-size:clamp(11px,3.5vw,16px);padding:6px 3px}\n.arc-compact-results td:first-child{font-weight:800}.arc-compact-results td:nth-child(2){font-weight:800;color:#eff8ff}.arc-compact-results th:first-child{width:15%}.arc-compact-results th:nth-child(2){width:32%}.arc-compact-results th:nth-child(3){width:23%}.arc-compact-results th:last-child{width:30%}\n.arc-result-hit{color:#83efa1}.arc-result-miss{color:#ffa0a6}.arc-result-unrecorded td:nth-child(2){color:#a5b9cc}\n.arc-paddock-effect{border:1px solid #3d6386;background:linear-gradient(145deg,#10273d,#081521);border-radius:10px;padding:11px;margin:11px 0}\n.arc-paddock-effect h2{font-size:17px;border-left:5px solid #39bafa;padding-left:8px;padding-bottom:5px;border-bottom:1px solid #35536d}\n.arc-paddock-row{grid-template-columns:minmax(0,1fr) auto;gap:5px 8px;padding:6px 0;font-size:12px}\n.arc-paddock-track{height:15px;background:#19354e;border:1px dashed #6e8aa1;border-radius:5px}\n.arc-paddock-effect p{font-size:10px;color:#adbfd0}\n@media(max-width:350px){.arc-owner-brand strong{font-size:22px}.arc-horse-mark{width:49px;flex-basis:49px}.arc-date-strip{gap:4px}.arc-date-strip label{font-size:10px}.arc-date-strip input{font-size:12px}.arc-result-win5{font-size:10px}}\n"

CSS += "\n.arc-horse-mark{width:88px;height:44px;flex:0 1 88px;min-width:46px;object-fit:contain;filter:drop-shadow(0 0 5px #319bff88)}\n@media(max-width:350px){.arc-horse-mark{width:68px;flex-basis:68px;height:39px}}\n.arc-hero-horse{object-fit:contain;opacity:.40;filter:drop-shadow(0 0 12px #6ac6ef)}\n"

CSS += """
.arc-mail-review-table{table-layout:fixed;font-size:12px;margin:8px 0;width:100%}.arc-mail-review-table th,.arc-mail-review-table td{white-space:normal;overflow-wrap:anywhere;padding:6px 4px;text-align:right}.arc-mail-review-table th:first-child,.arc-mail-review-table td:first-child{text-align:left;width:32%}.arc-mail-bar-fill{display:block;height:100%;background:linear-gradient(90deg,#2576c5,#7bddff);border-radius:5px}.arc-paddock-effect #arcMailReview{min-height:44px;margin:8px 0}.arc-paddock-effect #arcMailDetails{margin:8px 0;padding:8px}
"""

CSS += "#arcReferenceHero[hidden],#arcOfficialHero[hidden],#arcOfficialHeroRefresh[hidden]{display:none!important}.arc-reference-hero-controls{display:flex;align-items:center;gap:7px;margin:8px 0 5px;position:relative}.arc-reference-hero-controls label{font-size:11px;white-space:nowrap}.arc-reference-hero-controls select{min-height:44px;min-width:0;flex:1;border:1px solid #69a3b4;border-radius:6px;background:#112e39;color:#e9f8ff;padding:5px;font-size:12px}.arc-total #arcReferenceHeroCoverage,.arc-reference-hero-note{font-size:11px;line-height:1.45;margin:5px 0}.arc-total #arcReferenceHeroRefresh,.arc-total #arcOfficialHeroRefresh{min-height:44px;margin:5px 0 0;background:#173c51;color:#e5f7ff;border:1px solid #6ba3bf;border-radius:8px}"

CSS += "\n.arc-result-mail-button{width:100%;min-height:44px;margin:3px 0 9px;border-radius:8px;background:#14364d;color:#e6f7ff;border:1px solid #5d9ab9;font-weight:750}"

CSS += """
#arcMailResultReview[hidden]{display:none!important}
.arc-total .arc-hit-stat .arc-hit-count{display:block;font-size:12px;line-height:1.25;white-space:nowrap;font-weight:700;color:#c6deed}
.arc-total .arc-hit-stat .arc-hit-rate{white-space:nowrap}
.arc-method-controls{display:grid;grid-template-columns:1fr 1fr;gap:6px;margin:6px 0}
.arc-method-controls button{min-height:44px;margin:0;padding:5px;font-size:13px;border-radius:7px;border:1px solid #52728d;background:#142c46}
.arc-method-controls #arcAnalysisExtend:only-of-type{grid-column:1/-1}
#arcAnalysisExtend[hidden],#arcAnalysisExtend28[hidden]{display:none!important}
.arc-method-controls button[aria-pressed=true]{background:linear-gradient(#1785ea,#0753b4);border-color:#82cfff}
.arc-method-filter{display:flex;align-items:center;gap:6px;margin:6px 0}
.arc-method-filter label{font-size:11px;white-space:nowrap}
.arc-method-filter select{min-height:44px;min-width:0;flex:1;background:#102638;color:#e6f3ff;border:1px solid #52728d;border-radius:6px;padding:4px;font-size:12px}
.arc-failure-details{margin:8px 0;border:1px solid #34566e;border-radius:8px;padding:10px}.arc-failure-details summary{font-weight:750;cursor:pointer;min-height:32px}.arc-failure-detail-row{border-top:1px solid #34566e;padding:7px 0}.arc-failure-detail-row p{margin:3px 0;overflow-wrap:anywhere}.arc-failure-row{border-top:1px solid #34566e;padding:8px 0}.arc-failure-row p{margin:3px 0;overflow-wrap:anywhere}.arc-failure-row strong{color:#f2d187}
.arc-method-table{table-layout:fixed;width:100%;font-size:clamp(9px,3.05vw,13px);margin:6px 0;border:1px solid #34566e}
.arc-method-table th,.arc-method-table td{padding:6px 2px;text-align:right;overflow-wrap:anywhere;vertical-align:top}
.arc-method-table th:first-child,.arc-method-table td:first-child{width:24%;text-align:left;font-weight:750}
.arc-method-table th:nth-child(2){width:21%}.arc-method-table th:nth-child(3){width:12%}.arc-method-table th:nth-child(4){width:19%}.arc-method-table th:nth-child(5){width:24%}
.arc-method-table td:nth-child(2),.arc-method-table td:nth-child(3),.arc-method-table td:nth-child(4){white-space:nowrap}
.arc-method-table .arc-method-changed{display:block;font-size:9px;color:#b9d6e9;line-height:1.3;white-space:nowrap}
.arc-method-positive{color:#79eeb0}.arc-method-negative{color:#ffadb3}
"""

CSS += """
.arc-integrated-table table{table-layout:fixed;width:100%;font-size:clamp(11px,3.3vw,14px)}
.arc-integrated-table th,.arc-integrated-table td{padding:7px 3px;text-align:center;white-space:normal;overflow-wrap:anywhere}
.arc-integrated-table th:first-child,.arc-integrated-table td:first-child{width:43%;text-align:left}
#integratedStudyStatus,#integratedStudyPanel p{font-size:12px;line-height:1.55}
#integratedStudyRaceDetail summary{min-height:44px;display:list-item;padding:12px 0;box-sizing:border-box}
"""

CSS += "\n#arcMailRows tr[hidden]{display:none!important}.arc-mail-race-link{display:flex;align-items:center;min-height:44px;font-size:12px;color:#a8dfff;overflow-wrap:anywhere}.arc-failure-detail-row .arc-mail-race-link{width:max-content;max-width:100%}"

CSS += "\n#arcFactorBandStudy summary{min-height:44px;padding:9px 0;overflow-wrap:anywhere}#arcFactorBandStudy .arc-factor-band-result{padding:3px 0 7px}#arcFactorBandStudy p{overflow-wrap:anywhere}"

CSS += "\n#arcFactorJointStudy summary{min-height:44px;padding:9px 0;overflow-wrap:anywhere}#arcFactorJointStudy p{overflow-wrap:anywhere}"

CSS += "\n#factorJointDailyPanel p{overflow-wrap:anywhere}#factorJointDailyPanel summary{min-height:44px;padding:9px 0}"

CSS += "\n#factorJointArchivePanel p,#factorJointArchivePanel summary{overflow-wrap:anywhere}#factorJointArchivePanel details summary{min-height:44px;padding:9px 0}"
