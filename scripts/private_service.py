"""Owner-authenticated WSGI connection console. Deploy behind verified HTTPS only.

Never serves repository files, writes data, or calls paid AI. Live JRDB requests
remain opt-in. The local runner binds loopback only and is not a public server.
"""
import base64
import hashlib
import hmac
import json
import logging
import os
import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from urllib.parse import parse_qs
from pathlib import Path
from arc_race_track_motion import SCENE_HTML, SCENE_CSS
from arc_owner_brand import horse_mark, HORSE_MARK_PNG, HORSE_MARK_SOURCE
from arc_owner_home_icon import HOME_ICON_SOURCE, HOME_ICON_PNG, with_home_icon
from owner_session_auth import (owner_credentials_match, session_cookie, session_cookie_valid,
                                new_login_form_csrf, login_form_csrf_valid)

from jrdb_private import (fetch_race_program, fetch_horse_entries,
                          fetch_training_analysis, fetch_main_workout_detail, fetch_recent_runs,
                          fetch_venue_conditions, fetch_prestart_body, fetch_finished_race_results,
                          fetch_finished_race_payoffs,
                          fetch_one_historical_day_training,
                          fetch_one_historical_day_finishes,
                          fetch_historical_race_program,
                          fetch_historical_venue_conditions, fetch_historical_runner_staff,
                          fetch_historical_finished_runners, JRDBError, approved_api_base)
from jrdb_evidence_readiness import audit_evidence_coverage, _valid_date
from jrdb_day_pipeline import inspect_day
from jrdb_day_review_gate import build_day_review_queue
from jrdb_day_factor_progress import summarize_day_factor_progress
from jrdb_day_materials_progress import summarize_day_materials
from jrdb_prestart_body import audit_prestart_body
from jrdb_main_workout_evidence import audit_main_workouts
from owner_training_source_crosscheck import crosscheck_training_sources
from owner_training_historical_index_check import compare_one_historical_training_day
from owner_body_one_evidence_preflight import body_one_evidence_preflight
from jrdb_day_pipeline_ui import HTML as DAY_PIPELINE_HTML, JS as DAY_PIPELINE_JS, CSS as DAY_PIPELINE_CSS
from jrdb_selected_race_readiness import selected_race_readiness
from jrdb_owner_day_research import owner_day_research
from jrdb_owner_auto_draft import (
    build_owner_auto_drafts, DAY_DRAFT_ISSUES,
    compact_hold_diagnostics, compact_factor_shortage_diagnostics,
    compact_missing_reason_diagnostics,
)
from owner_last_prestart_gate import (expire_undelivered_drafts,
                                      final_gate_failure_detail, same_archived_draft)
from owner_uncertain_recent_preview import preview_missing_recent_holds
from owner_held_tie_48_preview import preview_held_ties_48
from owner_training_source_delivery import observe_training_source_delivery
from owner_tky_training_index_study import tky_training_index_study
from owner_tky_arrow_formation_preview import preview_tky_arrow_formations
from owner_workout_index_order import (
    workout_index_order, workout_numeric_comparison, workout_single_index_comparison,
    unavailable as unavailable_workout_order,
)
from owner_workout_order_receipts import (issue_workout_locks, verify_workout_locks,
                                         WorkoutLockError)
from owner_factor_observation_receipts import (
    issue_factor_captures, verify_factor_captures, FactorCaptureError,
)
from owner_workout_order_provider_pairs import compare_workout_order_with_provider
from owner_workout_pair_receipts import (
    issue_workout_pair_observations, verify_workout_pair_observations,
)
from owner_workout_cross_band_receipts import (
    issue_cross_band_observations, verify_cross_band_observations,
)
from owner_ten_factor_contract import ten_factor_contract
from owner_live_formal_gate_shadow import live_formal_gate_shadow
from owner_recent_crossfeed_diagnostics import (
    recent_crossfeed_diagnostics, compact_recent_crossfeed_log,
)
from owner_isolated_factor_scores import (
    isolated_automatic_factor_scores, reconcile_factor_rosters_with_drafts,
)
from owner_seven_factor_coverage import seven_factor_research_coverage
from owner_score_reference import ScoreReferenceCache, seal_score_memo
from owner_prestart_material_reference import PrestartMaterialCache
from owner_comparable_factor_preview import preview_comparable_factor_holds
from owner_provisional_factor_preview import preview_provisional_seven_factors
from owner_runner_source_hints import observe_owner_runner_sources
from owner_day_source_passport import safe_owner_day_source_passport
from jrdb_owner_draft_materials import (
    observe_owner_draft_materials_isolated, unavailable as unavailable_draft_materials
)
from owner_auto_draft_receipts import seal_auto_research_drafts
from owner_auto_forecast_ui import (HTML as AUTO_FORECAST_HTML,
                                    JS as AUTO_FORECAST_JS,
                                    CSS as AUTO_FORECAST_CSS)
from owner_jvdata_hr_reference_ui import JS as JVDATA_HR_REFERENCE_JS
from jrdb_owner_day_ui import HTML as OWNER_DAY_HTML, JS as OWNER_DAY_JS, CSS as OWNER_DAY_CSS
from jrdb_history_pipeline import run_bounded_history_audit, HistoryFetchError
from owner_past_staff_sample import inspect_one_past_staff_sample
from owner_past_staff_batch import inspect_three_past_staff_samples
from owner_dse_update_diagnostic import audit_dse_update_fields
from owner_saturday_preflight import owner_saturday_config_preflight
from owner_optional_source_diagnostics import (
    safe_material_error_code, safe_context_error_code,
)
from owner_rebound_receipts import (
    issue_rebound_watch_receipts, verify_rebound_watch_receipts,
    compare_watched_winners, WatchReceiptError
)
from owner_rebound_provider_results import summarize_provider_watch_results
from owner_three_core_provider_results import compare_three_core_provider_results
from owner_five_core_provider_results import compare_five_core_provider_results
from owner_prestart_tse_review import compare_prestart_tickets, ProvisionalResultError
from owner_prestart_thj_review import compare_verified_prestart_thj
from owner_mail_reference_review import (configured as mail_reference_review_configured,
    review_mail_reference_batch, read_mail_result_comparison, read_allocation_readiness,
    MailReferenceUnavailable)
from owner_three_core_receipts import (
    issue_three_core_receipts, verify_three_core_receipts, CoreReceiptError
)
from owner_five_core_receipts import (
    issue_five_core_receipts, verify_five_core_receipts, FiveCoreReceiptError
)
from owner_research6_draft_receipts import (
    issue_research6_draft_receipts, verify_research6_draft_receipts,
    DraftReceiptError,
)
from owner_research79_archive_reference import (
    ArchiveReviewChanged, ArchiveReviewWaitingForStart, review_archived_reference_batch,
)
from owner_research79_archive import (
    research79_archive_enabled, save_research79_first, read_research79_day,
)
from owner_sparse_five_receipts import (
    issue_sparse_reference_receipts, verify_sparse_reference_receipts,
    SparseReferenceReceiptError,
)
from owner_staff_study_receipts import (
    issue_staff_study_receipt, verify_staff_study_receipts,
    StaffStudyReceiptError,
)
from jrdb_factor_preflight import audit_assessment_preflight
from jrdb_training_hypothesis import build_training_hints, summarize_training_hints
from jrdb_recent_hypothesis import build_recent_hints, summarize_recent_hints
from jrdb_position_observations import summarize_position_observations
from jrdb_dual_factor_readiness import summarize_dual_factor_readiness
from jrdb_coverage import audit_race_coverage, CoverageError
from jrdb_program_preview import normalize_program_rows, ProgrammeFormatError
from jrdb_race_context import audit_race_context, RaceContextError
from jrdb_race_day_gates import audit_race_day_checks
from jrdb_prestart_freshness import audit_prestart_freshness, FreshnessError
from jra_reference_compare import (compare_independent_race_snapshot,
                                   validate_single_manual_reference, ReferenceCompareError)
from research_planner import plan_race
from owner_revision_diagnostic import inspect_owner_revision
from research_batch_demo import build_demo_batch, render_batch_html, CSS as BATCH_DEMO_CSS
from research_validation_demo import build_validation_review, render_validation_html
from operator_factor_intake import validate_operator_factor_note
from manual_ticket_book import HTML as TICKET_HTML, JS as TICKET_JS, CSS as TICKET_CSS
from owner_pat_preparation import HTML as PAT_PREP_HTML, JS as PAT_PREP_JS
from jrdb_mail_local_import import HTML as MAIL_HTML, JS as MAIL_JS, CSS as MAIL_CSS
from jrdb_final_numbers_manual import HTML as NUMBERS_HTML, JS as NUMBERS_JS, CSS as NUMBERS_CSS
from jra_official_pdf_ui import HTML as JRA_PDF_HTML, JS as JRA_PDF_JS, CSS as JRA_PDF_CSS
from jra_web_card_workflow import HTML as WEB_CARD_HTML, JS as WEB_CARD_JS, CSS as WEB_CARD_CSS
from jra_official_pdf_discovery import discover_official_pdf_links, JRAIndexError
from jra_result_report_links import discover_result_report_links, ResultReportError
from jra_prestart_card_candidate import (
    probe_prestart_card, validate_racecard_url, JraPrestartCardError
)
from jra_card_link_resolver import resolve_racecard_link, JraLinkResolutionError
from jra_advance_programme_reference import (
    probe_advance_programme, AdvanceProgrammeError
)
from jra_official_result_probe import (
    probe_official_result_page, JraPublicProbeError, JraRefundReviewRequired,
    JraSourceAccessDenied,
    _safe_identity as validate_jra_result_identity
)
from jra_result_link_resolver import (
    resolve_result_link, resolve_day_result_links, ResultLinkError,
)
from owner_ticket_handoff import JS as TICKET_HANDOFF_JS
from manual_purchase_book import HTML as PURCHASE_HTML, JS as PURCHASE_JS, CSS as PURCHASE_CSS
from owner_backup import HTML as BACKUP_HTML, JS as BACKUP_JS, CSS as BACKUP_CSS
from owner_factor_scorecard import HTML as SCORE_HTML, JS as SCORE_JS, CSS as SCORE_CSS
from owner_race_workbench import HTML as WORKBENCH_HTML, JS as WORKBENCH_JS, CSS as WORKBENCH_CSS
from owner_preday_forecast_ui import HTML as FORECAST_HTML, JS as FORECAST_JS, CSS as FORECAST_CSS, with_chat_reference, chat_reference_history, with_current_chat_references
from owner_decision_receipt import (issue_decision_captures, verify_decision_captures,
                                    DecisionReceiptError)
from owner_decision_audit_ui import HTML as DECISION_HTML, JS as DECISION_JS, CSS as DECISION_CSS
from owner_jvlink_compare_ui import HTML as VAN_COMPARE_HTML, JS as VAN_COMPARE_JS, CSS as VAN_COMPARE_CSS
from owner_gmail_setup_ui import HTML as GMAIL_SETUP_HTML, JS as GMAIL_SETUP_JS, CSS as GMAIL_SETUP_CSS
from owner_win5_ui import HTML as WIN5_HTML, CSS as WIN5_CSS, with_schedule_days
from owner_win5_schedule import announced_schedules as win5_announced_schedules
from owner_forecast_delivery import decode_forecast, decode_plain_owner_snapshot, OwnerForecastError, ENV_KEY as OWNER_FORECAST_ENV_KEY
from owner_live_notes import parse_live_notes, LiveNoteError, ENV_KEY as OWNER_LIVE_ENV_KEY
from owner_mail_bridge import (load_owner_live_notes, BridgeUnavailable, bridge_enabled,
                               fetch_preday_mail_calendar, fetch_preday_mark_reference,
                               stored_preday_reference_configured, fetch_sokaku_calendar,
                               sokaku_calendar_configured, wakusoku_reference_configured)
from owner_race_evidence import decode_evidence, EvidenceError, ENV_KEY as OWNER_EVIDENCE_ENV_KEY
from owner_result_review import HTML as REVIEW_HTML, JS as REVIEW_JS, CSS as REVIEW_CSS
from owner_daily_review_snapshot import decode_review, ReviewError, ENV_KEY as OWNER_DAILY_REVIEW_ENV_KEY
from owner_chat_alpha import load_chat_alpha, configured as chat_alpha_configured, ChatAlphaError
from owner_stage_forecast import fetch_stage_forecasts, configured as stage_forecast_configured
from owner_daily_review_ui import HTML as DAILY_REVIEW_HTML, JS as DAILY_REVIEW_JS, CSS as DAILY_REVIEW_CSS
from owner_100yen_review_ui import HTML as YEN_REVIEW_HTML, JS as YEN_REVIEW_JS, CSS as YEN_REVIEW_CSS
from owner_100yen_snapshot import decode_frozen_snapshots, FrozenSnapshotError
from keiba_100yen_review import review_100yen, ReviewInputError
from owner_prestart_receipt import (issue_preview_receipts, verify_preview_receipts,
                                    ReceiptError)
from owner_archive_coordinate_summary import summarize_saved_races
from owner_receipt_archive import (archive_enabled, archive_signing_secret,
                                   archive_setup_status,
                                   save_first_and_read,
                                   read_day as read_archived_day,
                                   ArchiveUnavailable, ArchiveDeadlinePassed,
                                   ArchiveAuthorizationRequired)
from jrdb_one_race_trial import build_one_race_trial
from jrdb_day_trial import build_day_trial
from owner_one_race_trial_ui import HTML as AUTO_HTML, JS as AUTO_JS, CSS as AUTO_CSS

def _now_in_jst():
    """Server-side time only; browser timestamps cannot claim freshness."""
    return datetime.now(ZoneInfo('Asia/Tokyo')).isoformat(timespec='seconds')


UI_VERSION = 'iphone-login-recovery-20261105-v9'
MAX_BODY = 131072
LOGIN_HTML = '''<!doctype html><html lang="ja"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>ARC RACE｜本人ログイン</title><meta name="theme-color" content="#09172b"><meta name="apple-mobile-web-app-capable" content="yes"><meta name="apple-mobile-web-app-status-bar-style" content="default"><meta name="apple-mobile-web-app-title" content="ARC RACE"><link rel="stylesheet" href="/login.css?theme=arc-owner-brand-20261231"></head><body><main><header class="arc-brand" aria-label="ARC RACE OWNER"><div class="arc-brand-copy"><h1>ARC RACE</h1><p class="arc-brand-owner">OWNER</p></div>__ARC_LOGIN_HORSE_MARK__</header><p class="subtitle">本人用ログイン（旧 KEIBA NINE の認証情報をそのまま利用）</p><p class="notice">予想デモは架空データ用です。実戦予想・馬券購入は未接続。</p><form action="/login" method="post"><label for="loginUser">ユーザー名</label><input id="loginUser" name="username" autocomplete="username" value="owner" maxlength="128" required><label for="loginPassword">パスワード</label><input id="loginPassword" name="password" type="password" autocomplete="current-password" required><input type="hidden" name="login_csrf" value="__CSRF__"><button type="submit">ログイン</button></form><p id="loginError" class="error">__ERROR__</p><p class="help">ログイン後に同じ画面へ戻る場合は、ChatGPT内のブラウザーではなくSafariでこのURLを直接開いてください。アプリのパスワードはRenderのEnvironmentに設定した値です。</p><p class="help">Renderのサービス <strong>keiba-nine-owner-preview</strong> の Environment にある <code>KEIBA_OWNER_PASSWORD</code> を使います。RenderやGitHubのログインパスワードとは別です。</p><p class="help">正しくログインできると、このiPhoneでは最長7日間ログイン状態を保持します。パスワードを変更すると再ログインが必要です。</p><p class="help">パスワードはこのチャットやGitHubに貼らないでください。</p></main></body></html>'''
LOGIN_HORSE_MARK_SOURCE = '/login-brand-horse-20261231.png'
LOGIN_HTML = LOGIN_HTML.replace('__ARC_LOGIN_HORSE_MARK__',
    horse_mark('arc-brand-mark', decorative=False).replace(HORSE_MARK_SOURCE, LOGIN_HORSE_MARK_SOURCE, 1), 1)
LOGIN_CSS = '''body{margin:0;background:radial-gradient(ellipse 120% 48% at 85% 0%,#23588666,transparent 76%),linear-gradient(165deg,#10355a,#07182c 74%);color:#edf3fa;font:16px/1.65 system-ui,sans-serif}main{max-width:440px;padding:28px 22px;margin:36px auto}h1{color:#edca70;margin:0;font-size:32px}.subtitle{color:#d6e1f0;margin:0 0 24px}.notice,.help{color:#d0deee;font-size:14px}.notice{background:#142e48;border-radius:10px;padding:12px}form{background:#172d48;border:1px solid #405e7b;border-radius:16px;padding:20px}label{display:block;font-weight:700;margin:14px 0 5px}input,button{box-sizing:border-box;width:100%;padding:13px;border-radius:10px;font:inherit}input{background:#f8fbff;color:#10213b;border:1px solid #8b9eb7}button{margin-top:23px;background:#edca70;border:0;color:#12243a;font-weight:800;min-height:50px}.error{color:#ffbec4;font-weight:700}.error:empty{display:none}code{overflow-wrap:anywhere}
/* Match the current OWNER wordmark and reuse its fixed artwork on login. */
.arc-brand{display:flex;align-items:center;justify-content:center;gap:8px;margin:12px 0 15px;padding:18px 10px;background:linear-gradient(135deg,#081522,#102438);border:1px solid #385675;border-radius:17px;box-shadow:0 8px 24px #030a1450}
.arc-brand-copy{min-width:0;text-align:center;flex:0 1 auto}
.arc-brand-copy h1{margin:0;white-space:nowrap;color:#eaf7ff;font:italic 900 clamp(23px,7vw,38px)/1.08 system-ui,sans-serif;letter-spacing:.012em;text-shadow:0 0 12px #63bfffbb,0 0 24px #319bff70}
.arc-brand-owner{margin:5px 0 0;color:#e0f2ff;font-size:12px;font-weight:800;letter-spacing:.32em}
.arc-brand-mark{display:block;width:clamp(76px,27vw,140px);height:auto;flex:0 1 auto;min-width:68px;object-fit:contain;filter:drop-shadow(0 0 6px #319bff88)}
@media(max-width:360px){.arc-brand{gap:6px;padding:13px 7px}.arc-brand-copy h1{font-size:23px}.arc-brand-owner{font-size:11px}.arc-brand-mark{width:78px}}

'''
HTML = '''<!doctype html><html lang="ja"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>ARC RACE｜本人用ホーム</title><meta name="keiba-owner-release" content="__OWNER_RELEASE__"><meta name="theme-color" content="#09172b"><meta name="apple-mobile-web-app-capable" content="yes"><meta name="apple-mobile-web-app-status-bar-style" content="default"><meta name="apple-mobile-web-app-title" content="ARC RACE"><link rel="stylesheet" href="/app.css?theme=arc-blue-home-20261204"></head><body><main><header class="arc-brand" aria-label="ARC RACE アークレース">__ARC_HOME_HORSE_MARK__<div class="arc-brand-copy"><h1>ARC RACE</h1><p class="arc-brand-jp">アークレース</p><p class="arc-brand-sub">AI競馬予想・データ分析</p><p class="arc-brand-engine"><strong>OWNER</strong></p></div></header><p class="top-lead">本人用ホーム</p><div class="preview-mode"><strong>研究用の自動予想・馬券記録が使えます</strong><span>正式10項目・JRA公式結果照合・自動購入は未完成</span></div><section class="owner-quick-start" aria-label="本人用の実戦メニュー"><h2>本人用メニュー</h2><p class="muted">予想・結果・馬券記録・WIN5</p><nav class="owner-home-four" aria-label="本人用の主要4メニュー"><a class="owner-main-action" href="__OWNER_FORECAST_ROUTE__">🐎 __OWNER_FORECAST_TITLE__</a>__OWNER_RESULTS_PRIMARY__<a class="owner-main-action" href="/my-tickets">🎫 馬券・実戦記録</a><a class="owner-main-action" href="https://esakahumihumi1125-byte.github.io/keiba-nine/keiba-nine-beta51-feed-record.html#win5" rel="noopener noreferrer">🏆 WIN5（旧画面）</a></nav><p class="muted">「結果・100円仮想収支」はJRA公式の結果照合が未完成のため、確定回収率ではありません。WIN5の購入や変更は別操作で、ここでは自動購入しません。</p><details class="owner-home-extra"><summary>その他｜補助機能・過去の研究画面を開く</summary>__OWNER_AUTO_QUICK_LINK__<a class="owner-sub-action" href="/owner-preday-forecast">前日の参考予想（登録済みなら自動表示・別画面）</a><a class="owner-sub-action" href="/owner-decision-audit">買い候補・見送りの結果比較（自己入力・研究用）</a><a class="owner-sub-action" href="/my-scorecard">手動の馬番・5項目評価</a><a class="owner-sub-action" href="/jrdb-mail-local#predayPanel">JRDB前日情報の手動取り込み</a><a class="owner-sub-action" href="/owner-races">開催日の準備状況・レース選択</a><a class="owner-sub-action" href="/owner-auto-trial">JRDBの2項目研究用試算</a><a class="owner-sub-action" href="/owner-daily-review">過去の仮想振り返り</a><a class="owner-sub-action" href="/owner-review">着順別の振り返り</a><a class="owner-sub-action" href="/jrdb-mail-local">JRDB資料・馬番メモ</a><a class="owner-sub-action" href="/owner-backup">端末内12種類の記録をバックアップ・復元</a></details><p class="muted">ホーム画面から開いた場合、Safariとデータが別になることがあります。重要な記録はバックアップしてください。</p></section><details class="owner-release-panel developer-menu"><summary>最新版の配信確認（必要なときだけ）</summary><p class="muted">GitHubの最新版と、現在Renderで稼働しているコードを照合します。自動更新・デプロイは実行しません。</p><button id="deployCheck" type="button">配信中の版を照合</button><p id="deployResult" class="muted" role="status">必要なときだけ確認できます。買い目やJRDBデータは送信しません。</p><a href="/ui-version" target="_blank" rel="noopener noreferrer">配信中の版IDを見る</a></details><details class="developer-menu"><summary>旧メニュー・詳しい設定を見る</summary><nav class="jump-nav" aria-label="実戦で使うメニュー"><a href="/owner-auto-trial">JRDBから1R自動試算</a><a href="/owner-preday-forecast">前日予想を開く</a><a href="/owner-races">開催レース一覧</a><a href="/my-tickets">3連単・購入記録</a><a href="/owner-daily-review">過去の予想振り返り</a><a href="/owner-review">着順別の予想振り返り</a><a href="/my-scorecard">5項目評価と全R買い目作成</a><a href="/jrdb-mail-local">JRDB資料・馬番メモ</a><a href="/owner-backup">バックアップ・復元</a><a href="#ownerTools">接続・設定</a></nav></details><details class="developer-menu"><summary>開発用テスト・詳細画面を開く（架空データ）</summary><nav class="jump-nav" aria-label="開発用の詳細メニュー"><a href="/research-batch-demo">全36R一括テスト（架空）</a><a href="/research-validation-demo">1着候補の振り返り（架空）</a><a href="/day-pipeline">全R資料の一括準備（API待ち）</a><a href="#researchPanel">予想デモ</a><a href="#jrdbSection">レース選択</a><a href="#operatorFactorPanel">資料チェック</a></nav></details><p class="muted" id="uiVersion">画面版：iphone-login-recovery-20261105-v9</p><details class="developer-panel"><summary>架空の予想デモを表示（開発確認用）</summary><section id="researchPanel" class="research-panel"><p class="research-kicker">KEIBA NINE • OWNER TEST</p><h2>総合評価と3連単</h2>
<p class="research-intro">見やすい予想画面の動作確認。<strong>架空8頭のテスト専用</strong>です。実レース・JRDB有料データ・購入には使えません。</p>
<button id="researchDemo" class="primary-run">架空8頭で予想画面を確認</button>
<p id="researchMessage" role="status">未検証。上のボタンで架空8頭の画面を表示できます。</p>
<div id="researchSummary" class="research-summary" role="region" aria-label="架空の評価結果"><p class="muted">動作確認後、総合評価順・各着順候補・点数・金額がここに表示されます。</p></div>
<details id="researchDetails" class="research-expand"><summary>全買い目・評価の詳細を見る</summary><pre id="researchOutput">架空8頭を実行すると詳細が表示されます。</pre></details>
<details id="researchAdvanced" class="research-expand"><summary>開発者向け：検証用JSONの入力・読み込み</summary>
<p class="muted">架空データの研究用。実データやAPIキーを貼らないでください。</p>
<label for="researchFile">検証用JSONファイル（任意）</label>
<input id="researchFile" type="file" accept=".json,application/json">
<label for="researchInput">検証用の根拠付き10項目JSON</label>
<textarea id="researchInput" spellcheck="false" placeholder="架空データ専用です。実データやAPIキーを貼らないでください。"></textarea>
<button id="researchRun">入力した架空データで分析する</button></details>
<p class="muted research-disclaimer">画面・データは研究用。保存・公開・外部送信・馬券購入は行いません。将来の本番予想とは完全に分離しています。</p>
</section></details><section id="jrdbSection"><h2>JRDB接続</h2><p class="muted">開催日からレース選択（実レースはJRDB接続後に利用可能）</p><p id="status" role="status">設定を確認中…</p><label for="date">開催日</label><input id="date" type="date"><button id="load" disabled>開催日の出走表を取得</button><div id="programmePicker" class="programme-picker"><p class="muted">実データ接続前でも、架空レースで競馬場・レースの選択操作を試せます。実際の出走馬・予想・買い目は表示しません。</p><button id="programmeDemo" type="button">架空レースで選択操作を試す</button><p id="programmeDemoNotice" class="muted" role="status">架空テストは実在しない2099年の日付を使用します。</p><label for="programmeTrack">競馬場</label><select id="programmeTrack" disabled><option value="">出走表を取得してください</option></select><label for="programmeRace">レース</label><select id="programmeRace" disabled><option value="">競馬場を選択してください</option></select><p id="programmeSelected" class="muted" role="status">未選択・実戦予想は未接続</p><button id="programmeReadiness" type="button" disabled>選んだ1Rの資料をまとめて確認</button><p id="programmeReadinessResult" class="muted" role="status">出走表とレースを選ぶと、調教・近走・出走取消・馬場の確認状況をまとめて表示します。実データ未接続の間は利用できません。</p><section id="ownerRunnerResearch" class="owner-runner-research" aria-label="本人専用・馬番別の暫定資料" hidden></section></div><button id="context" disabled>コース・距離・馬場を確認</button><button id="raceday" disabled>出走取消・当日馬場・発走前の情報を確認</button><p class="muted">JRA公式の変更・出馬表・馬場は<a href="https://www.jra.go.jp/keiba/" target="_blank" rel="noopener noreferrer">JRA公式競馬メニュー</a>で別途確認（自動照合は未接続）。</p><button id="coverage" disabled>全場・全Rの取得状況を確認</button><button id="evidence" disabled>調教・近走の資料状況を確認</button><button id="history" disabled>過去の重・不良馬場を照合（最大8レース）</button><p class="muted">本人が実行した時だけ過去APIを最大16回照会します。実データ接続前は無効です。</p><p id="message" role="status"></p><div id="races"></div></section><section id="operatorFactorPanel"><h2>本人用・評価資料の入力チェック</h2><p class="muted">上の「開催日」を選び、馬番と資料項目を選択。JRDB契約前でも利用できます。記録があるかの自己申告を形式確認するだけで、能力評価やJRA公式照合は行いません。画面を閉じると入力件数は消えます。</p><label for="noteTrack">競馬場</label><select id="noteTrack"><option value="">競馬場を選ぶ</option><option value="札幌">札幌</option><option value="函館">函館</option><option value="福島">福島</option><option value="新潟">新潟</option><option value="東京">東京</option><option value="中山">中山</option><option value="中京">中京</option><option value="京都">京都</option><option value="阪神">阪神</option><option value="小倉">小倉</option></select><label for="noteRace">レース</label><select id="noteRace"><option value="1">1R</option><option value="2">2R</option><option value="3">3R</option><option value="4">4R</option><option value="5">5R</option><option value="6">6R</option><option value="7">7R</option><option value="8">8R</option><option value="9">9R</option><option value="10">10R</option><option value="11">11R</option><option value="12">12R</option></select><label for="noteHorse">馬番</label><select id="noteHorse"><option value="01">1番</option><option value="02">2番</option><option value="03">3番</option><option value="04">4番</option><option value="05">5番</option><option value="06">6番</option><option value="07">7番</option><option value="08">8番</option><option value="09">9番</option><option value="10">10番</option><option value="11">11番</option><option value="12">12番</option><option value="13">13番</option><option value="14">14番</option><option value="15">15番</option><option value="16">16番</option><option value="17">17番</option><option value="18">18番</option></select><label for="noteFactor">確認する項目</label><select id="noteFactor"><option value="training">調教</option><option value="recent">近走</option><option value="course_distance">コース・距離</option><option value="pace">展開・脚質</option><option value="ground">馬場</option><option value="pedigree">血統</option><option value="draw_weight">枠・斤量</option><option value="jockey_stable">騎手・厩舎</option><option value="rotation">ローテ</option><option value="body_condition">馬体・状態</option></select><label for="noteState">資料の状態</label><select id="noteState"><option value="unknown">未確認</option><option value="noted">自分で資料を見た</option></select><label for="noteSource">資料の種類</label><select id="noteSource"><option value="none">未選択</option><option value="jra_page_viewed_by_operator">JRAページを自分で確認</option><option value="operator_observation">自分自身の観察</option></select><button id="noteRun" type="button">この1項目を入力チェック</button><p id="noteResult" class="muted" role="status">未実行。本人用画面の中だけで数え、保存・公開・予想生成はしません。</p><p class="muted">馬名・指数・有料資料の原文やパスワードは入力しないでください。ここでの「見た」は正式な資料検証ではありません。</p></section><section id="ownerManualSection"><h2>JRA画面を見ながら1レースを手入力照合</h2><p class="muted">本人専用。上の開催日を選んで、JRA公式サイトで確認した項目だけ入力します。入力はこの照合で一度だけ使用し、保存しません。データの出所を自動認証できないため、差分ゼロでも「公式確認済み」にはなりません。</p><label for="manualTrack">競馬場</label><select id="manualTrack"><option value="">競馬場を選ぶ</option><option value="札幌">札幌</option><option value="函館">函館</option><option value="福島">福島</option><option value="新潟">新潟</option><option value="東京">東京</option><option value="中山">中山</option><option value="中京">中京</option><option value="京都">京都</option><option value="阪神">阪神</option><option value="小倉">小倉</option></select><label for="manualRace">レース</label><select id="manualRace"><option value="1">1R</option><option value="2">2R</option><option value="3">3R</option><option value="4">4R</option><option value="5">5R</option><option value="6">6R</option><option value="7">7R</option><option value="8">8R</option><option value="9">9R</option><option value="10">10R</option><option value="11">11R</option><option value="12">12R</option></select><label for="manualTime">JRAサイトで見た発走時刻（任意、HH:MM）</label><input id="manualTime" type="text" maxlength="5" inputmode="numeric" placeholder="例 10:05"><label for="manualSurface">芝・ダート（任意）</label><select id="manualSurface"><option value="">未入力</option><option>芝</option><option>ダート</option><option>障害</option></select><label for="manualGoing">馬場状態（任意）</label><select id="manualGoing"><option value="">未入力</option><option>良</option><option>稍重</option><option>重</option><option>不良</option></select><label for="manualHorse">取消を確認した馬番（任意・1頭ずつ）</label><select id="manualHorse"><option value="">対象馬なし</option><option value="01">1番</option><option value="02">2番</option><option value="03">3番</option><option value="04">4番</option><option value="05">5番</option><option value="06">6番</option><option value="07">7番</option><option value="08">8番</option><option value="09">9番</option><option value="10">10番</option><option value="11">11番</option><option value="12">12番</option><option value="13">13番</option><option value="14">14番</option><option value="15">15番</option><option value="16">16番</option><option value="17">17番</option><option value="18">18番</option></select><label for="manualStatus">その馬の状態</label><select id="manualStatus"><option value="unknown">未確認</option><option value="active">出走予定</option><option value="withdrawn">取消</option></select><button id="manualCompare" disabled>入力内容とJRDB資料を1回比較</button><p id="manualMessage" role="status">未実行。本人専用HTTPSとJRDB接続の設定が必要です。</p><div id="manualResults"></div><p class="muted">比較対象は最大1レース。JRA公式からの自動取得ではありません。再実行するとその時点の資料を取り直し、前回の差分件数と比較します（画面を閉じれば前回値は消えます）。</p></section><section id="ownerTools"><h2>接続準備の診断</h2><p class="muted">本人用の設定だけを確認します。JRDBへの通信や会員情報の確認、予想作成は行いません。</p><button id="diagnose">安全な設定診断を実行</button><p id="diagnostic" role="status">診断は未実施です。</p><p class="muted">β版の認証情報をRenderの非公開設定に入れた後、開催日を選んで1回だけ番組データの接続を検査できます。API未設定の間は使用できません。</p><p class="muted">APIの認証キーはこの画面・チャット・GitHubに貼らないでください。JRDBから専用キーが発行された後、本人専用Renderの非公開Environmentに設定します。接続確認に成功しても実戦AI予想はまだ未完成です。</p><button id="jrdbConnectTest" type="button" disabled>JRDB β版の接続を1回だけ確認</button><p id="jrdbConnectResult" role="status">API未設定。契約・キー発行後に確認できます。予想や馬券は作成しません。</p></section><p>この画面は接続確認用です。実データからのランク評価・買い目作成にはまだ接続していません。取得した内容は公開アプリやGoogleシートへ送信しません。</p></main><script src="/app.js?v=owner-mobile-navigation-20261104" defer></script><script src="/owner-update.js" defer></script></body></html>'''
# Keep the existing authenticated owner routes and store keys unchanged.
# This inline decorative track is not connected to race data or JRDB.
HTML = HTML.replace("__ARC_HOME_HORSE_MARK__", horse_mark("arc-brand-mark", decorative=False), 1)
HTML = HTML.replace('<p class="top-lead">', SCENE_HTML + '<p class="top-lead">', 1)

CSS = '''body{margin:0;background:radial-gradient(ellipse 105% 36% at 82% 0%,#26699b7a,transparent 78%),linear-gradient(165deg,#103a61,#0b2745 42%,#071a30 100%);min-height:100vh;color:#edf3fa;font:16px/1.7 system-ui,sans-serif}main{max-width:680px;margin:auto;padding:24px}h1{color:#efc66b}section{background:#163855;padding:20px;border-radius:18px;margin:12px 0}.muted{font-size:14px;color:#c5d3e5}label{display:block}input,button,select{box-sizing:border-box;font:inherit;padding:12px;width:100%;margin:8px 0;border-radius:10px;border:1px solid #8b9eb7}button{background:#efc66b;color:#10213b;font-weight:700}button:disabled{opacity:.5}.race{border-bottom:1px solid #415878;padding:12px 0}p{overflow-wrap:anywhere}textarea{box-sizing:border-box;width:100%;min-height:120px;background:#0a2035;color:#edf3fa;border:1px solid #829bbb;border-radius:9px;padding:12px;font:14px/1.5 ui-monospace,monospace}pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:13px;background:#0a2035;padding:12px;border-radius:9px}
.top-lead{color:#b9cee4;font-size:14px;margin:0 0 10px}
.preview-mode{background:#143855;border:1px solid #7e6d42;border-radius:12px;padding:12px 14px;margin:8px 0 12px;display:flex;flex-direction:column;gap:3px}
.preview-mode strong{font-size:14px;color:#efc66b}
.preview-mode span{font-size:12px;color:#c8d7e7}
.owner-release-panel{padding:14px;background:#143b5c;border:1px solid #486984;border-radius:14px;margin:12px 0}.owner-release-panel h2{font-size:19px;margin:0}.owner-release-panel button{width:100%;min-height:47px;margin:8px 0;background:#edca70;color:#12253b}.owner-release-panel a{color:#f2cd76;font-size:13px}.owner-release-panel p{font-size:13px;line-height:1.6;margin:6px 0}.owner-quick-start{background:linear-gradient(145deg,#19476a,#11314e 75%);border:1px solid #806e42;padding:16px;margin:12px 0;border-radius:14px}.owner-quick-start h2{font-size:20px;margin:0 0 5px;color:#edca70}.owner-quick-start .muted{font-size:13px}.owner-quick-start a{display:block;margin:9px 0;padding:12px;border-radius:10px;text-align:center;text-decoration:none;font-weight:800;font-size:15px}.owner-home-four{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:9px;margin:12px 0}.owner-home-four a{margin:0;display:flex;align-items:center;justify-content:center;min-height:65px;padding:12px 8px}.owner-home-extra{margin:14px 0;padding:10px 12px;border:1px solid #58708c;border-radius:12px}.owner-home-extra summary{font-size:14px;font-weight:750;cursor:pointer;color:#e0d2a7}.owner-home-extra a{background:#214e76;color:#f8e9b0}.owner-home-four a:focus-visible,.owner-home-extra summary:focus-visible{outline:3px solid #f0d18a;outline-offset:2px}@media(max-width:380px){.owner-home-four a{font-size:13px}}.owner-main-action{background:#2465a8;color:#fff;border:1px solid #8ec5ff}.owner-home-four a:first-child{grid-column:1/-1;min-height:60px;font-size:17px}.owner-home-four a:last-child{grid-column:1/-1;min-height:46px;font-size:14px;background:#173e64}.owner-home-extra>summary{min-height:44px;line-height:44px;color:#e5f2ff}.owner-home-extra a{color:#e5f2ff}.owner-sub-action{background:#214e76;color:#f8e9b0;border:1px solid #657d94}.owner-update-notice{position:sticky;top:0;z-index:30;margin:0 auto;max-width:680px;background:#2e291a;border:2px solid #dcbf73;color:#fff0b8;padding:12px;border-radius:0 0 12px 12px;font-size:14px}.owner-update-notice p{margin:0 0 5px}.owner-update-notice button{display:inline-block;width:auto;min-height:44px;background:#edca70;color:#17253a;font-size:14px;font-weight:800;border:0;border-radius:8px;padding:9px 16px}.developer-menu{margin:12px 0;padding:12px;border:1px solid #527c9a;border-radius:12px;background:#133753}.developer-menu summary{cursor:pointer;color:#d5e2ed;font-size:14px;font-weight:700}.developer-menu nav{margin:12px 0 0}.developer-panel{border:1px solid #46617a;border-radius:12px;padding:12px;margin:12px 0}.developer-panel>summary{font-size:15px;font-weight:750;color:#d4e3f2;cursor:pointer}.jump-nav{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;margin:12px 0 18px}
.jump-nav a{display:block;text-decoration:none;color:#f1f6fb;background:#183550;border:1px solid #52718e;border-radius:11px;padding:12px 6px;text-align:center;font-size:14px;font-weight:800;line-height:1.5}
.jump-nav a:first-child{grid-column:1/-1;background:#edca70;color:#10213b;border-color:#e1b95f}.jump-nav a:focus-visible{outline:3px solid #efc66b;outline-offset:2px}
#researchPanel,#jrdbSection,#operatorFactorPanel,#ownerManualSection,#ownerTools{scroll-margin-top:16px}
.research-panel{background:linear-gradient(170deg,#1b3552,#10263f 72%);border:1px solid #4c6b8d}
.research-panel h2{font-size:26px;line-height:1.25;margin:8px 0 12px}
.research-kicker{font-size:11px;letter-spacing:.13em;font-weight:800;color:#f3d18a;margin:0}
.research-intro{color:#dbe6f4;font-size:14px;line-height:1.6;margin:0 0 15px}
.research-intro strong{color:#f6d07d}
.primary-run{background:#edc86f;min-height:55px;font-size:17px;letter-spacing:.02em}
.research-summary{margin:15px 0}
.research-summary:empty{display:none}
.preview-race-head{padding:15px 14px;border:1px solid #587490;border-radius:12px;margin-bottom:13px;background:#0e2339}
.preview-kicker{font-weight:800;font-size:11px;letter-spacing:.1em;color:#f4d17a}
.preview-race-name{font-size:19px;font-weight:800;line-height:1.4;margin-top:5px}
.preview-race-meta{font-size:12px;color:#c5d3e5;margin-top:5px}
.research-card{background:#112b46;border:1px solid #45637f;border-radius:13px;padding:14px;margin-top:12px}
.research-card h3{font-size:17px;margin:0 0 11px;line-height:1.35;color:#f1f6ff}
.stake-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:9px}
.stake-cell{background:#0b2035;border:1px solid #47637c;border-radius:10px;padding:11px 9px}
.stake-label{font-size:12px;color:#c3d0df}
.stake-value{font-size:25px;line-height:1.35;font-weight:800;font-variant-numeric:tabular-nums}
.horse-row{display:flex;gap:10px;align-items:center;padding:10px 0;border-bottom:1px solid #354d66}
.horse-row:last-child{border-bottom:0}
.horse-rank{font-size:13px;color:#cad7e6;flex:0 0 31px;text-align:center}
.horse-number{font-size:23px;font-weight:800;flex:0 0 50px;text-align:center}
.grade-tag{font-size:14px;font-weight:900;border-radius:7px;padding:4px 10px;min-width:27px;text-align:center;color:white}
.grade-s{background:#D4AF37;color:#0B2343;border:1px solid #E6C75A}.grade-a{background:#c6374c}.grade-b{background:#385cbd}.grade-c{background:#5a6270}.grade-unknown{background:#59677b}
.horse-meta{font-size:11px;color:#c5d3e5;line-height:1.5;min-width:0;overflow-wrap:anywhere;flex:1}
.formation-columns{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:6px}
.formation-col{min-width:0;background:#0a2034;border:1px solid #45627c;padding:9px 6px;border-radius:10px;text-align:center}
.formation-title{font-size:12px;color:#cad8e8}
.formation-numbers{font-size:18px;font-weight:800;line-height:1.7;overflow-wrap:anywhere;margin-top:5px}
.research-note{font-size:12px;color:#ccdaeb;margin-top:10px;line-height:1.6}
.research-expand{border:1px solid #506e8b;border-radius:10px;margin-top:12px;padding:11px 13px;background:#10253c}
.research-expand summary{font-size:14px;font-weight:750;cursor:pointer;min-height:27px}
.research-expand pre{margin:10px 0 0;max-height:360px;overflow:auto;white-space:pre-wrap;font-size:12px;line-height:1.6}
.research-expand textarea{margin-top:7px}
.research-disclaimer{margin:14px 0 0}
.programme-picker{background:#0c2239;border:1px solid #496784;border-radius:13px;margin:12px 0;padding:13px}
.programme-picker label{font-weight:700;font-size:14px;margin:8px 0 2px}
.programme-picker select{background:#f4f7fc;color:#11263e;min-height:47px}
#programmeSelected{margin:10px 0 0;font-size:13px;line-height:1.7}
#programmeReadiness{margin-top:12px}
#programmeReadinessResult{white-space:pre-line;font-size:13px;line-height:1.7}
#ownerRunnerResearch[hidden]{display:none}
.owner-runner-research{padding:12px;margin:10px 0 16px;border:1px solid #647998;border-radius:12px;background:#132942}
.owner-runner-research h3{color:#edca70;margin:0 0 6px;font-size:16px}
.owner-runner-caution{font-size:12px;color:#e2d3ad;line-height:1.55;margin:3px 0 10px}
.owner-runner-list{display:grid;gap:7px}
.owner-runner-row{display:flex;flex-wrap:wrap;align-items:center;gap:8px;padding:9px;border-radius:9px;background:#1c3652;color:#edf3fa;font-size:14px}
.owner-runner-number{font-size:20px;font-weight:800;min-width:33px;color:#fff}
.owner-runner-label{font-size:12px;color:#c4d1e1;min-width:48px}
.owner-runner-grade{font-size:13px;font-weight:800;padding:3px 7px;background:#334965;border-radius:6px}
.owner-runner-grade.grade-S{color:#efd06c}
.owner-runner-grade.grade-A{color:#ffa1a7}
.owner-runner-grade.grade-B{color:#9bd0fe}
.owner-runner-grade.grade-C{color:#c5cbd8}
.owner-runner-info{font-size:12px;color:#c4d1e1;width:100%}


@media(max-width:380px){.research-card{padding:11px}.horse-row{gap:7px}.horse-number{flex-basis:40px}.grade-tag{padding:4px 7px}.formation-numbers{font-size:16px}.stake-value{font-size:22px}}
/* ARC RACE B direction: dynamic gold/blue course arcs + readable horse silhouette.   Presentation only: no storage, provider calls, prediction or auth changes. */.arc-brand{display:flex;align-items:center;gap:11px;overflow:hidden;margin:12px 0 15px;padding:13px 10px;background:linear-gradient(125deg,#071322 0%,#10263c 75%,#0a1a2d 100%);border:1px solid #bc954b;border-radius:17px;box-shadow:inset 0 1px 0 #edca7850,0 10px 22px #020a1538}.arc-brand-mark{width:100px;height:86px;flex:0 0 100px;filter:drop-shadow(0 0 6px #d7a84c38)}.arc-brand-copy{min-width:0}.arc-brand-copy h1{margin:0;color:#f0cf80;font:italic 800 clamp(25px,5.7vw,37px)/1.05 Georgia,'Times New Roman',serif;letter-spacing:.025em;white-space:nowrap;text-shadow:0 0 14px #d6a85522}.arc-brand-jp{margin:2px 0;color:#f2dbaa;font-size:13px;letter-spacing:.13em}.arc-brand-sub{margin:3px 0 0;font-size:12px;color:#e6eef7}.arc-brand-engine{margin:0;font-size:11px;color:#9ab9d6}.arc-brand-engine strong{color:#f1cb76;letter-spacing:.045em}@media(max-width:360px){.arc-brand{gap:6px;padding:9px 6px}.arc-brand-mark{width:80px;height:75px;flex-basis:80px}.arc-brand-copy h1{font-size:25px}.arc-brand-sub{font-size:11px}}
'''
CSS += '\n' + SCENE_CSS

JS = ''''use strict';
const el=id=>document.getElementById(id);
async function request(path){const r=await fetch(path,{credentials:'same-origin',cache:'no-store',headers:{'X-Keiba-Request':'private'}});const data=await r.json();if(!r.ok)throw Error(data.error||'取得できませんでした');return data;}
el('deployCheck').onclick=async()=>{
 const button=el('deployCheck'),out=el('deployResult');
 button.disabled=true;out.textContent='GitHub mainとRenderの版を照合中…';
 try{
  const data=await request('/api/deploy-status');
  const status=data.status==='current'?'最新版を配信中':data.status==='behind'?'Renderが古い版を配信中':'照合できません';
  out.textContent=status+'｜Render '+data.renderCommit+'／GitHub '+data.githubMainCommit+'。'+data.note;
 }catch(_){out.textContent='配信状態を取得できません。ログインと通信状況を確認してな。'}
 finally{button.disabled=false}
};
let enabled=false,historyEnabled=false,manualEnabled=false;
request('/api/status').then(s=>{enabled=s.jrdbConfigured===true;historyEnabled=enabled&&s.historyConfigured===true;manualEnabled=enabled&&s.manualComparisonConfigured===true;el('status').textContent=enabled?'接続設定あり（実際の接続は取得ボタンで確認）':'JRDBは未設定です。契約と接続設定が必要です。';el('load').disabled=!enabled;el('context').disabled=!enabled;el('raceday').disabled=!enabled;el('manualCompare').disabled=!manualEnabled;el('coverage').disabled=!enabled;el('evidence').disabled=!enabled;el('history').disabled=!historyEnabled;el('jrdbConnectTest').disabled=!enabled;}).catch(e=>el('status').textContent=e.message);
el('jrdbConnectTest').onclick=async()=>{
 const button=el('jrdbConnectTest'),out=el('jrdbConnectResult');
 if(button.disabled)return;
 button.disabled=true;
 out.textContent='選択日の番組データに1回だけ接続確認中…';
 try{
  if(!enabled)throw Error('APIが未設定です。');
  const date=el('date').value.replaceAll('-','');
  if(!/^20\\d{6}$/.test(date))throw Error('先に正しい開催日を選んでな。');
  const data=await request('/api/jrdb/connection-test?date='+encodeURIComponent(date));
  if(data.connectionVerified!==true||data.predictionReady!==false||
     data.providerDataStored!==false||data.date!==date||
     !Number.isInteger(data.programmeCount)||data.programmeCount<0||
     data.programmeCount>120)throw Error('接続結果の形式が不正です。');
  if(el('date').value.replaceAll('-','')!==date)throw Error('開催日が変わりました。再確認してな。');
  out.textContent='JRDB番組APIとの1回の通信に成功。'+data.programmeCount+
   'Rの番組形式を確認（JRA公式照合・自動予想・馬券生成は未実施）。';
 }catch(e){
  out.textContent='接続確認に失敗：'+(e instanceof Error?e.message:'設定を確認してな。');
 }finally{button.disabled=!enabled;}
};
el('diagnose').onclick=async()=>{el('diagnose').disabled=true;el('diagnostic').textContent='設定だけを点検中…';try{const info=await request('/api/setup');const items=['本人認証：有効','通信：'+(info.transport==='https'?'HTTPS':'開発用ループバック'),'JRDBの接続設定：'+(info.jrdbConfigured?'あり（実通信は未検証）':'未設定'),'API利用確認：未実施','実戦予想：未接続','次の段階：'+info.nextStep];el('diagnostic').textContent=items.join('｜');}catch(e){el('diagnostic').textContent=e.message;}finally{el('diagnose').disabled=false;}};
const RESEARCH_FACTORS=['training','recent','course_distance','pace','ground','pedigree','draw_weight','jockey_stable','rotation','body_condition'];
function syntheticSample(){
 const date='2099-01-01';
 return {recordType:'test',raceId:'synthetic-2099-1',track:'架空競馬場',date,race:1,
 asOf:date+'T09:00:00+09:00',offAt:date+'T10:00:00+09:00',
 horses:Array.from({length:8},(_,i)=>{
   const grade=i<2?'S':i<4?'A':'B';
   return {number:i+1,assessments:Object.fromEntries(RESEARCH_FACTORS.map(factor=>[
     factor,{grade,winSupport:i<2&&['training','pace'].includes(factor),
       reason:'架空データを使った計算機能の確認用',
       evidence:[{sourceId:'synthetic',reference:'fake-fixture',
                   availableAt:date+'T08:00:00+09:00'}]}]))};
 })};
}
const RESEARCH_AXIS_JP={training:'調教',recent:'近走',course_distance:'コース',pace:'展開',ground:'馬場',pedigree:'血統',draw_weight:'枠斤量',jockey_stable:'騎手厩舎',rotation:'ローテ',body_condition:'馬体'};
function researchNode(tag,cls,value){
 const node=document.createElement(tag);node.className=cls||'';
 if(value!==undefined)node.textContent=String(value);
 return node;
}
function researchSection(label){
 const card=researchNode('div','research-card');
 card.append(researchNode('h3','',label));return card;
}
function renderResearchSummary(data,input){
 // Keep all untrusted strings in textContent; do not interpret as HTML.
 const host=el('researchSummary');host.replaceChildren();
 const rows=data.evaluation?.horses;
 if(!Array.isArray(rows)||!Array.isArray(data.tri)
    ||!Number.isInteger(data.points)||data.points<0||data.points>40
    ||data.points!==data.tri.length
    ||!Number.isInteger(data.stake)||data.stake!==data.points*100
    ||!data.tri.every(t=>Array.isArray(t)&&t.length===3
       &&t.every(x=>Number.isInteger(x)&&x>0&&x<=18)
       &&new Set(t).size===3))
  throw Error('架空テストの買い目データが不正です');
 const unique=new Set(data.tri.map(t=>t.join('-')));
 if(unique.size!==data.tri.length)throw Error('買い目が重複しています');
 const head=researchNode('div','preview-race-head');
 head.append(researchNode('div','preview-kicker','架空テスト • 実際のレースではありません'));
 head.append(researchNode('div','preview-race-name','架空8頭｜分析結果'));
 head.append(researchNode('div','preview-race-meta','総合評価は架空の根拠入力から計算・データ保存なし'));
 host.append(head);
 const stats=researchSection('3連単参考買い目');
 const statgrid=researchNode('div','stake-grid');
 for(const item of [['買い目',data.points+'点'],['1点100円の場合',data.stake.toLocaleString('ja-JP')+'円']]){
  const cell=researchNode('div','stake-cell');
  cell.append(researchNode('div','stake-label',item[0]));
  cell.append(researchNode('div','stake-value',item[1]));statgrid.append(cell);
 }
 stats.append(statgrid);
 const label={simulate:'参考買い目を生成',hold:'保留',skip:'見送り'}[data.researchDecision]||'判定要確認';
 stats.append(researchNode('p','research-note',label+'（実際の購入・投票はできません）'));
 host.append(stats);
 const rankings=researchSection('総合評価順');
 for(const h of rows){
  if(!h||!Number.isInteger(h.number)||h.number<1||h.number>18)
   throw Error('馬番の形式が不正です');
  const row=researchNode('div','horse-row');
  row.append(researchNode('span','horse-rank',(h.rank??'-')+'位'));
  row.append(researchNode('span','horse-number',h.number+'番'));
  const grade=['S','A','B','C'].includes(h.overall)?h.overall:'—';
  row.append(researchNode('span','grade-tag grade-'+(grade==='—'?'unknown':grade.toLowerCase()),grade));
  const grades=h.grades||{};
  const labels=['training','recent','course_distance'].map(k=>RESEARCH_AXIS_JP[k]+' '+(grades[k]||'—'));
  row.append(researchNode('span','horse-meta',labels.join(' / ')+' ｜ 根拠 '+(h.coverage??'—')+'%'));
  rankings.append(row);
 }
 host.append(rankings);
 const formation=researchSection('各着順の候補');
 const opts=[0,1,2].map(k=>[...new Set(data.tri.map(t=>t[k]))].sort((a,b)=>a-b));
 const cols=researchNode('div','formation-columns');
 for(let i=0;i<3;i++){
  const col=researchNode('div','formation-col');
  col.append(researchNode('div','formation-title',(i+1)+'着'));
  col.append(researchNode('div','formation-numbers',opts[i].length?opts[i].map(x=>x+'番').join(' ') : '—'));
  cols.append(col);
 }
 formation.append(cols);
 formation.append(researchNode('p','research-note','着順ごとの候補です。全組み合わせが買い目とは限りません。実際に生成した全'+data.points+'点は「全買い目・評価の詳細」を確認してください。'));
 host.append(formation);
}
async function runResearch(){
 const button=el('researchRun');button.disabled=true;el('researchMessage').textContent='研究用データを検査しています…';el('researchOutput').textContent='';el('researchSummary').replaceChildren();
 try{
  const raw=el('researchInput').value;
  if(raw.length>100000)throw Error('検証用JSONは100KB以内にしてください');
  const input=JSON.parse(raw);
  if(input?.recordType!=='test'||!Array.isArray(input.horses)||input.horses.length<2||input.horses.length>18)
   throw Error('架空テスト用の2〜18頭JSONだけに対応しています');
  const response=await fetch('/api/research',{
   method:'POST',credentials:'same-origin',cache:'no-store',
   headers:{'Content-Type':'application/json','X-Keiba-Request':'private'},
   body:JSON.stringify(input)
  });
  const data=await response.json();if(!response.ok)throw Error(data.error||'評価できませんでした');
  if(data.recordType!=='test'||data.publishable!==false||data.validated!==false)
   throw Error('検証用以外の予想結果は表示できません');
  renderResearchSummary(data,input);
  const label={simulate:'参考買い目を計算',hold:'保留',skip:'見送り'}[data.researchDecision]||'要確認';
  el('researchMessage').textContent='架空テスト成功：'+label+'｜'+data.points+'点・'+data.stake.toLocaleString('ja-JP')+'円（実レース・購入には使えません）';
  const snapshot=data.snapshotGate;
  if(snapshot&&(snapshot.version!=='research-cutoff-snapshot-1'
     ||snapshot.cutoffChecked!==true||snapshot.futureEvidenceRejected!==true
     ||snapshot.predictionReady!==false||snapshot.bettingReady!==false
     ||snapshot.verifiedSourceAuthenticity!==false
     ||snapshot.immutableExternalRecord!==false
     ||!/^[0-9a-f]{64}$/.test(snapshot.snapshotSha256)))
    throw Error('予想前の資料時刻検査の状態が不正です');
  const lines=['【総合評価順：架空の評価入力に基づく計算】'];
  for(const h of data.evaluation.horses)
   lines.push((h.rank??'-')+'位  '+h.number+'番  '+h.overall+'  調教：'+h.grades.training+'／近走：'+h.grades.recent+'／コース：'+h.grades.course_distance+'  根拠 '+h.coverage+'%');
  if(snapshot)lines.push('','【資料時刻検査：架空テスト】','予想時刻以前の根拠のみ・入力の指紋 '+snapshot.snapshotSha256.slice(0,12)+'…','※時刻は自己申告で、実際の記録時刻や提供元の真正性を証明しません');
  lines.push('','【1着候補】'+(data.first.length?data.first.join('・'):'保留・見送り'),
             '【3連単参考】'+(data.tri.length?data.tri.map(t=>t.join('-')).join('、'):'買い目なし'),
             '','理由：'+data.reason,'※架空の動作確認専用。実戦予想・JRA公式との照合・購入・保存は行っていません。');
  el('researchOutput').textContent=lines.join('\\n');
 }catch(e){el('researchSummary').replaceChildren();el('researchMessage').textContent='検証できません：'+e.message;el('researchOutput').textContent='根拠付きの架空データと日時を確認してください。';}
 finally{button.disabled=false}
}
el('researchDemo').onclick=()=>{el('researchInput').value=JSON.stringify(syntheticSample());runResearch();};
el('researchRun').onclick=runResearch;
el('researchFile').onchange=async()=>{const file=el('researchFile').files?.[0];if(!file)return;try{if(file.size>100000||!/\.json$/i.test(file.name))throw Error('100KB以内の.jsonファイルを選択してください');const contents=await file.text();JSON.parse(contents);el('researchInput').value=contents;el('researchMessage').textContent='読み込みました。まだ検証していません。';}catch(e){el('researchMessage').textContent='読み込み失敗：'+e.message;}finally{el('researchFile').value='';}};

const VALID_RACE_TRACKS=['札幌','函館','福島','新潟','東京','中山','中京','京都','阪神','小倉'];
let selectedProgramme=[],loadedProgrammeDate='',programmeDemoActive=false;
let readinessSerial=0;
function chosenProgramme(){
 const day=el('date').value.replaceAll('-',''),track=el('programmeTrack').value;
 const n=Number(el('programmeRace').value);
 return loadedProgrammeDate===day&&track&&n>=1&&n<=12
  ?selectedProgramme.find(x=>x.track===track&&x.race===n):null;
}
function updateReadinessAction(){
 el('programmeReadiness').disabled=!enabled||programmeDemoActive||!chosenProgramme();
}
function clearReadiness(){
 el('ownerRunnerResearch').replaceChildren();el('ownerRunnerResearch').hidden=true;
 readinessSerial++;
 el('programmeReadinessResult').textContent='未確認：選んだレースの資料をまとめて確認できます。実戦予想は未接続です。';
 updateReadinessAction();
}
function makeOption(value,label){const o=document.createElement('option');o.value=String(value);o.textContent=String(label);return o;}
function resetProgramme(){
 selectedProgramme=[];loadedProgrammeDate='';programmeDemoActive=false;
 el('programmeDemoNotice').textContent='架空テストは実在しない2099年の日付を使用します。';
 el('programmeTrack').disabled=true;el('programmeTrack').replaceChildren(makeOption('','出走表を取得してください'));el('programmeTrack').value='';
 el('programmeRace').disabled=true;el('programmeRace').replaceChildren(makeOption('','競馬場を選択してください'));el('programmeRace').value='';
 el('programmeSelected').textContent='未選択・実戦予想は未接続';
 clearReadiness();
}
function showProgrammeSelection(){
 const track=el('programmeTrack').value;
 const race=Number(el('programmeRace').value);
 const currentDay=el('date').value.replaceAll('-','');
 const found=loadedProgrammeDate===currentDay&&selectedProgramme.find(x=>x.track===track&&x.race===race);
 el('races').replaceChildren();
 clearReadiness();
 if(!found){
  el('programmeSelected').textContent='開催日・競馬場・レースを選んでください。実戦予想は未接続';
  return;
 }
 const name=found.race_name||'レース名未確認',distance=found.distance_m==null?'距離未確認':found.distance_m+'m';
 const info=(programmeDemoActive?'【架空テスト】':'【番組のみ・実出走未確認】')+track+race+'R｜'+name+'｜'+(found.surface||'種別未確認')+' '+distance
  +'｜発走予定 '+(found.post_time||'未確認')
  +'｜頭数 '+(found.headcount==null?'未確認':found.headcount+'頭');
 el('programmeSelected').textContent=info+'｜出走取消・近走・調教・JRA公式の最終確認は未実施';
 const div=document.createElement('div');div.className='race';
 div.textContent=info+'｜総合評価：未作成／3連単：未作成（実戦データ連携前）';
 el('races').append(div);
 updateReadinessAction();
}
function selectProgrammeTrack(){
 const track=el('programmeTrack').value;
 const races=selectedProgramme.filter(x=>x.track===track).sort((a,b)=>a.race-b.race);
 const dropdown=el('programmeRace');
 dropdown.replaceChildren(makeOption('','レースを選択'));
 for(const race of races)dropdown.append(makeOption(race.race,race.race+'R'+(race.post_time?'　'+race.post_time:'')));
 dropdown.disabled=!races.length;
 dropdown.value='';
 showProgrammeSelection();
}
function loadProgrammePicker(rows,day){
 if(!Array.isArray(rows)||rows.length>120||rows.some(x=>!x
   ||!VALID_RACE_TRACKS.includes(x.track)||!Number.isInteger(x.race)
   ||x.race<1||x.race>12||x.racedate!==day
   ||x.programmeOnly!==true||x.horsesVerified!==false))
  throw Error('番組データが正しく照合できませんでした');
 const seen=new Set();
 for(const x of rows){
  const k=x.track+'|'+x.race;
  if(seen.has(k))throw Error('重複したレース情報が含まれています');
  seen.add(k);
 }
 selectedProgramme=rows;loadedProgrammeDate=day;
 const tracks=VALID_RACE_TRACKS.filter(t=>rows.some(x=>x.track===t));
 const dropdown=el('programmeTrack');
 dropdown.replaceChildren(makeOption('','競馬場を選択'));
 for(const track of tracks)dropdown.append(makeOption(track,track+(programmeDemoActive?'（架空）':'')));
 dropdown.value='';dropdown.disabled=!tracks.length;
 el('programmeSelected').textContent=tracks.length?'競馬場を選択してください。予想・馬券は未接続':'この開催日に取得できたレースはありません';
 clearReadiness();
}
function loadOfflineProgrammeDemo(){
 resetProgramme();
 const day='20990101';
 const rows=[
  {racedate:day,track:'東京',race:1,race_name:'架空の東京1R',post_time:'10:05',
   surface:'芝',distance_m:1600,headcount:8,programmeOnly:true,horsesVerified:false},
  {racedate:day,track:'東京',race:2,race_name:'架空の東京2R',post_time:'10:35',
   surface:'ダート',distance_m:1400,headcount:9,programmeOnly:true,horsesVerified:false},
  {racedate:day,track:'京都',race:1,race_name:'架空の京都1R',post_time:'10:00',
   surface:'芝',distance_m:1200,headcount:10,programmeOnly:true,horsesVerified:false}
 ];
 el('date').value='2099-01-01';
 // Only local, invented values. No request, recording, real horse name or betting signal.
 programmeDemoActive=true;
 loadProgrammePicker(rows,day);
 el('programmeDemoNotice').textContent='【架空テスト中】2099年1月1日（実在しない開催日）・実レースではありません。';
 el('programmeSelected').textContent='【架空テスト中】競馬場とレースを選択してください。実戦予想には使用できません。';
 el('message').textContent='架空3Rを画面内で用意しました。競馬場→レースの順に選んでください。JRDBへの通信はありません。';
 el('races').replaceChildren();
}
function safeReadinessCount(n,max){
 if(!Number.isInteger(n)||n<0||n>max)throw Error('資料件数が正しくありません');
 return n;
}
function showSingleRaceReadiness(data,selected,day){
 if(!data||data.version!=='selected-race-readiness-5'
    ||data.date!==day||data.track!==selected.track||data.race!==selected.race
    ||data.sourceSnapshotNotOfficial!==true||data.independentJraConnected!==false
    ||data.officialJraFinalVerification!==false||data.predictionReady!==false
    ||data.bettingReady!==false||data.gradedFactors!==0)
  throw Error('資料が未確認のままかを安全に確認できません');
 const n=safeReadinessCount(data.observedEntries,18);
 const train=safeReadinessCount(data.trainingUnaccounted,n),
       last=safeReadinessCount(data.lastWeekUnaccounted,n),
       past=safeReadinessCount(data.pastRunUnaccounted,n);
 const withdrawn=safeReadinessCount(data.providerWithdrawnCount,n),
       unknown=safeReadinessCount(data.withdrawalFlagUnknownCount,n);
 const research=data.factorResearch;
 if(!research||research.experimental!==true||research.predictionReady!==false
    ||research.remainingFactors!==8)
  throw Error('調教・近走の仮評価に未確認情報があります');
 const distributions=data.experimentalGradeDistributions;
 const labels=['S','A','B','C','未評価'];
 if(!distributions||distributions.experimental!==true
    ||distributions.overallRankReady!==false
    ||distributions.predictionReady!==false)
  throw Error('暫定の個別評価内訳を確認できません');
 const formatExperimental=(item,caption)=>{
  if(!item||Object.keys(item).length!==labels.length
     ||!labels.every(k=>Object.prototype.hasOwnProperty.call(item,k)))
   throw Error('暫定ランク内訳の項目が一致しません');
  const counts=labels.map(k=>safeReadinessCount(item[k],n));
  if(counts.reduce((a,b)=>a+b,0)!==n)throw Error('暫定ランク内訳の頭数が一致しません');
  return {counts,text:caption+'：'+labels.map((k,i)=>k+' '+counts[i]+'頭').join('／')};
 };
 const trialTraining=formatExperimental(distributions.training,'調教');
 const trialRecent=formatExperimental(distributions.recent,'近走');
 const pair=['bothGraded','trainingOnly','recentOnly','neither',
             'sameGrade','trainingHigher','recentHigher',
             'largeDisagreement','bothHigh'].map(k=>safeReadinessCount(research[k],n));
 const [both,trainingOnly,recentOnly,neither,same,trainHigh,recentHigh,large,bothHigh]=pair;
 if(n-trialTraining.counts[4]!==both+trainingOnly
    ||n-trialRecent.counts[4]!==both+recentOnly)
  throw Error('暫定ランクと資料件数が一致しません');
 if(both+trainingOnly+recentOnly+neither!==n
    ||same+trainHigh+recentHigh!==both||large>both||bothHigh>both)
  throw Error('調教・近走の暫定評価が一致しません');
 const materials=data.factorMaterials;
 if(!materials||materials.observedFactors!==3
    ||materials.verifiedFactorCount!==0||materials.unmappedFactors!==7
    ||materials.paceForecastAvailable!==false
    ||materials.overallRankReady!==false||materials.predictionReady!==false
    ||materials.trainingProvisional!==both+trainingOnly
    ||materials.recentProvisional!==both+recentOnly)
  throw Error('10項目の資料の確認状態が不正です');
 const fourth=materials.pastFourthCorner;
 if(!fourth||Object.keys(fourth).length!==4
    ||!['frontObserved','backObserved','mixedObserved','insufficient']
        .every(k=>Object.prototype.hasOwnProperty.call(fourth,k)))
  throw Error('4角位置の資料の内容が不正です');
 const [front,back,mixed,insufficient]=['frontObserved','backObserved',
  'mixedObserved','insufficient'].map(k=>safeReadinessCount(fourth[k],n));
 if(front+back+mixed+insufficient!==n)
  throw Error('4角位置の資料件数が一致しません');
 const entry=data.entryMaterials;
 if(!entry||entry.observedFactorSlots!==6||entry.unmappedFactors!==4
    ||entry.verifiedFactorCount!==0||entry.predictionReady!==false
    ||entry.overallRankReady!==false
    ||entry.pedigreeAptitudeAssessed!==false
    ||entry.drawWeightEffectAssessed!==false
    ||entry.rotationEffectAssessed!==false)
  throw Error('血統・枠・斤量・ローテの資料状態が不正です');
 const ec=entry.entryObservations,ri=entry.rotationIntervals;
 if(!ec||!ri
    ||Object.keys(ec).length!==6||Object.keys(ri).length!==4
    ||!['sireRecorded','maternalSireRecorded','bothPedigreeRecorded',
         'bracketRecorded','weightRecorded','drawAndWeightRecorded']
        .every(k=>Object.prototype.hasOwnProperty.call(ec,k))
    ||!['under14Days','days14to55','days56plus','unknown']
        .every(k=>Object.prototype.hasOwnProperty.call(ri,k)))
  throw Error('血統・枠・斤量・ローテの件数情報が不足しています');
 const [sire,maternal,bothParent,bracket,weight,bothDraw]=[
  'sireRecorded','maternalSireRecorded','bothPedigreeRecorded',
  'bracketRecorded','weightRecorded','drawAndWeightRecorded'
 ].map(k=>safeReadinessCount(ec[k],n));
 const [under14,days14to55,days56plus,intervalUnknown]=[
  'under14Days','days14to55','days56plus','unknown'
 ].map(k=>safeReadinessCount(ri[k],n));
 if(bothParent>Math.min(sire,maternal)||bothDraw>Math.min(bracket,weight)
    ||under14+days14to55+days56plus+intervalUnknown!==n)
  throw Error('血統・枠・斤量・ローテの資料件数が一致しません');
 const personnel=data.personnelBodyMaterials;
 if(!personnel||personnel.observedFactorSlots!==8
    ||personnel.unmappedFactors!==2||personnel.verifiedFactorCount!==0
    ||personnel.jockeyTrainerPerformanceAssessed!==false
    ||personnel.bodyConditionAssessed!==false
    ||personnel.raceDayBodyWeightFetched!==false
    ||personnel.overallRankReady!==false
    ||personnel.predictionReady!==false)
   throw Error('騎手・厩舎・馬体資料の確認状態が不正です');
 const pr=personnel.recorded,pk=[
   'jockeyNameRecorded','jockeyCodeRecorded','trainerNameRecorded',
   'trainerCodeRecorded','bothPersonnelNamesRecorded','bodyTypeRecorded',
   'integrationCodeRecorded','anyConformationRecorded'
 ];
 if(!pr||Object.keys(pr).length!==pk.length
    ||!pk.every(k=>Object.prototype.hasOwnProperty.call(pr,k)))
   throw Error('騎手・厩舎・馬体資料の件数情報が不足しています');
 const [jockeyName,jockeyCode,trainerName,trainerCode,bothPeople,
    bodyType,bodyCode,anyBody]=pk.map(k=>safeReadinessCount(pr[k],n));
 if(bothPeople>Math.min(jockeyName,trainerName)
    ||anyBody<Math.max(bodyType,bodyCode)
    ||anyBody>bodyType+bodyCode)
   throw Error('騎手・厩舎・馬体資料の件数が一致しません');
 if(withdrawn+unknown>n||typeof data.entryCountMatchesSource!=='boolean'
    ||!['良','稍重','重','不良','未確認'].includes(data.sourceGoing)
    ||!['post_time_unknown','other_date','post_time_passed',
         'within_two_hours','more_than_two_hours'].includes(data.prestartWindow))
  throw Error('資料照合結果が不正です');
 const source=data.entryCountMatchesSource?'頭数のみ一致（取消未確定）':'頭数に差異・未確認';
 const timing={
  post_time_unknown:'発走予定未確認',other_date:'別日',
  post_time_passed:'発走予定時刻経過',within_two_hours:'発走2時間以内',
  more_than_two_hours:'発走まで2時間超'
 }[data.prestartWindow];
 if(!['ok','unavailable'].includes(data.venueFetchStatus))
  throw Error('馬場のAPI取得状態を確認できません');
 if(data.venueFetchStatus==='unavailable'&&data.sourceGoing!=='未確認')
  throw Error('馬場未取得と馬場評価が矛盾しています');
 const venueKindLabels={
  permission:'認証・利用権限',rate_limit:'回数制限',
  http:'HTTP応答',inconsistent:'内容不一致',
  provider_response:'応答形式',connection:'通信'
 };
 if(data.venueFetchStatus==='unavailable'
    &&!Object.prototype.hasOwnProperty.call(venueKindLabels,data.venueFailureKind))
  throw Error('馬場APIのエラー区分が不正です');
 const venueWarning=data.venueFetchStatus==='unavailable'
  ?'\\n【注意】JRDB馬場API取得失敗（'+venueKindLabels[data.venueFailureKind]+'）。馬場は未確認。他資料の件数のみ表示。JRA公式照合・予想・買い目は未実施。'
  :'';
 return '【実戦予想はまだ作成できません】'+selected.track+selected.race+'R'
  +venueWarning
  +'\\n出走馬の資料 '+n+'頭｜'+source
  +'\\n調教不足・未対応 '+train+'頭／1週前 '+last+'頭／近走 '+past+'頭'
  +'\\n提供元の取消報告 '+withdrawn+'頭・取消状態不明 '+unknown+'頭'
  +'\\n提供元の馬場 '+data.sourceGoing+'｜'+timing
  +'\\n【S/A/B/Cは調教・近走それぞれの暫定評価（総合ランクではありません）】'
  +'\\n'+trialTraining.text
  +'\\n'+trialRecent.text
  +'\\n調教と近走の暫定評価：両方あり '+both+'頭／片方のみ '+(trainingOnly+recentOnly)+'頭／両方なし '+neither+'頭'
  +'\\n評価差が大きい馬 '+large+'頭（独自仮基準・要再検討）｜どちらも高評価 '+bothHigh+'頭（勝ち馬候補ではありません）'
  +'\\n過去4角位置（展開の材料のみ）：前方観測 '+front+'頭／後方 '+back+'頭／混在 '+mixed+'頭／資料不足 '+insufficient+'頭'
  +'\\n血統資料：父 '+sire+'頭／母父 '+maternal+'頭／両方 '+bothParent+'頭（適性未評価）'
  +'\\n枠・斤量：枠 '+bracket+'頭／斤量 '+weight+'頭／両方 '+bothDraw+'頭（有利不利は未評価）'
  +'\\n前走間隔：14日未満 '+under14+'頭／14〜55日 '+days14to55+'頭／56日以上 '+days56plus+'頭／不明 '+intervalUnknown+'頭'
  +'\\n騎手・厩舎資料：騎手名 '+jockeyName+'頭／騎手コード '+jockeyCode+'頭／調教師名 '+trainerName+'頭／調教師コード '+trainerCode+'頭／両名 '+bothPeople+'頭'
  +'\\n馬体形状資料：体型コード '+bodyType+'頭／総合コード '+bodyCode+'頭／どちらか '+anyBody+'頭（当日の馬体重・増減は未取得）'
  +'\\n10項目の資料：調教・近走の仮評価＋6項目の観測に接続、残り2項目（距離・馬場）はこの確認では未接続（総合ランク未完成）'
  +'\\n10項目評価：未実施｜JRA公式の取消・馬場・発走時刻：未照合'
  +'\\n独立したJRAデータ取得：未接続｜総合評価・3連単：未作成';
}
function showOwnerRunnerResearch(doc,selected){
 const target=el('ownerRunnerResearch');
 target.replaceChildren();target.hidden=true;
 if(doc==null)return;
 if(!doc||doc.version!=='jrdb-owner-runner-research-1'
    ||doc.track!==selected.track||doc.race!==selected.race
    ||doc.researchOnly!==true||doc.privateOwnerOnly!==true
    ||doc.officialJraVerified!==false||doc.overallRankReady!==false
    ||doc.predictionReady!==false||doc.bettingReady!==false
    ||doc.rankBasis!=='unvalidated_training_recent_only'
    ||!Array.isArray(doc.runners)||doc.runners.length>18
    ||doc.runnerCount!==doc.runners.length)
  throw Error('本人用の馬番別資料を安全に確認できません');
 const head=document.createElement('h3');
 head.textContent='馬番別の暫定S/A/B/C（調教・近走のみ）';
 const message=document.createElement('p');
 message.className='owner-runner-caution';
 message.textContent='※ 2項目だけの研究用仮並び。総合ランク・勝率・馬券の買い目ではありません。出走取消とJRA公式は未照合。';
 const list=document.createElement('div');
 list.className='owner-runner-list';
 const seen=new Set();
 const grades=new Set(['S','A','B','C','未評価']);
 const posLabels={frontObserved:'過去4角：前方観測',backObserved:'過去4角：後方観測',
                  mixedObserved:'過去4角：混在',insufficient:'過去4角：資料不足'};
 let both=0,previousOrder=0;
 for(const h of doc.runners){
  if(!h||!Number.isInteger(h.number)||h.number<1||h.number>18
     ||seen.has(h.number)||!grades.has(h.training)||!grades.has(h.recent)
     ||!Object.prototype.hasOwnProperty.call(posLabels,h.pastFourthCorner)
     ||!Number.isInteger(h.completeFactors)||h.completeFactors<0||h.completeFactors>2
     ||h.completeFactors!==Number(h.training!=='未評価')+Number(h.recent!=='未評価'))
   throw Error('馬番別資料の検証に失敗しました');
  seen.add(h.number);
  if(h.completeFactors===2){
   both++;
   if(!Number.isInteger(h.researchOrder)||h.researchOrder<1||h.researchOrder>both
      ||h.researchOrder<previousOrder)
    throw Error('資料用の仮並びが不正です');
   previousOrder=h.researchOrder;
  }else if(h.researchOrder!==null){
   throw Error('資料不足の馬に仮順位を付けられません');
  }
  const row=document.createElement('div');row.className='owner-runner-row';
  const num=document.createElement('span');num.className='owner-runner-number';
  num.textContent=h.number+'番';row.append(num);
  const rank=document.createElement('span');rank.className='owner-runner-label';
  rank.textContent=h.researchOrder==null?'資料不足':'仮'+h.researchOrder+'位';
  row.append(rank);
  for(const [label,value] of [['調教',h.training],['近走',h.recent]]){
   const tag=document.createElement('span');
   tag.className='owner-runner-grade'+(value==='未評価'?'':' grade-'+value);
   tag.textContent=label+' '+value;
   row.append(tag);
  }
  const side=document.createElement('span');side.className='owner-runner-info';
  side.textContent=posLabels[h.pastFourthCorner]+'（展開予想ではありません）';
  row.append(side);list.append(row);
 }
 if(both!==doc.completeTwoFactorCount)throw Error('2項目の確認数が一致しません');
 target.append(head,message,list);target.hidden=false;
}
el('programmeReadiness').onclick=async()=>{
 const selected=chosenProgramme(),day=loadedProgrammeDate;
 if(!enabled||programmeDemoActive||!selected||!/^[0-9]{8}$/.test(day)){
  el('programmeReadinessResult').textContent='資料確認不可：実データ接続済みのレースを選んでください。架空テストは対象外です。';
  return;
 }
 const key=selected.track+'|'+selected.race,serial=++readinessSerial,
       button=el('programmeReadiness');
 button.disabled=true;
 el('ownerRunnerResearch').hidden=true;el('ownerRunnerResearch').replaceChildren();
 el('programmeReadinessResult').textContent='選んだ1レースの資料を一括確認中…（読取専用）';
 try{
  // A single deliberately-triggered owner request, no background polling.
  const data=await request('/api/jrdb/selected-readiness?date='+encodeURIComponent(day)
    +'&track='+encodeURIComponent(selected.track)+'&race='+selected.race);
  if(serial!==readinessSerial||day!==loadedProgrammeDate||!chosenProgramme()
     ||key!==chosenProgramme().track+'|'+chosenProgramme().race||programmeDemoActive)return;
  el('programmeReadinessResult').textContent=showSingleRaceReadiness(data,selected,day);
  showOwnerRunnerResearch(data.runnerResearch,selected);
 }catch(error){
  if(serial===readinessSerial)
   el('programmeReadinessResult').textContent='資料を照合できません：'+error.message+'。実戦予想・買い目は作成しません。';
 }finally{
  if(serial===readinessSerial)updateReadinessAction();
 }
};
el('programmeDemo').onclick=loadOfflineProgrammeDemo;
el('programmeTrack').onchange=selectProgrammeTrack;
el('programmeRace').onchange=showProgrammeSelection;
el('date').value=new Date().toLocaleDateString('sv-SE',{timeZone:'Asia/Tokyo'});
el('date').onchange=()=>{resetProgramme();el('races').replaceChildren();el('message').textContent='開催日を変更しました。出走表を再取得してください。';};
el('load').onclick=async()=>{
 const button=el('load');button.disabled=true;resetProgramme();el('races').replaceChildren();el('message').textContent='開催日の出走表を確認中…';
 try{
  if(!enabled)throw Error('JRDBの実データ連携は未接続です');
  const date=el('date').value.replaceAll('-','');
  if(!/^[0-9]{8}$/.test(date))throw Error('開催日を選んでください');
  const data=await request('/api/jrdb/program?date='+encodeURIComponent(date));
  if(data.programmeOnly!==true||!Array.isArray(data.rows))throw Error('番組以外のデータは表示できません');
  // A response to a previous day must never repopulate a newly selected date.
  if(el('date').value.replaceAll('-','')!==date)throw Error('開催日が変わりました。取得し直してください');
  loadProgrammePicker(data.rows,date);
  el('message').textContent=data.rows.length+'Rを取得。競馬場とレースを選択してください。調教・近走・評価・買い目は未確認です。';
 }catch(e){resetProgramme();el('message').textContent='出走表を表示できません：'+e.message;}
 finally{button.disabled=!enabled;}
};
el('history').onclick=async()=>{
 const b=el('history');b.disabled=true;el('message').textContent='上限8レースの過去馬場を照合中…';el('races').replaceChildren();
 try{
  if(!historyEnabled)throw Error('過去履歴の実行は無効です');
  if(!el('date').value)throw Error('開催日を選んでください');
  const date=el('date').value.replaceAll('-','');
  const reply=await fetch('/api/jrdb/history',{
   method:'POST',credentials:'same-origin',cache:'no-store',
   headers:{'Content-Type':'application/json','X-Keiba-Request':'private'},
   body:JSON.stringify({date,limit:8})
  });
  const data=await reply.json();if(!reply.ok)throw Error(data.error||'照合できませんでした');
  if(data.predictionReady!==false||data.goingSuitabilityAssessed!==false
     ||data.evidenceQuality?.predictionReady!==false
     ||data.evidenceQuality?.predictionConfidenceAssessed!==false
     ||data.tenFactorMaterials?.predictionReady!==false
     ||data.tenFactorMaterials?.bettingReady!==false
     ||data.tenFactorMaterials?.gradedFactors!==0
     ||data.privateHistoryFactors?.version!=='private-course-ground-materials-1'
     ||data.privateHistoryFactors?.predictionReady!==false
     ||data.privateHistoryFactors?.bettingReady!==false
     ||data.privateHistoryFactors?.raceCount!==data.goingSummary?.races?.length
     ||data.allTenFactorSources?.version!=='combined-ten-factor-observations-1'
     ||data.allTenFactorSources?.raceCount!==data.goingSummary?.races?.length
     ||data.allTenFactorSources?.predictionReady!==false
     ||data.allTenFactorSources?.bettingReady!==false
     ||data.realAssessmentPreflight?.version!=='real-assessment-preflight-1'
     ||data.realAssessmentPreflight?.raceCount!==data.goingSummary?.races?.length
     ||data.realAssessmentPreflight?.realGradeReady!==false
     ||data.realAssessmentPreflight?.realPredictionReady!==false
     ||data.realAssessmentPreflight?.purchaseReady!==false)
   throw Error('安全な資料集計以外は表示できません');
  el('message').textContent='照合 '+data.selectedPastRaces+'件／残り '+data.deferredPastRaces
   +'件｜過去番組未取得 '+data.unavailablePastProgrammes
   +'件｜過去馬場未取得 '+data.unavailablePastConditions+'件（適性評価・予想は未実施）';
  for(const race of data.goingSummary.races){
   const quality=data.evidenceQuality.races.find(r=>r.track===race.track&&r.race===race.race);
   if(!quality)throw Error('資料充足度の照合結果が一致しません');
   const materials=data.tenFactorMaterials.races.find(r=>r.track===race.track&&r.race===race.race);
   if(!materials||materials.runnerCount!==quality.runnerCount
      ||materials.predictionReady!==false||materials.bettingReady!==false
      ||materials.gradedFactors!==0)throw Error('10項目の資料確認が一致しません');
   const factors=materials.factors;
   if(!factors||Object.keys(factors).length!==10
      ||!Object.values(factors).every(x=>x.grade==='未評価'&&x.assessmentComplete===false))
     throw Error('未評価以外の資料情報は表示できません');
   const privateFactors=data.privateHistoryFactors.races.filter(
     r=>r.track===race.track&&r.race===race.race);
   if(privateFactors.length!==1)throw Error('コース・馬場の評価資料が一致しません');
   const linked=privateFactors[0];
   const combined=data.allTenFactorSources.races.filter(
     r=>r.track===race.track&&r.race===race.race);
   if(combined.length!==1)throw Error('10項目の資料結合が一致しません');
   const total=combined[0];
   const gateList=data.realAssessmentPreflight.races.filter(
     r=>r.track===race.track&&r.race===race.race);
   if(gateList.length!==1)throw Error('実馬評価の前提条件が一致しません');
   const gate=gateList[0];
   const n=quality.runnerCount;
   const headcounts=['runnerCount','runnersWithComparableCourse',
     'runnersWithKnownGoingComparable','runnersWithWetComparable',
     'runnersMatchingCurrentGoing','runnersWithIncompleteHistory',
     'runnersWithCurrentGoingUnknown'].map(k=>linked[k]);
   if(!headcounts.every(v=>Number.isInteger(v)&&v>=0&&v<=n)
      ||linked.runnerCount!==n
      ||linked.observationOnlyFactors?.join(',')!=='pace,course_distance,ground'
      ||linked.unmappedFactorCount!==5
      ||linked.verifiedFactorCount!==0
      ||linked.suitabilityAssessed!==false
      ||linked.overallRankReady!==false
      ||linked.predictionReady!==false||linked.bettingReady!==false
      ||!Number.isInteger(linked.unknownComparableGoingRuns)
      ||linked.unknownComparableGoingRuns<0
      ||linked.unknownComparableGoingRuns>5*n
      ||linked.runnersWithKnownGoingComparable>linked.runnersWithComparableCourse)
     throw Error('コース・馬場の資料件数が一致しません');
   if(total.runnerCount!==n||total.sourceMaterialSlots!==10
      ||total.provisionalFactorSlots!==2||total.observationOnlySlots!==8
      ||total.unmappedFactorCount!==0||total.verifiedFactorCount!==0
      ||total.raceDayBodyWeightFetched!==false
      ||total.historySuitabilityAssessed!==false
      ||total.jockeyTrainerPerformanceAssessed!==false
      ||total.bodyConditionAssessed!==false
      ||total.officialJraFinalVerification!==false
      ||total.overallRankReady!==false||total.predictionReady!==false
      ||total.bettingReady!==false
      ||!['runnersWithComparableCourse','runnersWithKnownGoingComparable',
           'runnersWithIncompleteHistory','runnersWithBothPersonnelNames',
           'runnersWithConformationCodes'].every(k=>
              Number.isInteger(total[k])&&total[k]>=0&&total[k]<=n)
      ||total.runnersWithComparableCourse!==linked.runnersWithComparableCourse
      ||total.runnersWithKnownGoingComparable!==linked.runnersWithKnownGoingComparable
      ||total.runnersWithIncompleteHistory!==linked.runnersWithIncompleteHistory)
     throw Error('10項目の資料結合に未確認の状態があります');
   const always=[
     'source_use_rights_not_verified',
     'independent_jra_final_not_verified',
     'real_factor_assessments_not_validated',
     'race_day_body_condition_not_verified'
   ];
   const allowed=[
     ...always,'history_lookup_incomplete','course_comparables_missing',
     'going_comparables_missing','personnel_records_partial',
     'conformation_codes_partial','past_run_records_absent','empty_runner_list'
   ];
   const blockers=gate.blockerCodes;
   if(!Array.isArray(blockers)||blockers.length<always.length
      ||blockers.length>allowed.length
      ||new Set(blockers).size!==blockers.length
      ||always.some((code,i)=>blockers[i]!==code)
      ||blockers.some(code=>!allowed.includes(code))
      ||gate.runnerCount!==n||gate.observedTenSlotStructure!==true
      ||gate.verifiedFactorCount!==0
      ||gate.realGradeReady!==false||gate.realPredictionReady!==false
      ||gate.purchaseReady!==false)
     throw Error('実馬評価の未完了条件を確認できません');
   const pendingCounts=[
     'unverifiedRunnerHistory','runnersWithoutCourseComparables',
     'runnersWithoutGoingComparables','runnersWithoutPersonnelNames',
     'runnersWithoutConformationCodes','runnersWithoutRecordedPast'
   ];
   if(!pendingCounts.every(k=>Number.isInteger(gate[k])&&gate[k]>=0&&gate[k]<=n)
      ||gate.unverifiedRunnerHistory!==total.runnersWithIncompleteHistory
      ||gate.runnersWithoutCourseComparables!==n-total.runnersWithComparableCourse
      ||gate.runnersWithoutGoingComparables!==n-total.runnersWithKnownGoingComparable
      ||gate.runnersWithoutPersonnelNames!==n-total.runnersWithBothPersonnelNames
      ||gate.runnersWithoutConformationCodes!==n-total.runnersWithConformationCodes
      ||!Number.isInteger(quality.runnersNoRecordedPast)
      ||gate.runnersWithoutRecordedPast!==quality.runnersNoRecordedPast
      ||((!data.historyComplete||gate.unverifiedRunnerHistory>0
             ||quality.unlinkedPastRuns>0)
          !==blockers.includes('history_lookup_incomplete'))
      ||(gate.runnersWithoutCourseComparables>0)
          !==blockers.includes('course_comparables_missing')
      ||(gate.runnersWithoutGoingComparables>0)
          !==blockers.includes('going_comparables_missing')
      ||(gate.runnersWithoutPersonnelNames>0)
          !==blockers.includes('personnel_records_partial')
      ||(gate.runnersWithoutConformationCodes>0)
          !==blockers.includes('conformation_codes_partial')
      ||(gate.runnersWithoutRecordedPast>0)
          !==blockers.includes('past_run_records_absent')
      ||(n===0)!==blockers.includes('empty_runner_list'))
     throw Error('実馬評価の不足資料件数が一致しません');
   const c=quality.courseComparableSamples,g=quality.knownGoingComparableSamples;
   const counts=[c.none,c.oneOrTwo,c.threePlus,g.none,g.oneOrTwo,g.threePlus];
   if(!counts.every(n=>Number.isInteger(n)&&n>=0)
      ||c.none+c.oneOrTwo+c.threePlus!==quality.runnerCount
      ||g.none+g.oneOrTwo+g.threePlus!==quality.runnerCount)
     throw Error('資料充足度の件数が一致しません');
   if(linked.runnersWithComparableCourse!==c.oneOrTwo+c.threePlus
      ||linked.runnersWithKnownGoingComparable!==g.oneOrTwo+g.threePlus)
     throw Error('比較履歴の頭数が一致しません');
   const div=document.createElement('div');div.className='race';
   div.textContent=race.track+race.race+'R｜重 '+race.heavyComparableRuns
      +'走（3着以内 '+race.heavyTopThreeRuns+'）／不良 '+race.poorComparableRuns
      +'走（3着以内 '+race.poorTopThreeRuns+'）／馬場未照合 '+race.unknownComparableRuns
      +'走｜距離比較 3走以上 '+c.threePlus+'頭・1〜2走 '+c.oneOrTwo+'頭・0走 '+c.none
      +'頭｜馬場比較 3走以上 '+g.threePlus+'頭・1〜2走 '+g.oneOrTwo+'頭・0走 '+g.none
      +'頭｜過去番組の未照合 '+quality.unlinkedPastRuns+'走'
      +'｜10項目の資料：調教 '+factors.training.observedRunnerCount+'/'+materials.runnerCount
      +'頭、近走 '+factors.recent.observedRunnerCount+'/'+materials.runnerCount
      +'頭、距離 '+factors.course_distance.observedRunnerCount+'/'+materials.runnerCount
      +'頭、馬場 '+factors.ground.observedRunnerCount+'/'+materials.runnerCount
      +'頭、残り6項目は未接続'
      +'｜10項目の内部資料：コース比較あり '+linked.runnersWithComparableCourse+'頭'
      +'・馬場比較あり '+linked.runnersWithKnownGoingComparable+'頭'
      +'・履歴未完成 '+linked.runnersWithIncompleteHistory+'頭'
      +'・馬場未確認 '+linked.runnersWithCurrentGoingUnknown+'頭'
      +'｜10項目の資料枠：10/10接続（調教・近走は未検証の暫定基準、残り8項目は観測のみ）'
      +'・騎手・厩舎の両名あり '+total.runnersWithBothPersonnelNames+'頭'
      +'・馬体形状コードあり '+total.runnersWithConformationCodes+'頭（当日の馬体重・増減は未取得）'
      +'｜確定評価 0項目／総合S/A/B/C未作成／予想信頼度：未算定'
      +'｜実馬評価前の必須確認：利用権限・JRA公式・項目別評価基準・当日の馬体状態'
      +'｜不足資料：履歴 '+gate.unverifiedRunnerHistory+'頭'
      +'／距離 '+gate.runnersWithoutCourseComparables+'頭'
      +'／馬場 '+gate.runnersWithoutGoingComparables+'頭'
      +'／騎手厩舎 '+gate.runnersWithoutPersonnelNames+'頭'
      +'／馬体形状 '+gate.runnersWithoutConformationCodes+'頭'
      +'／過去走 '+gate.runnersWithoutRecordedPast+'頭（評価未着手・予想不可）';
   el('races').append(div);
  }
 }catch(e){el('message').textContent=e.message;}
 finally{b.disabled=!historyEnabled;}
};
const operatorNotes=new Map();
el('noteRun').onclick=async()=>{
 const b=el('noteRun');b.disabled=true;
 try{
  if(!el('date').value)throw Error('開催日を選んでください');
  const date=el('date').value.replaceAll('-',''),track=el('noteTrack').value;
  if(!track)throw Error('競馬場を選んでください');
  const race=Number(el('noteRace').value),horseNumber=el('noteHorse').value;
  const factor=el('noteFactor').value,state=el('noteState').value,source=el('noteSource').value;
  if(state==='noted'&&source==='none')
   throw Error('見た資料の種類を選んでください');
  if(state==='unknown'&&source!=='none')
   throw Error('未確認のときは資料の種類を「未選択」にしてください');
  const payload={recordType:'operator_factor_note',date,track,race,
                 horseNumber,factor,state,source};
  const r=await fetch('/api/operator/factor-note',{
   method:'POST',credentials:'same-origin',cache:'no-store',
   headers:{'Content-Type':'application/json','X-Keiba-Request':'private'},
   body:JSON.stringify(payload)
  });
  const data=await r.json();
  if(!r.ok)throw Error(data.error||'入力の確認に失敗しました');
  if(data.version!=='operator-factor-intake-1'
     ||data.recordType!=='operator_factor_note'
     ||data.date!==date||data.track!==track||data.race!==race
     ||data.factor!==factor||data.state!==state||data.sourceKind!==source
     ||data.submittedByOperator!==true||data.saved!==false
     ||data.sourceAuthenticated!==false||data.verifiedBeforePostTime!==false
     ||data.jraOfficialFinalVerification!==false
     ||data.grade!=='未評価'||data.gradedFactorCount!==0
     ||data.predictionReady!==false||data.bettingReady!==false)
    throw Error('未検証の入力として確認できません');
  const key=[date,track,race,horseNumber].join('|');
  const notes=operatorNotes.get(key)||new Map();
  notes.set(factor,state);
  operatorNotes.set(key,notes);
  const viewed=[...notes.values()].filter(v=>v==='noted').length;
  el('noteResult').textContent=track+race+'R・'+Number(horseNumber)+'番｜'
      +'本人が入力した項目 '+notes.size+'/10（資料を見た '+viewed+'／未確認 '
      +(notes.size-viewed)+'）｜保存なし／能力ランク未評価／公式照合未実施';
 }catch(e){el('noteResult').textContent=e.message;}
 finally{b.disabled=false;}
};
let previousManualComparison=null;
el('manualCompare').onclick=async()=>{
 const button=el('manualCompare');button.disabled=true;
 el('manualResults').replaceChildren();
 el('manualMessage').textContent='本人入力の1Rだけを照合中…';
 try{
  if(!manualEnabled)throw Error('本人専用の手入力照合は無効です');
  if(!el('date').value)throw Error('開催日を選んでください');
  const date=el('date').value.replaceAll('-','');
  const track=el('manualTrack').value;
  if(!track)throw Error('競馬場を選んでください');
  const race=Number(el('manualRace').value);
  const horse=el('manualHorse').value;
  const status=el('manualStatus').value;
  if(!horse&&status!=='unknown')throw Error('取消状態を入力する場合は馬番を選んでください');
  const manual={
   date,source:'operator_transcription',
   races:[{track,race,completeRoster:false,
    postTime:el('manualTime').value.trim()||null,
    going:el('manualGoing').value||null,
    surface:el('manualSurface').value||null,
    entries:horse?[{horseNumber:horse,status,jockeyCode:null}]:[]
   }]
  };
  const response=await fetch('/api/jrdb/compare-manual',{
   method:'POST',credentials:'same-origin',cache:'no-store',
   headers:{'Content-Type':'application/json','X-Keiba-Request':'private'},
   body:JSON.stringify(manual)
  });
  const data=await response.json();
  if(!response.ok)throw Error(data.error||'照合できませんでした');
  if(data.officialJraFinalVerification!==false
     ||data.predictionReady!==false||data.bettingReady!==false
     ||data.racesCompared!==1)throw Error('公式確認の状態が不正です');
  const row=data.races.find(x=>x.track===track&&x.race===race);
  if(!row||row.independentSnapshotAuthenticated!==false
     ||row.referenceCollectionFreshnessVerified!==false
     ||row.officialJraFinalVerification!==false
     ||row.predictionReady!==false||row.bettingReady!==false
     ||!Number.isInteger(row.differenceCount)||row.differenceCount<0
     ||!Number.isInteger(row.unknownComparisons)||row.unknownComparisons<0)
    throw Error('照合件数または確認状態が不正です');
  const category={withdrawal:'取消',jockey:'騎手コード',going:'馬場',
    postTime:'発走予定時刻',surface:'芝・ダート',roster:'出走馬一覧'};
  if(!row.differenceCategories
     ||Object.keys(category).some(key=>!Number.isInteger(row.differenceCategories[key])
                                       ||row.differenceCategories[key]<0))
    throw Error('差分項目が不正です');
  const details=Object.keys(category)
    .filter(key=>row.differenceCategories[key]>0)
    .map(key=>category[key]+row.differenceCategories[key]+'件');
  const key=date+'|'+track+'|'+race;
  const before=previousManualComparison&&previousManualComparison.key===key
    ?previousManualComparison.count:null;
  const diff=before===null?'':('｜前回との差分件数 '+before+'→'+row.differenceCount);
  el('manualMessage').textContent=track+race+'R｜入力した範囲の差分 '
    +row.differenceCount+'件'+(details.length?'（'+details.join('、')+'）':'')
    +'｜比較できない項目 '+row.unknownComparisons+'件'+diff
    +'｜出所・最新性の独立認証なし／JRA公式の最終確認：未実施／予想・購入：未接続';
  previousManualComparison={key,count:row.differenceCount};
 }catch(err){el('manualMessage').textContent=err.message;}
 finally{button.disabled=!manualEnabled;}
};
el('raceday').onclick=async()=>{
 const button=el('raceday');button.disabled=true;
 el('message').textContent='出走取消フラグ・馬場の資料を照合中…';
 el('races').replaceChildren();
 try{
  if(!enabled)throw Error('本人用データ接続は無効です');
  if(!el('date').value)throw Error('開催日を選んでください');
  const date=el('date').value.replaceAll('-','');
  const data=await request('/api/jrdb/race-day?date='+encodeURIComponent(date));
  const fresh=data.prestartFreshness;
  const independent=data.independentComparison;
  if(data.predictionReady!==false||data.bettingReady!==false
     ||independent?.predictionReady!==false
     ||independent?.bettingReady!==false
     ||independent?.officialJraFinalVerification!==false
     ||independent?.racesCompared!==0
     ||independent?.racesMissingReference!==data.raceCount
     ||data.racesWithOfficialFinalCheck!==0
     ||fresh?.predictionReady!==false||fresh?.bettingReady!==false
     ||fresh?.officiallyVerifiedRaces!==0)
    throw Error('資料確認の状態が不正です');
  el('message').textContent='JRDB資料：出走取消報告あり '+data.racesWithProviderWithdrawal
   +'R／取消フラグ不明あり '+data.racesWithUnknownFlags
   +'R｜発走2時間以内 '+fresh.racesWithinTwoHours
   +'R（'+fresh.checkedAtJapan+'時点）｜独立JRA参照：未接続｜JRA公式での最終確認：全R未完了';
  for(const race of data.races){
   if(race.finalRaceReady!==false||race.predictionReady!==false
      ||race.officialScratchesVerified!==false||race.officialGoingVerified!==false)
     throw Error('最終確認の状態が不正です');
   const cross=independent.races.find(x=>x.track===race.track&&x.race===race.race);
   if(!cross||cross.independentReferenceProvided!==false
      ||cross.comparisonStatus!=='missing_reference'
      ||cross.officialJraFinalVerification!==false
      ||cross.bettingReady!==false)
     throw Error('独立参照の未接続状態が一致しません');
   const timing=fresh.races.find(x=>x.track===race.track&&x.race===race.race);
   if(!timing||timing.jraOfficialDataFetched!==false
      ||timing.jraScratchesVerified!==false||timing.jraGoingVerified!==false
      ||timing.jraPostTimeVerified!==false||timing.bettingReady!==false)
     throw Error('発走時刻と公式資料の確認が一致しません');
   const windows={post_time_unknown:'発走予定不明',other_date:'別開催日',
     post_time_passed:'発走予定時刻経過',within_two_hours:'発走2時間以内',
     more_than_two_hours:'発走まで2時間超'};
   const ages={no_going_report:'馬場未確認',no_update_timestamp:'更新時刻未確認',
     timestamp_in_future:'更新時刻が未来',recent_reported:'更新記録60分以内',
     old_or_other_date_reported:'更新記録60分超または別日'};
   if(!windows[timing.prestartWindow]||!ages[timing.sourceGoingAgeStatus])
     throw Error('発走前情報の状態が不明です');
   const div=document.createElement('div');div.className='race';
   div.textContent=race.track+race.race+'R｜提供元の取消報告 '+race.providerWithdrawnCount
    +'頭／フラグ不明 '+race.withdrawalFlagUnknownCount
    +'頭｜馬場 '+race.sourceGoing
    +'（'+(ages[timing.sourceGoingAgeStatus]||'更新状況不明')+'）'
    +'｜発走前：'+(windows[timing.prestartWindow]||'時刻未確認')
    +'｜独立照合：未接続／公式の取消・馬場・発走時刻：未確認｜馬券予想：未作成';
   el('races').append(div);
  }
 }catch(e){el('message').textContent=e.message;}
 finally{button.disabled=!enabled;}
};
el('context').onclick=async()=>{el('context').disabled=true;el('message').textContent='コース・馬場の取得状況を照合中…';el('races').replaceChildren();try{if(!el('date').value)throw Error('開催日を選んでください');const data=await request('/api/jrdb/context?date='+encodeURIComponent(el('date').value.replaceAll('-','')));el('message').textContent=data.raceCount+'Rのうちコース条件取得 '+data.courseInfoPresentCount+'R／馬場状態取得 '+data.goingAvailableCount+'R（馬の適性や予想は未評価）';for(const row of data.races){const div=document.createElement('div');div.className='race';div.textContent=row.track+row.race+'R｜'+(row.surface||'種別未確認')+' '+(row.distance_m==null?'距離未確認':row.distance_m+'m')+' '+(row.turn||'回り未確認')+'｜馬場 '+row.going+'｜更新記録 '+(row.conditionUpdateRecorded?'あり':'未確認')+'｜コース・馬場適性：未評価';el('races').append(div);}}catch(e){el('message').textContent=e.message;}finally{el('context').disabled=!enabled;}};
el('coverage').onclick=async()=>{el('coverage').disabled=true;el('message').textContent='全レースの照合中…';el('races').replaceChildren();try{if(!el('date').value)throw Error('開催日を選んでください');const data=await request('/api/jrdb/coverage?date='+encodeURIComponent(el('date').value.replaceAll('-','')));el('message').textContent=data.raceCount+'Rのうち出走馬件数一致 '+data.matchingEntryCounts+'R。最終確認済み0R、予想作成済み0R（取消・調教など未検証）。';for(const row of data.races){const div=document.createElement('div');div.className='race';div.textContent=row.track+row.race+'R｜発走 '+(row.post_time||'未確認')+'｜登録 '+row.observedEntries+'/'+(row.expectedRunners===null?'?':row.expectedRunners)+'頭｜'+row.status+'｜予想：未作成';el('races').append(div);}}catch(e){el('message').textContent=e.message;}finally{el('coverage').disabled=!enabled;}};
el('evidence').onclick=async()=>{el('evidence').disabled=true;el('message').textContent='資料の件数を確認中…';el('races').replaceChildren();try{if(!el('date').value)throw Error('開催日を選んでください');const data=await request('/api/jrdb/evidence?date='+encodeURIComponent(el('date').value.replaceAll('-','')));const preflight=data.assessmentPreflight;el('message').textContent=data.raceCount+'Rのうち資料不足・未対応 '+data.gapRaceCount+'R。評価済み '+preflight.gradedFactors+'/'+preflight.factorCount+'項目。実戦予想：未接続。';const labels={source_record_count_matches:'資料件数一致（内容は未評価）',partial_source_records:'一部のみ資料あり',unknown_or_not_applicable:'資料なし・対象外の可能性',not_mapped_from_provider:'自動紐付け未実装'};for(const row of data.races){const div=document.createElement('div');div.className='race';const detail=preflight.races.find(a=>a.track===row.track&&a.race===row.race);div.textContent=row.track+row.race+'R｜登録 '+row.observedEntries+'/'+(row.expectedRunners==null?'?':row.expectedRunners)+'頭｜調教未対応 '+row.trainingUnaccounted+'／1週前 '+row.lastWeekUnaccounted+'／近走 '+row.pastRunUnaccounted+'頭｜総合評価：未実施';const candidate=data.trainingHypothesis?.races?.find(a=>a.track===row.track&&a.race===row.race);if(candidate){const p=document.createElement('p');const c=candidate.gradeCounts;p.textContent='調教のみ独自暫定：S '+c.S+'／A '+c.A+'／B '+c.B+'／C '+c.C+'／未評価 '+c['未評価']+'（実戦買い目ではありません）';div.append(p)}const form=data.recentHypothesis?.races?.find(a=>a.track===row.track&&a.race===row.race);if(form){const recent=document.createElement('p');const g=form.gradeCounts;recent.textContent='近走のみ独自暫定：S '+g.S+'／A '+g.A+'／B '+g.B+'／C '+g.C+'／未評価 '+g['未評価']+'｜4角位置 '+form.fourthPositionObservations+'件／上がり3F '+form.late3fObservations+'件（相手関係・着差未評価）';div.append(recent)}const position=data.positionObservations?.races?.find(a=>a.track===row.track&&a.race===row.race);if(position){const p=document.createElement('p');const c=position.observations;p.textContent='過去4角位置：前方観測 '+c.frontObserved+'／後方観測 '+c.backObserved+'／混在 '+c.mixedObserved+'／資料不足 '+c.insufficient+'頭（展開予想ではありません）';div.append(p)}const dual=data.dualFactorReadiness?.races?.find(a=>a.track===row.track&&a.race===row.race);if(dual){const p=document.createElement('p');p.textContent='調教・近走の両方が暫定評価可能：'+dual.both+'/'+dual.runnerCount+'頭｜残り8項目未確認・買い目未作成';div.append(p)}if(detail){const exp=document.createElement('details');const head=document.createElement('summary');head.textContent='10項目の評価準備を見る';exp.append(head);const list=document.createElement('ul');for(const item of Object.values(detail.factors)){const li=document.createElement('li');li.textContent=item.label+'：'+(labels[item.sourceStatus]||'未確認')+'｜ランク未評価';list.append(li)}exp.append(list);div.append(exp)}el('races').append(div);}}catch(e){el('message').textContent=e.message;}finally{el('evidence').disabled=!enabled;}};
'''



OWNER_UPDATE_JS = r"""(()=>{'use strict';
/* Authenticated, no-store update detection for iPhone home-screen Web app.
   Only auto-reload the untouched landing page; never discard notebook input. */
const meta=document.querySelector('meta[name="keiba-owner-release"]');
if(!meta||typeof meta.content!=='string'||!meta.content.includes('|'))return;
const loaded=meta.content,landing=location.pathname==='/'||location.pathname==='/preview-v2';
let busy=false,changed=false,notified=false;
document.addEventListener('input',()=>{changed=true},true);
document.addEventListener('change',()=>{changed=true},true);
document.addEventListener('click',e=>{if(e.target&&typeof e.target.closest==='function'&&e.target.closest('button'))changed=true},true);
function offerUpdate(){
 if(notified)return;
 notified=true;
 const bar=document.createElement('aside');bar.className='owner-update-notice';
 bar.setAttribute('role','status');
 const line=document.createElement('p');
 line.textContent='競馬ナインの新しい版があります。編集中の入力が消えないよう、自動更新を止めています。';
 const button=document.createElement('button');
 button.type='button';button.textContent='確認して最新版を開く';
 button.onclick=()=>location.reload();
 bar.append(line,button);document.body.prepend(bar);
}
async function inspectRelease(){
 if(busy||notified||document.visibilityState==='hidden')return;
 busy=true;
 try{
  const r=await fetch('/ui-version',{
   cache:'no-store',credentials:'same-origin',redirect:'manual',
   headers:{'X-Keiba-Request':'private'}
  });
  if(!r.ok)return;
  const txt=await r.text();
  const v=/^uiVersion=([a-zA-Z0-9._-]+)$/m.exec(txt);
  const c=/^renderCommit=([0-9a-fA-F]{12}|not-reported)$/m.exec(txt);
  if(!v||!c)return;
  const latest=v[1]+'|'+c[1];
  if(latest===loaded)return;
  if(landing&&!changed){location.reload();return;}
  offerUpdate();
 }catch(_){
  // Offline, sleeping instance or invalid login: preserve current input.
 }finally{busy=false}
}
window.addEventListener('pageshow',inspectRelease);
document.addEventListener('visibilitychange',()=>{if(document.visibilityState==='visible')inspectRelease()});
})();"""

# Owner-only shared visual shell; never used for API, login or preview responses.
_OWNER_NAV_PAGES = {
    '/': 'home', '/owner-auto-forecast': 'settings', '/owner-win5': 'home',
    '/owner-gmail-setup': 'settings', '/owner-jvlink-compare': 'settings',
    '/owner-backup': 'settings', '/owner-races': 'forecast',
    '/my-scorecard': 'forecast', '/my-tickets': 'results',
    '/owner-decision-audit': 'results', '/owner-jrdb-day-research': 'forecast',
    '/day-pipeline': 'settings', '/jrdb-mail-local': 'settings',
}
_OWNER_NAV_STYLES = frozenset((
    '/app.css', '/owner-auto-forecast.css', '/owner-gmail-setup.css', '/owner-win5.css',
    '/owner-jvlink-compare.css', '/owner-backup.css', '/owner-race-workbench.css',
    '/owner-scorecard.css', '/my-tickets.css', '/owner-decision-audit.css',
    '/owner-jrdb-day-research.css', '/day-pipeline.css', '/jrdb-mail-local.css',
))
_OWNER_NAV_CSS = """
body{background:#081321;color:#eff6ff}
body main{padding-bottom:calc(104px + env(safe-area-inset-bottom,0px))}
body main a{color:#9bcfff}
body main h1{color:#eaf4ff}
body main button:not(:disabled){background-color:#1261b7;color:#fff;border-color:#4c9de5}
body main .owner-main-action{background:#1261b7;color:#fff;border-color:#4c9de5}
body main .owner-home-four a{background:#123653;color:#eff6ff;border-color:#4c9de5}
body main .arc-brand{border-color:#385675}
body main .arc-brand-mark{object-fit:contain;filter:drop-shadow(0 0 7px #68bfff80)}
body main .arc-brand-copy h1{color:#eaf7ff;text-shadow:0 0 12px #63bfffaa}
body main .arc-brand-jp,body main .arc-brand-engine strong{color:#a8dfff}
body main .arc-owner-unified-nav{position:fixed;bottom:0;left:50%;transform:translateX(-50%);width:min(100%,740px);box-sizing:border-box;display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:4px;background:#0a192b;border-top:1px solid #365473;padding:8px 8px calc(8px + env(safe-area-inset-bottom,0px));z-index:40}
body main .arc-owner-unified-nav a{display:flex;align-items:center;justify-content:center;min-height:48px;border-radius:8px;color:#c6d8ea;text-decoration:none;text-align:center;font-size:13px;font-weight:750;padding:0}
body main .arc-owner-unified-nav a[aria-current=page]{background:#173d65;color:#91d0ff;box-shadow:0 0 12px #2585e688}
body main .arc-owner-win5-shortcut{display:flex;align-items:center;justify-content:center;min-height:44px;margin:12px 0;border:1px solid #4c9de5;border-radius:8px;background:#123653;color:#eff6ff}\nbody main .arc-owner-unified-nav a:focus-visible{outline:2px solid #91d0ff}
body main .arc-owner-unified-nav a{flex-direction:column;gap:2px;line-height:1.2}
body main .arc-owner-unified-nav a::before{font-size:19px;line-height:1.15}
body main .arc-owner-unified-nav a:nth-child(1)::before{content:'⌂'}
body main .arc-owner-unified-nav a:nth-child(2)::before{content:'☷'}
body main .arc-owner-unified-nav a:nth-child(3)::before{content:'▥'}
body main .arc-owner-unified-nav a:nth-child(4)::before{content:'⚙'}
"""
def _owner_visual_shell(path, html):
    active = _OWNER_NAV_PAGES[path]
    links = (('home', '/', 'ホーム'),
             ('forecast', '/owner-preday-forecast', '予想'),
             ('results', '/owner-100yen-review', '結果'),
             ('settings', '/owner-gmail-setup', '設定'))
    nav = '<nav class="arc-owner-unified-nav" aria-label="本人用共通メニュー">'
    for key, href, label in links:
        current = ' aria-current="page"' if key == active else ''
        nav += '<a href="' + href + '"' + current + '>' + label + '</a>'
    nav += '</nav>'
    shortcut = '<a class="arc-owner-win5-shortcut" href="/owner-win5">WIN5</a>' if path != '/owner-win5' else ''
    return html.replace('</main>', shortcut + nav + '</main>', 1)


def create_app(settings=None):
    settings = dict(os.environ if settings is None else settings)
    password = settings.get('KEIBA_OWNER_PASSWORD', '')
    username = settings.get('KEIBA_OWNER_USERNAME', 'owner')
    if not isinstance(password, str) or len(password) < 32 or len(set(password)) < 12:
        raise ValueError('Configure a generated owner password of at least 32 characters')
    if not isinstance(username, str) or not username or ':' in username:
        raise ValueError('Invalid owner username')
    # A dev-only HTTP exception must never run with real JRDB access enabled.
    # Codespaces synthetic previews intentionally use this exception but disable JRDB.
    if settings.get("KEIBA_ALLOW_LOCAL_HTTP") == "1" and settings.get("JRDB_PRIVATE_ENABLED") == "1":
        raise ValueError("Private JRDB integration requires HTTPS-only service mode")
    # The public-repo Render free preview is not a licensed data vault.
    # Operator must explicitly provision a vetted owner-only live service.
    if (settings.get("KEIBA_RENDER_PREVIEW_ONLY") == "1"
            and settings.get("JRDB_PRIVATE_ENABLED") == "1"):
        raise ValueError("JRDB integration is prohibited in Render preview mode")
    expected = hashlib.sha256((username + ':' + password).encode()).digest()
    raw_sha = settings.get('RENDER_GIT_COMMIT', '')
    release_sha = raw_sha[:12] if isinstance(raw_sha, str) and re.fullmatch(
        r'[0-9a-fA-F]{7,64}', raw_sha) else 'not-reported'
    release_tag = UI_VERSION + '|' + release_sha
    score_reference = ScoreReferenceCache()
    prestart_material_reference = PrestartMaterialCache()
    # Independent archive secret, domain-separated; never derive from the login password.
    try:
        score_memo_key = hmac.new(archive_signing_secret(settings).encode('utf-8'),
                                  b'arc-owner-score-memo-key-v1', hashlib.sha256).digest()
    except ArchiveUnavailable:
        score_memo_key = None
    score_reference_enabled = (settings.get('KEIBA_RENDER_PRIVATE_ONLY') == '1'
                               and settings.get('KEIBA_RENDER_PREVIEW_ONLY') != '1'
                               and settings.get('JRDB_PRIVATE_ENABLED') == '1'
                               and settings.get('GITHUB_ACTIONS') != 'true')

    def app(environ, start_response):
        def response(code, data, content_type='application/json; charset=utf-8', extra=()):
            if (code == '200 OK' and isinstance(data, str)
                    and settings.get('KEIBA_RENDER_PRIVATE_ONLY') == '1'
                    and settings.get('KEIBA_RENDER_PREVIEW_ONLY') != '1'
                    and environ.get('REQUEST_METHOD', 'GET') == 'GET'):
                visual_path = environ.get('PATH_INFO', '/')
                if content_type.startswith('text/html'):
                    if visual_path in _OWNER_NAV_PAGES:
                        data = _owner_visual_shell(visual_path, data)
                    data = with_home_icon(data)
                elif content_type.startswith('text/css') and visual_path in _OWNER_NAV_STYLES:
                    data += _OWNER_NAV_CSS
            if content_type.startswith('application/json'):
                raw = json.dumps(data, ensure_ascii=False).encode()
            elif isinstance(data, bytes):
                raw = data
            else:
                raw = data.encode()
            headers = [('Content-Type', content_type), ('Content-Length', str(len(raw))),
                       ('Cache-Control', 'no-store, private'), ('Pragma', 'no-cache'),
                       ('X-Content-Type-Options', 'nosniff'), ('X-Frame-Options', 'DENY'),
                       ('Referrer-Policy', 'no-referrer'),
                       ('Content-Security-Policy', "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")]
            if environ.get('wsgi.url_scheme') == 'https':
                headers.append(('Strict-Transport-Security', 'max-age=31536000'))
            start_response(code, headers + list(extra))
            return [raw]

        secure = environ.get('wsgi.url_scheme') == 'https'
        local = settings.get('KEIBA_ALLOW_LOCAL_HTTP') == '1' and environ.get('REMOTE_ADDR') in ('127.0.0.1', '::1')
        if not secure and not local:
            return response('426 Upgrade Required', {'error': 'HTTPS接続が必要です。'})
        path, method = environ.get('PATH_INFO', '/'), environ.get('REQUEST_METHOD', 'GET')
        auth = environ.get('HTTP_AUTHORIZATION', '')
        try:
            scheme, value = auth.split(' ', 1)
            if scheme.lower() != 'basic' or len(value) > 2048:
                raise ValueError()
            credentials = base64.b64decode(value, validate=True)
            valid_basic = hmac.compare_digest(hashlib.sha256(credentials).digest(), expected)
        except (ValueError, TypeError):
            valid_basic = False
        # Signed HttpOnly cookie is derived from the existing strong owner
        # password. It is not a second password and never reaches JavaScript.
        valid_cookie = session_cookie_valid(environ.get('HTTP_COOKIE', ''), expected)
        valid = valid_basic or valid_cookie
        if (method == 'GET' and path == HOME_ICON_SOURCE
                and not environ.get('QUERY_STRING', '')
                and settings.get('KEIBA_RENDER_PRIVATE_ONLY') == '1'
                and settings.get('KEIBA_RENDER_PREVIEW_ONLY') != '1'):
            # iOS may fetch the install icon without a Safari session cookie.
            # Only fixed original artwork is public; every owner data route
            # and the separate protected header logo retain existing auth.
            return response('200 OK', HOME_ICON_PNG, 'image/png')
        if method == 'GET' and path == '/live-revision' and not environ.get('QUERY_STRING', ''):
            # Public GitHub source is already readable. Return ONLY its 12-char
            # build ID, never account status, provider keys, owner data, race
            # material, auth state, predictions, timestamps or server settings.
            # This verifies *deployed code identity*, not JRDB health.
            return response('200 OK', {
                'version': 'owner-live-revision-1',
                'renderCommit': release_sha,
                'revisionOnly': True,
                'jrdbConnectionVerified': False,
                'forecastExecutionVerified': False,
                'ownerDataIncluded': False,
            })
        if method == 'GET' and path == LOGIN_HORSE_MARK_SOURCE and not environ.get('QUERY_STRING', ''):
            # Only the fixed original racing artwork is public on the sign-in
            # screen. The authenticated logo URL and all owner routes remain protected.
            return response('200 OK', HORSE_MARK_PNG, 'image/png')
        if method == 'GET' and path == '/login.css':
            return response('200 OK', LOGIN_CSS, 'text/css; charset=utf-8')
        def login_page(error='', status='200 OK'):
            # Fresh token for each login page; never expose the password or
            # session secret. The token must match a host-only HttpOnly cookie.
            csrf_token, csrf_cookie = new_login_form_csrf()
            html = LOGIN_HTML.replace('__ERROR__', error).replace('__CSRF__', csrf_token)
            if settings.get('KEIBA_RENDER_PRIVATE_ONLY') == '1':
                html = (html.replace('keiba-nine-owner-preview', 'keiba-nine-owner-jrdb')
                            .replace('本人用プレビューへのログイン', 'JRDB本人専用β版へのログイン'))
            return response(status, html, 'text/html; charset=utf-8',
                            extra=[('Set-Cookie', csrf_cookie)])

        if method == 'GET' and path == '/login':
            if valid:
                return response('303 See Other', '', 'text/plain; charset=utf-8',
                                extra=[('Location', '/owner-preday-forecast' if
                                        settings.get('KEIBA_RENDER_PRIVATE_ONLY') == '1' and
                                        settings.get('KEIBA_RENDER_PREVIEW_ONLY') != '1' else '/')])
            # If the password was accepted but this navigation lost its signed
            # cookie, explain the loop instead of silently showing a blank form.
            session_error = (
                'ログイン後の認証情報がブラウザーに保存されていません。'
                'iPhoneのSafariでURLを直接開いて、Cookieを許可して再度お試しください。'
                if environ.get('QUERY_STRING', '') == 'session=check' else ''
            )
            return login_page(session_error)
        if method == 'POST' and path == '/login':
            # No paid data reads and no logs, storage, URL password parameters,
            # cross-site login, or Basic challenge on a failed form submission.
            # The browser-bound CSRF token authenticates a same-browser form
            # submission even when Render or iPhone Safari alters Origin.
            # Still reject explicit cross-site Fetch Metadata unconditionally.
            fetch_site = environ.get('HTTP_SEC_FETCH_SITE', '')
            fetch_ok = fetch_site != 'cross-site'
            type_ok = (environ.get('CONTENT_TYPE', '').split(';')[0].strip().lower()
                       == 'application/x-www-form-urlencoded')
            query_ok = not environ.get('QUERY_STRING', '')
            rejection_kind = 'request'
            rejection_code = ('R1' if not query_ok else
                              'R2' if not fetch_ok else
                              'R4' if not type_ok else 'R5')
            try:
                size = int(environ.get('CONTENT_LENGTH', '0'))
                if not query_ok or not fetch_ok or not type_ok or not 0 < size <= 4096:
                    raise ValueError()
                body = environ['wsgi.input'].read(size)
                if len(body) != size:
                    raise ValueError()
                rejection_code = 'R6'
                fields = parse_qs(body.decode('utf-8', errors='strict'),
                                  keep_blank_values=True, strict_parsing=True,
                                  max_num_fields=3, errors='strict')
                if set(fields) != {'username', 'password', 'login_csrf'} or any(len(v) != 1 for v in fields.values()):
                    raise ValueError()
                rejection_code = 'R3'
                if not login_form_csrf_valid(environ.get('HTTP_COOKIE', ''), fields['login_csrf'][0]):
                    raise ValueError()
                rejection_kind = 'credentials'
                if not owner_credentials_match(fields['username'][0], fields['password'][0],
                                               expected, username):
                    raise ValueError()
            except (ValueError, KeyError, TypeError, UnicodeError):
                detail = (
                    'ログインフォームの検証で止まりました（診断コード：' +
                    rejection_code + '）。このページを再読み込みして試してください。'
                    if rejection_kind == 'request' else
                    'ユーザー名とパスワードが一致しません。RenderのEnvironmentに保存された値を直接コピーしてください。'
                )
                return login_page('ログインできませんでした。' + detail,
                                  status='401 Unauthorized')
            return response('303 See Other', '', 'text/plain; charset=utf-8',
                            extra=[('Location', '/login?session=check'),
                                   ('Set-Cookie', session_cookie(expected))])
        if not valid:
            if method == 'GET' and path in ('/', '/preview-v2', '/my-tickets', '/owner-backup', '/my-scorecard', '/owner-races', '/owner-preday-forecast', '/owner-win5', '/owner-jvlink-compare', '/owner-decision-audit', '/owner-jrdb-day-research', '/owner-auto-forecast', '/owner-gmail-setup', '/owner-review', '/owner-daily-review', '/owner-100yen-review', '/owner-auto-trial', '/research-batch-demo', '/research-validation-demo', '/day-pipeline', '/jrdb-mail-local'):
                return response('303 See Other', '', 'text/plain; charset=utf-8',
                                extra=[('Location', '/login')])
            # Do not summon an iPhone native Basic-password popup when an
            # anonymous stylesheet/script request misses a browser cookie.
            # Explicit Authorization headers are still accepted above.
            if method == 'GET' and path in (
                HORSE_MARK_SOURCE, '/app.js', '/app.css', '/my-tickets.js',
                '/my-tickets.css', '/my-purchases.js', '/research-batch-demo.css',
                '/day-pipeline.css', '/day-pipeline.js',
                '/jrdb-mail-local.js', '/jrdb-mail-local.css', '/jrdb-manual-numbers.js', '/owner-backup.js', '/owner-backup.css', '/owner-scorecard.js', '/owner-scorecard.css', '/owner-race-workbench.js', '/owner-race-workbench.css', '/owner-preday-forecast.js', '/owner-preday-forecast.css', '/owner-win5.css', '/owner-jvlink-compare.js', '/owner-jvlink-compare.css', '/owner-decision-audit.js', '/owner-decision-audit.css', '/owner-gmail-setup.js', '/owner-gmail-setup.css', '/owner-jrdb-day-research.js', '/owner-jrdb-day-research.css', '/owner-auto-forecast.js', '/owner-auto-forecast.css', '/owner-review.js', '/owner-review.css', '/owner-daily-review.js', '/owner-daily-review.css', '/owner-100yen-review.js', '/owner-100yen-review.css', '/owner-auto-trial.js', '/owner-auto-trial.css', '/jra-official-pdf.js', '/jra-web-card.js', '/owner-update.js', '/ui-version'
            ):
                return response('401 Unauthorized', {'error': 'ログインが必要です。'})
            return response('401 Unauthorized', {'error': '本人認証が必要です。'},
                            extra=[('WWW-Authenticate',
                                    'Basic realm="KEIBA NINE private", charset="UTF-8"')])
        if path.startswith('/api/'):
            # Custom header stops cross-origin form submissions; no CORS is granted.
            if environ.get('HTTP_X_KEIBA_REQUEST') != 'private' or environ.get('HTTP_SEC_FETCH_SITE') == 'cross-site':
                return response('403 Forbidden', {'error': '本人用画面から操作してください。'})
        if method == 'GET' and path == HORSE_MARK_SOURCE:
            # Fixed local presentation asset, protected by the same owner auth.
            # No user-supplied paths, data URIs or third-party network calls.
            return response('200 OK', HORSE_MARK_PNG, 'image/png')
        if method == 'GET' and path == '/owner-update.js':
            return response('200 OK', OWNER_UPDATE_JS, 'text/javascript; charset=utf-8')
        if method == 'GET' and path in ('/', '/preview-v2', '/app.js', '/app.css'):
            text, mime = {'/': (HTML, 'text/html; charset=utf-8'),
                          '/preview-v2': (HTML, 'text/html; charset=utf-8'),
                          '/app.js': (JS, 'text/javascript; charset=utf-8'),
                          '/app.css': (CSS, 'text/css; charset=utf-8')}[path]
            if path in ('/', '/preview-v2'):
                text = text.replace('__OWNER_RELEASE__', release_tag)
                private_owner = (settings.get('KEIBA_RENDER_PRIVATE_ONLY') == '1'
                                 and settings.get('KEIBA_RENDER_PREVIEW_ONLY') != '1')
                # The JRDB direct API can be unavailable (e.g. provider 403).
                # Prefer a TODAY-only validated owner-authored preday snapshot,
                # avoiding a redundant paid API attempt from the home screen.
                # This does NOT turn a draft into a formal 10-factor forecast.
                preday_day_label = None
                if private_owner:
                    try:
                        plain = settings.get('KEIBA_OWNER_FORECAST_JSON', '')
                        packed = settings.get(OWNER_FORECAST_ENV_KEY, '')
                        saved = (decode_plain_owner_snapshot(plain) if plain
                                 else decode_forecast(packed) if packed else None)
                        now_day = datetime.fromisoformat(_now_in_jst()).date()
                        if saved and saved['races']:
                            if saved['date'] == now_day.isoformat():
                                preday_day_label = '今日'
                            elif saved['date'] == (now_day + timedelta(days=1)).isoformat():
                                preday_day_label = '明日'
                    except (OwnerForecastError, ValueError, TypeError):
                        preday_day_label = None
                # Configuration is not proof of a received forecast. It is
                # enough to choose the owner landing screen that checks both
                # sources, rather than bypassing the new mark/paddock panel.
                preday_mail_configured = private_owner and (
                    bridge_enabled(settings) or stored_preday_reference_configured(settings))
                primary_route = ('/owner-preday-forecast'
                                 if private_owner else
                                 '/owner-auto-trial')
                primary_label = (preday_day_label + 'の前日参考予想（研究用）'
                                 if preday_day_label else
                                 '全R前日・直前の参考予想' if preday_mail_configured else
                                 '予想を見る（配信状況を確認）' if private_owner else
                                 '暫定予想の研究画面（プレビュー）')
                text = (text.replace('__OWNER_FORECAST_ROUTE__', primary_route)
                            .replace('__OWNER_FORECAST_TITLE__', primary_label)
                            .replace('__OWNER_RESULTS_PRIMARY__',
                                     '<a class="owner-main-action" href="/owner-100yen-review">'
                                     '📊 結果・100円仮想収支</a>' if private_owner else
                                     '<a class="owner-main-action" href="/owner-daily-review">'
                                     '📊 仮想振り返り（プレビュー）</a>')
                            .replace('__OWNER_AUTO_QUICK_LINK__',
                                     '<p class="owner-auto-quick-access">'
                                     '<a class="owner-sub-action" href="/owner-auto-forecast">'
                                     '研究・資料確認（必要なときだけ）'
                                     '</a></p>'
                                     if private_owner else ''))
                if private_owner:
                    text = (text.replace('競馬ナイン｜本人用プレビュー',
                                         '競馬ナイン｜JRDB本人専用β版')
                                .replace('JRDBの2項目研究用試算（実戦予想・JRA照合は未完成）',
                                         'JRDB β版の2項目研究用試算（本人専用）')
                                .replace(
                                  '<a class="owner-main-action" href="/my-scorecard">',
                                  '<a class="owner-sub-action" href="/owner-auto-forecast">'
                                  '② 全場・全Rの自動暫定予想と3連単下書き</a>'
                                  '<a class="owner-sub-action" href="/owner-jrdb-day-research">'
                                  'JRDB全場・全Rの2項目暫定評価を一括表示</a>'
                                  '<a class="owner-sub-action" href="/owner-100yen-review">'
                                  '100円仮想収支（発走前固定分・結果待ちを区別）</a>'
                                  '<a class="owner-main-action" href="/my-scorecard">'
                                ))
            return response('200 OK', text, mime)
        if method == 'GET' and path in (
                '/owner-jrdb-day-research',
                '/owner-jrdb-day-research.js', '/owner-jrdb-day-research.css'):
            if (settings.get('KEIBA_RENDER_PRIVATE_ONLY') != '1'
                    or settings.get('KEIBA_RENDER_PREVIEW_ONLY') == '1'
                    or settings.get('JRDB_PRIVATE_ENABLED') != '1'):
                return response('404 Not Found', {'error': '本人専用β版でのみ利用できます。'})
            body, mime = {
                '/owner-jrdb-day-research': (OWNER_DAY_HTML, 'text/html; charset=utf-8'),
                '/owner-jrdb-day-research.js': (OWNER_DAY_JS, 'text/javascript; charset=utf-8'),
                '/owner-jrdb-day-research.css': (OWNER_DAY_CSS, 'text/css; charset=utf-8'),
            }[path]
            return response('200 OK', body, mime)
        if method == 'GET' and path in (
                '/owner-auto-forecast',
                '/owner-auto-forecast.js', '/owner-auto-forecast.css'):
            if (settings.get('KEIBA_RENDER_PRIVATE_ONLY') != '1'
                    or settings.get('KEIBA_RENDER_PREVIEW_ONLY') == '1'
                    or settings.get('JRDB_PRIVATE_ENABLED') != '1'):
                return response('404 Not Found', {'error': '本人専用β版でのみ利用できます。'})
            body, mime = {
                '/owner-auto-forecast': (AUTO_FORECAST_HTML, 'text/html; charset=utf-8'),
                '/owner-auto-forecast.js': (AUTO_FORECAST_JS + '\n' + JVDATA_HR_REFERENCE_JS,
                                            'text/javascript; charset=utf-8'),
                '/owner-auto-forecast.css': (AUTO_FORECAST_CSS, 'text/css; charset=utf-8'),
            }[path]
            return response('200 OK', body, mime)
        if method == 'GET' and path in ('/owner-auto-trial', '/owner-auto-trial.js', '/owner-auto-trial.css'):
            data, mime = {
                '/owner-auto-trial': (AUTO_HTML, 'text/html; charset=utf-8'),
                '/owner-auto-trial.js': (AUTO_JS, 'text/javascript; charset=utf-8'),
                '/owner-auto-trial.css': (AUTO_CSS, 'text/css; charset=utf-8'),
            }[path]
            return response('200 OK', data, mime)
        if method == 'GET' and path in ('/owner-daily-review', '/owner-daily-review.js', '/owner-daily-review.css'):
            data, mime = {
                '/owner-daily-review': (DAILY_REVIEW_HTML, 'text/html; charset=utf-8'),
                '/owner-daily-review.js': (DAILY_REVIEW_JS, 'text/javascript; charset=utf-8'),
                '/owner-daily-review.css': (DAILY_REVIEW_CSS, 'text/css; charset=utf-8'),
            }[path]
            return response('200 OK', data, mime)
        if method == 'GET' and path in (
                '/owner-100yen-review', '/owner-100yen-review.js', '/owner-100yen-review.css'):
            if (settings.get('KEIBA_RENDER_PRIVATE_ONLY') != '1'
                    or settings.get('KEIBA_RENDER_PREVIEW_ONLY') == '1'):
                return response('404 Not Found', {'error': '本人専用サービスでのみ利用できます。'})
            body, mime = {
                '/owner-100yen-review': (YEN_REVIEW_HTML, 'text/html; charset=utf-8'),
                '/owner-100yen-review.js': (YEN_REVIEW_JS, 'text/javascript; charset=utf-8'),
                '/owner-100yen-review.css': (YEN_REVIEW_CSS, 'text/css; charset=utf-8'),
            }[path]
            if (path == '/owner-100yen-review'
                    and settings.get('GITHUB_ACTIONS') != 'true'
                    and research79_archive_enabled(settings)
                    and archive_enabled(settings)
                    and not archive_setup_status(settings)['requiresOwnerSetup']):
                body = body.replace('data-auto-reference="0"',
                                    'data-auto-reference="1"', 1)
            if path == '/owner-100yen-review' and mail_reference_review_configured(settings):
                body = body.replace('data-auto-mail-reference="0"',
                                    'data-auto-mail-reference="1"', 1)
            return response('200 OK', body, mime)
        if method == 'GET' and path in ('/owner-review', '/owner-review.js', '/owner-review.css'):
            page, mime = {
                '/owner-review': (REVIEW_HTML, 'text/html; charset=utf-8'),
                '/owner-review.js': (REVIEW_JS, 'text/javascript; charset=utf-8'),
                '/owner-review.css': (REVIEW_CSS, 'text/css; charset=utf-8'),
            }[path]
            return response('200 OK', page, mime)
        if method == 'GET' and path in ('/owner-gmail-setup', '/owner-gmail-setup.js', '/owner-gmail-setup.css'):
            page, mime = {
                '/owner-gmail-setup': (GMAIL_SETUP_HTML, 'text/html; charset=utf-8'),
                '/owner-gmail-setup.js': (GMAIL_SETUP_JS, 'text/javascript; charset=utf-8'),
                '/owner-gmail-setup.css': (GMAIL_SETUP_CSS, 'text/css; charset=utf-8'),
            }[path]
            if (path == '/owner-gmail-setup'
                    and settings.get('KEIBA_RENDER_PRIVATE_ONLY') == '1'
                    and settings.get('KEIBA_RENDER_PREVIEW_ONLY') != '1'):
                # The old preview service is not the live owner service.
                # Show the correct destination without reading or exposing secrets.
                page = page.replace(
                    'https://dashboard.render.com/web/srv-dbl61lijnfac73emrshg',
                    'https://dashboard.render.com/web/srv-dbo1m515efls73cl39s0', 1)
                page = page.replace(
                    '<h2>① Gmailから読み込むコードをコピー</h2>',
                    '<h2>既に連携を設定した方</h2>'
                    '<p>旧プレビューで登録済みなら、新規作成の前に'
                    '<a href="https://dashboard.render.com/web/srv-dbl61lijnfac73emrshg" '
                    'target="_blank" rel="noopener noreferrer">旧Renderの設定</a>を確認。'
                    '既存のWebアプリURLとトークンを、④の現行本人用Renderへ直接設定してください。'
                    '値はチャットに送らないでください。</p></section><section>'
                    '<h2>① Gmailから読み込むコードをコピー</h2>', 1)
            return response('200 OK', page, mime)
        if method == 'GET' and path == '/api/owner-automation-readiness':
            # Configuration-only diagnostics. No external reads or writes,
            # no credentials, raw licensed data or claims of live verification.
            if (settings.get('KEIBA_RENDER_PRIVATE_ONLY') != '1'
                    or settings.get('KEIBA_RENDER_PREVIEW_ONLY') == '1'):
                return response('404 Not Found', {'error': '本人専用サービスでのみ利用できます。'})
            if environ.get('QUERY_STRING', ''):
                return response('400 Bad Request', {'error': '入力形式が不正です。'})
            setup = archive_setup_status(settings)
            forecast_date = None
            try:
                plain = settings.get('KEIBA_OWNER_FORECAST_JSON', '')
                packed = settings.get(OWNER_FORECAST_ENV_KEY, '')
                if plain or packed:
                    forecast = (decode_plain_owner_snapshot(plain) if plain
                                else decode_forecast(packed))
                    forecast_date = forecast['date']
            except (OwnerForecastError, ValueError, TypeError, KeyError):
                pass
            return response('200 OK', {
                'version': 'owner-automation-readiness-1',
                'mailConfigured': bridge_enabled(settings),
                'archiveConfigurationReady': archive_enabled(settings) and not setup['requiresOwnerSetup'],
                'storageBackend': setup['storageBackend'],
                'missingEnvironmentKeys': setup['missingEnvironmentKeys'],
                'forecastDate': forecast_date,
                'externalRequests': 0, 'writes': 0,
                'liveConnectionVerified': False, 'formalPredictionVerified': False,
            })
        if method == 'GET' and path == '/api/owner-gmail-script-code':
            # Fixed public source file; no account credential or private mail.
            # The endpoint still requires authentication and a same-origin header.
            try:
                script_file = (Path(__file__).resolve().parents[1] /
                               'integrations/google_apps_script/Code.gs')
                script_code = script_file.read_text(encoding='utf-8')
            except (OSError, UnicodeError):
                return response('503 Service Unavailable',
                                {'error': 'セットアップコードを取得できません。'})
            if not 1000 <= len(script_code) <= 98304:
                return response('503 Service Unavailable',
                                {'error': 'セットアップコードの検査に失敗しました。'})
            return response('200 OK', script_code, 'text/plain; charset=utf-8')
        if method == 'GET' and path in (
                '/owner-decision-audit', '/owner-decision-audit.js', '/owner-decision-audit.css'):
            if (settings.get('KEIBA_RENDER_PRIVATE_ONLY') != '1'
                    or settings.get('KEIBA_RENDER_PREVIEW_ONLY') == '1'):
                return response('404 Not Found',
                                {'error': '本人専用サービスでのみ利用できます。'})
            body, mime = {
                '/owner-decision-audit': (DECISION_HTML, 'text/html; charset=utf-8'),
                '/owner-decision-audit.js': (DECISION_JS, 'text/javascript; charset=utf-8'),
                '/owner-decision-audit.css': (DECISION_CSS, 'text/css; charset=utf-8'),
            }[path]
            return response('200 OK', body, mime)
        if method == 'GET' and path in (
                '/owner-jvlink-compare', '/owner-jvlink-compare.js',
                '/owner-jvlink-compare.css'):
            if (settings.get('KEIBA_RENDER_PRIVATE_ONLY') != '1'
                    or settings.get('KEIBA_RENDER_PREVIEW_ONLY') == '1'):
                return response('404 Not Found', {
                    'error': '本人専用でのみ利用できます。'})
            page, mime = {
                '/owner-jvlink-compare': (VAN_COMPARE_HTML, 'text/html; charset=utf-8'),
                '/owner-jvlink-compare.js': (VAN_COMPARE_JS, 'text/javascript; charset=utf-8'),
                '/owner-jvlink-compare.css': (VAN_COMPARE_CSS, 'text/css; charset=utf-8'),
            }[path]
            return response('200 OK', page, mime)
        if method == 'GET' and path in ('/owner-win5', '/owner-win5.css'):
            if (settings.get('KEIBA_RENDER_PRIVATE_ONLY') != '1'
                    or settings.get('KEIBA_RENDER_PREVIEW_ONLY') == '1'):
                return response('404 Not Found', {'error': '本人専用サービスでのみ利用できます。'})
            page = WIN5_HTML if path == '/owner-win5' else WIN5_CSS
            if path == '/owner-win5':
                query = parse_qs(environ.get('QUERY_STRING', ''), keep_blank_values=True)
                selected = query.get('date', [None])
                if (set(query) - {'date'} or len(selected) != 1
                        or (selected[0] is not None and not re.fullmatch(
                            r'20\d{2}-\d{2}-\d{2}', selected[0]))):
                    return response('400 Bad Request', {'error': '開催日を確認してください。'})
                if settings.get('GITHUB_ACTIONS') != 'true':
                    page = with_schedule_days(page, win5_announced_schedules(), selected[0])
            return response('200 OK', page,
                            'text/html; charset=utf-8' if path == '/owner-win5' else 'text/css; charset=utf-8')
        if method == 'GET' and path in ('/owner-preday-forecast', '/owner-preday-forecast.js', '/owner-preday-forecast.css'):
            page, mime = {
                '/owner-preday-forecast': (FORECAST_HTML, 'text/html; charset=utf-8'),
                '/owner-preday-forecast.js': (FORECAST_JS, 'text/javascript; charset=utf-8'),
                '/owner-preday-forecast.css': (FORECAST_CSS, 'text/css; charset=utf-8'),
            }[path]
            if path == '/owner-preday-forecast':
                chat_raw = settings.get("KEIBA_OWNER_CHAT_REFERENCE_JSON")
                compare_forecast = None
                if chat_raw:
                    try:
                        plain = settings.get("KEIBA_OWNER_FORECAST_JSON", "")
                        compressed = settings.get(OWNER_FORECAST_ENV_KEY, "")
                        if plain or compressed:
                            compare_forecast = (decode_plain_owner_snapshot(plain)
                                                if plain else decode_forecast(compressed))
                    except OwnerForecastError:
                        pass
                query = parse_qs(environ.get("QUERY_STRING", ""), keep_blank_values=True)
                if "chat_date" in query:
                    dates = query["chat_date"]
                    day = dates[0] if len(dates) == 1 and len(query) == 1 else ""
                    page = chat_reference_history(chat_raw, forecast=compare_forecast, selected_day=day)
                elif "chat_history" in query:
                    page = chat_reference_history(chat_raw, forecast=compare_forecast,
                                                  selected_day=None if query == {"chat_history":["1"]} else "")
                else:
                    page = with_current_chat_references(page, chat_raw, forecast=compare_forecast)
                    page = page.replace('<details class="warning forecast-notice">',
                        '<p class="hint"><a href="/owner-preday-forecast?chat_history=1">チャット分析履歴を見る（参考）</a></p>'
                        '<details class="warning forecast-notice">',1)
            return response('200 OK', page, mime)
        if method == 'GET' and path in ('/owner-races', '/owner-race-workbench.js', '/owner-race-workbench.css'):
            code, mime = {
                '/owner-races': (WORKBENCH_HTML, 'text/html; charset=utf-8'),
                '/owner-race-workbench.js': (WORKBENCH_JS, 'text/javascript; charset=utf-8'),
                '/owner-race-workbench.css': (WORKBENCH_CSS, 'text/css; charset=utf-8'),
            }[path]
            return response('200 OK', code, mime)
        if method == 'GET' and path in ('/my-scorecard', '/owner-scorecard.js', '/owner-scorecard.css'):
            code, mime = {
                '/my-scorecard': (SCORE_HTML, 'text/html; charset=utf-8'),
                '/owner-scorecard.js': (SCORE_JS, 'text/javascript; charset=utf-8'),
                '/owner-scorecard.css': (SCORE_CSS, 'text/css; charset=utf-8'),
            }[path]
            return response('200 OK', code, mime)
        if method == 'GET' and path in ('/owner-backup', '/owner-backup.js', '/owner-backup.css'):
            code, mime = {
                '/owner-backup': (BACKUP_HTML, 'text/html; charset=utf-8'),
                '/owner-backup.js': (BACKUP_JS, 'text/javascript; charset=utf-8'),
                '/owner-backup.css': (BACKUP_CSS, 'text/css; charset=utf-8'),
            }[path]
            return response('200 OK', code, mime)
        if method == 'GET' and path in ('/my-tickets', '/my-tickets.js',
                                           '/my-tickets.css', '/my-purchases.js'):
            # Both JS bundles are static; all actual purchase entries remain in
            # localStorage on the owner's browser, never in this Render service.
            notebook = TICKET_HTML.replace('</main>', PURCHASE_HTML + '</main>')
            notebook = notebook.replace('<button id="mSave"', PAT_PREP_HTML + '<button id="mSave"', 1)
            notebook = notebook.replace('__OWNER_RELEASE__', release_tag)
            notebook = notebook.replace(
                '<section id="formationPanel">',
                '<section><h2>調教・近走・適性・血統・展開を評価</h2><p class="muted">手入力した5項目から暫定のS/A/B/Cと総合評価順を計算し、3連単下書きへ渡せます。</p><a href="/my-scorecard">5項目の評価表を開く（自動AI予想ではありません）</a></section><section id="formationPanel">')
            notebook = notebook.replace(
                '<section id="savedPanel">',
                '<section><h2>本人用の一括バックアップ</h2><p class="muted">端末を変える前に、下書き・実購入記録・署名付きの研究例など15種類を端末内でまとめて保存できます。</p><a href="/owner-backup">15種類をまとめてバックアップ・復元</a></section><section id="savedPanel">')
            notebook = notebook.replace(
                '<script src="/my-tickets.js" defer></script>',
                '<script src="/my-tickets.js?v=drafts-v3" defer></script>'
                '<script src="/my-purchases.js?v=ledger-v2" defer></script><script src="/owner-update.js" defer></script>')
            content, mime = {
                '/my-tickets': (notebook, 'text/html; charset=utf-8'),
                '/my-tickets.js': (TICKET_JS + '\n' + PAT_PREP_JS + '\n' + TICKET_HANDOFF_JS, 'text/javascript; charset=utf-8'),
                '/my-tickets.css': (TICKET_CSS + PURCHASE_CSS, 'text/css; charset=utf-8'),
                '/my-purchases.js': (PURCHASE_JS, 'text/javascript; charset=utf-8'),
            }[path]
            return response('200 OK', content, mime)
        if method == 'GET' and path in ('/jrdb-mail-local', '/jrdb-mail-local.js',
                                        '/jrdb-mail-local.css', '/jrdb-manual-numbers.js', '/jra-official-pdf.js', '/jra-web-card.js'):
            # Static code only. Neither licensed mail nor manual JRA numbers
            # transit this service or repository. Separate browser storage.
            page = MAIL_HTML.replace(
                '<section><button id="clearAll"', WEB_CARD_HTML + JRA_PDF_HTML + NUMBERS_HTML + '<section><button id="clearAll"')
            page = page.replace(
                '</body>', '<script src="/jrdb-manual-numbers.js" defer></script><script src="/jra-official-pdf.js" defer></script><script src="/jra-web-card.js" defer></script></body>')
            source, mime = {
                '/jrdb-mail-local': (page, 'text/html; charset=utf-8'),
                '/jrdb-mail-local.js': (MAIL_JS, 'text/javascript; charset=utf-8'),
                '/jrdb-mail-local.css': (MAIL_CSS + NUMBERS_CSS + JRA_PDF_CSS + WEB_CARD_CSS, 'text/css; charset=utf-8'),
                '/jrdb-manual-numbers.js': (NUMBERS_JS, 'text/javascript; charset=utf-8'),
                '/jra-official-pdf.js': (JRA_PDF_JS, 'text/javascript; charset=utf-8'),
                '/jra-web-card.js': (WEB_CARD_JS, 'text/javascript; charset=utf-8'),
            }[path]
            return response('200 OK', source, mime)
        if method == 'GET' and path == '/research-validation-demo':
            # Synthetic-only chronological holdout: no real results,
            # provider requests, model training, persistence or bets.
            return response('200 OK', render_validation_html(build_validation_review()),
                            'text/html; charset=utf-8')
        if method == 'GET' and path == '/research-batch-demo':
            # The fixture never contacts a provider, persists records, or
            # generates a live recommendation; it runs after owner auth.
            return response('200 OK', render_batch_html(build_demo_batch()),
                            'text/html; charset=utf-8')
        if method == 'GET' and path == '/research-batch-demo.css':
            return response('200 OK', BATCH_DEMO_CSS, 'text/css; charset=utf-8')
        if method == 'GET' and path in ('/day-pipeline', '/day-pipeline.css',
                                        '/day-pipeline.js'):
            data, mime = {
                '/day-pipeline': (DAY_PIPELINE_HTML, 'text/html; charset=utf-8'),
                '/day-pipeline.css': (DAY_PIPELINE_CSS, 'text/css; charset=utf-8'),
                '/day-pipeline.js': (DAY_PIPELINE_JS, 'text/javascript; charset=utf-8'),
            }[path]
            return response('200 OK', data, mime)
        if method == 'GET' and path == '/api/deploy-status':
            # On demand only; no user, JRDB, ticket, or credential payload is sent.
            return response('200 OK', inspect_owner_revision(release_sha))
        if method == 'GET' and path == '/ui-version':
            # Authenticated, no-cache diagnostic. Never expose secret values.
            sha = release_sha
            research_first = HTML.index('id="researchPanel"') < HTML.index('<h2>JRDB接続</h2>')
            return response('200 OK', (
                'KEIBA NINE\n'
                'uiVersion=' + UI_VERSION + '\n'
                'researchFirst=' + ('yes' if research_first else 'no') + '\n'
                'renderCommit=' + sha + '\n'
                'note=認証済みの配信コードの識別情報。JRDBやレースの実データは取得しません。'
            ), 'text/plain; charset=utf-8')
        if method == 'GET' and path == '/api/owner-race-evidence':
            raw = settings.get(OWNER_EVIDENCE_ENV_KEY, '')
            if not raw:
                return response('200 OK', {'available': False, 'evidence': None})
            try:
                research = decode_evidence(raw)
            except EvidenceError:
                return response('503 Service Unavailable',
                                {'error': '本人用の根拠メモを確認できません。'})
            return response('200 OK', {'available': True, 'evidence': research})
        if method == 'GET' and path == '/api/owner-daily-review':
            raw = settings.get(OWNER_DAILY_REVIEW_ENV_KEY, '')
            if not raw:
                return response('200 OK', {'available': False, 'review': None})
            try:
                summary = decode_review(raw)
            except ReviewError:
                return response('503 Service Unavailable', {
                    'error': '振り返りレポートの内容を検証できません。'})
            return response('200 OK', {'available': True, 'review': summary})
        if method == 'POST' and path in (
                '/api/owner-freeze-preday', '/api/owner-100yen-verify-receipts'):
            # Private, explicitly initiated, stateless signing/verification.
            # The signed schedule is editorial and NOT independently JRA-verified.
            if (settings.get('KEIBA_RENDER_PRIVATE_ONLY') != '1'
                    or settings.get('KEIBA_RENDER_PREVIEW_ONLY') == '1'
                    or settings.get('GITHUB_ACTIONS') == 'true'):
                return response('404 Not Found', {'error': '本人専用サービスでのみ利用できます。'})
            if (environ.get('QUERY_STRING', '')
                    or environ.get('CONTENT_TYPE', '').split(';')[0].strip().lower()
                    != 'application/json'):
                return response('400 Bad Request', {'error': '入力形式が不正です。'})
            try:
                size = int(environ.get('CONTENT_LENGTH', '0'))
                limit = 128 if path == '/api/owner-freeze-preday' else 70000
                if size <= 0 or size > limit:
                    raise ValueError()
                raw = environ['wsgi.input'].read(size)
                if len(raw) != size:
                    raise ValueError()
                args = json.loads(raw)
                if not isinstance(args, dict):
                    raise ValueError()
                expected_fields = (
                    {'date'} if path == '/api/owner-freeze-preday'
                    else {'date', 'receipts'})
                automatic_archive = (
                    path == '/api/owner-freeze-preday'
                    and set(args) == {'date', 'archiveRequired'}
                    and args['archiveRequired'] is True)
                if set(args) != expected_fields and not automatic_archive:
                    raise ValueError()
                selected = args['date']
                if (not isinstance(selected, str)
                        or not re.fullmatch(r'20\d{2}-\d{2}-\d{2}', selected)
                        or datetime.strptime(selected, '%Y-%m-%d').date().isoformat()
                        != selected):
                    raise ValueError()
            except (ValueError, TypeError, KeyError, UnicodeDecodeError):
                return response('400 Bad Request', {'error': '日付または記録形式が不正です。'})
            if path == '/api/owner-freeze-preday':
                # Automatic requests may never fall back to browser-only
                # receipts. Never enable or provision storage on demand.
                if automatic_archive:
                    now = datetime.fromisoformat(_now_in_jst()).date()
                    if (datetime.strptime(selected, '%Y-%m-%d').date() - now).days not in (0, 1, 2):
                        return response('400 Bad Request', {
                            'error': '自動固定の開催日は本日から2日以内です。'})
                    if not archive_enabled(settings):
                        return response('409 Conflict', {
                            'error': 'サーバー保存が未設定のため自動固定しません。'})
                setup = archive_setup_status(settings)
                if setup['storageBackend'] == 'google_sheets' and setup['requiresOwnerSetup']:
                    return response('503 Service Unavailable', {
                        'code': 'archive_sheets_configuration_required',
                        'error': 'Google Sheetsの発走前保存に必要な設定が不足しています。'})
                stored_plain = settings.get('KEIBA_OWNER_FORECAST_JSON', '')
                stored_forecast = settings.get(OWNER_FORECAST_ENV_KEY, '')
                if not stored_plain and not stored_forecast:
                    return response('200 OK', {
                        'available': False, 'receipts': [],
                        'message': '本人用のサーバー予想が未登録です。'})
                try:
                    forecast = (decode_plain_owner_snapshot(stored_plain)
                                if stored_plain else decode_forecast(stored_forecast))
                    if forecast['date'] != selected:
                        return response('409 Conflict', {
                            'error': '指定日のサーバー予想がありません。'})
                    signing_secret = (archive_signing_secret(settings)
                                      if archive_enabled(settings) else password)
                    report = issue_preview_receipts(forecast, signing_secret, selected)
                    if archive_enabled(settings):
                        receipts = report['receipts']
                        try:
                            archived = save_first_and_read(
                                settings, signing_secret, selected, receipts)
                        except ArchiveDeadlinePassed:
                            # The archive rejected the entire batch before writing.
                            retry_at = datetime.fromisoformat(_now_in_jst())
                            remaining = [
                                receipt for receipt in receipts
                                if datetime.fromisoformat(
                                    receipt['snapshot']['scheduledOffAt']) > retry_at
                            ]
                            if len(remaining) == len(receipts):
                                raise
                            report['skippedStartedRaces'] += len(receipts) - len(remaining)
                            report['issuedRaces'] = len(remaining)
                            if remaining:
                                archived = save_first_and_read(
                                    settings, signing_secret, selected, remaining)
                            else:
                                archived = read_archived_day(
                                    settings, signing_secret, selected)
                        report['receipts'] = archived
                        report['archiveEnabled'] = True
                        report['archiveRecordCount'] = len(archived)
                    else:
                        report['archiveEnabled'] = False
                        report['archiveRecordCount'] = 0
                except ArchiveAuthorizationRequired:
                    return response('503 Service Unavailable', {
                        'code': 'archive_sheets_authorization_required',
                        'error': 'Apps ScriptにGoogle Sheetsのアクセス許可が必要です。'})
                except (OwnerForecastError, ReceiptError, ReviewInputError,
                        ArchiveUnavailable):
                    return response('503 Service Unavailable', {
                        'error': '予想の発走前記録または安全な保存に失敗しました。既存記録は変更されません。'})
                return response('200 OK', {'available': bool(report['receipts']), **report})
            try:
                if archive_enabled(settings):
                    signing_secret = archive_signing_secret(settings)
                    try:
                        predictions = verify_preview_receipts(
                            args['receipts'], signing_secret, selected)
                    except ReceiptError:
                        # Previously signed browser-only records remain
                        # readable while the old owner password is unchanged.
                        predictions = verify_preview_receipts(
                            args['receipts'], password, selected)
                else:
                    predictions = verify_preview_receipts(
                        args['receipts'], password, selected)
                # No independent JRA results feed: all outcomes remain pending.
                report = review_100yen(predictions, [])
            except ArchiveUnavailable:
                return response('503 Service Unavailable', {
                    'error': '署名付き記録の検証設定を確認できません。'})
            except (ReceiptError, ReviewInputError, ValueError, TypeError):
                return response('400 Bad Request', {
                    'error': '署名付き記録を検証できません。集計は更新しません。'})
            return response('200 OK', {
                'available': bool(report['races']),
                'review': report if report['races'] else None,
                'serverSigned': True,
                'captureAuditVerified': False,
                'officialScheduleVerified': False,
                'officialFeedConnected': False})
        if method == 'GET' and path == '/api/owner-prestart-storage-status':
            # A free/read-only readiness check before the owner relies on
            # tomorrow's research picks. Never returns raw tickets, signatures,
            # paid provider records, login tokens or database connection info.
            if (settings.get('KEIBA_RENDER_PRIVATE_ONLY') != '1'
                    or settings.get('KEIBA_RENDER_PREVIEW_ONLY') == '1'
                    or settings.get('GITHUB_ACTIONS') == 'true'):
                return response('404 Not Found',
                                {'error': '本人専用サービスでのみ利用できます。'})
            query = parse_qs(environ.get('QUERY_STRING', ''),
                             keep_blank_values=True)
            kind = query.pop('kind', None)
            if kind is not None and kind != ['research79']:
                return response('400 Bad Request',
                                {'error': '固定記録の種別を確認してください。'})
            if set(query) != {'date'} or len(query['date']) != 1:
                return response('400 Bad Request',
                                {'error': '開催日を正しく選択してください。'})
            selected = query['date'][0]
            try:
                if (not isinstance(selected, str)
                        or not re.fullmatch(r'20\d{2}-\d{2}-\d{2}', selected)
                        or datetime.strptime(selected, '%Y-%m-%d').date().isoformat()
                        != selected):
                    raise ValueError()
            except ValueError:
                return response('400 Bad Request',
                                {'error': '開催日を正しく選択してください。'})
            if kind is not None:
                enabled = research79_archive_enabled(settings)
                count = None
                if enabled:
                    try:
                        count = len(read_research79_day(settings, selected.replace('-', '')))
                    except ArchiveAuthorizationRequired:
                        return response('503 Service Unavailable', {
                            'code': 'archive_sheets_authorization_required',
                            'error': 'Apps ScriptにGoogle Sheetsのアクセス許可が必要です。'})
                    except ArchiveUnavailable:
                        return response('503 Service Unavailable', {
                            'error': '79点固定記録を安全に確認できません。'})
                return response('200 OK', {
                    'version': 'owner-research79-storage-status-1',
                    'date': selected, 'archiveEnabled': enabled,
                    'verifiedServerSignedRaceCount': count,
                    'officialJraVerified': False, 'providerRequests': 0,
                    'actualPurchase': False,
                })
            setup = archive_setup_status(settings)
            if not archive_enabled(settings) or (
                    setup['storageBackend'] == 'google_sheets'
                    and setup['requiresOwnerSetup']):
                return response('200 OK', {
                    'version': 'owner-prestart-storage-status-2',
                    'date': selected, 'archiveEnabled': False,
                    'persistentStorageReady': False,
                    'serverSavedRaceCount': 0,
                    'verifiedServerSignedRaceCount': 0,
                    'storedRaceCoordinates': [], 'storedVenueCounts': [],
                    'completeJraDayVerified': False,
                    'providerRequests': 0, 'officialJraVerified': False,
                    'finalResultsConnected': False,
                    'actualPurchase': False, **setup,
                })
            try:
                signing_secret = archive_signing_secret(settings)
                saved = read_archived_day(settings, signing_secret, selected)
                verified = verify_preview_receipts(saved, signing_secret, selected)
                if len(saved) != len(verified) or len(saved) > 36:
                    raise ReceiptError('Archive confirmation mismatch')
                # Publicly safe metadata only. No source rows, signatures,
                # horse IDs, original tickets or payout numbers in JSON.
                saved_coordinates = summarize_saved_races(verified, selected)
            except ArchiveAuthorizationRequired:
                return response('503 Service Unavailable', {
                    'code': 'archive_sheets_authorization_required',
                    'error': 'Apps ScriptにGoogle Sheetsのアクセス許可が必要です。'})
            except (ArchiveUnavailable, ReceiptError, ReviewInputError):
                return response('503 Service Unavailable', {
                    'error': 'サーバー固定記録の安全な確認ができません。保存完了とは扱えません。'
                })
            return response('200 OK', {
                'version': 'owner-prestart-storage-status-2',
                'date': selected, 'archiveEnabled': True,
                'persistentStorageReady': True,
                'serverSavedRaceCount': len(saved),
                'verifiedServerSignedRaceCount': len(verified),
                'storedRaceCoordinates': saved_coordinates['storedRaceCoordinates'],
                'storedVenueCounts': saved_coordinates['storedVenueCounts'],
                'completeJraDayVerified': False,
                'providerRequests': 0, 'officialJraVerified': False,
                'finalResultsConnected': False, 'actualPurchase': False,
                **setup,
            })
        if method == 'GET' and path in (
                '/api/owner-research79-archive-read', '/api/owner-research79-archive-review'):
            # Separate read-only endpoint: these signatures are not the
            # legacy device signatures. Never imply official settlement.
            if (settings.get('KEIBA_RENDER_PRIVATE_ONLY') != '1'
                    or settings.get('KEIBA_RENDER_PREVIEW_ONLY') == '1'
                    or settings.get('GITHUB_ACTIONS') == 'true'):
                return response('404 Not Found', {'error': '本人専用サービスでのみ利用できます。'})
            query = parse_qs(environ.get('QUERY_STRING', ''), keep_blank_values=True)
            try:
                review = path.endswith('-review')
                offset = 0
                revision = None
                if review and 'offset' in query:
                    raw = query.pop('offset')
                    if len(raw) != 1 or raw[0] not in {str(i) for i in range(0, 36, 4)}:
                        raise ValueError()
                    offset = int(raw[0])
                if review and 'revision' in query:
                    raw = query.pop('revision')
                    if len(raw) != 1 or not re.fullmatch(r'[0-9a-f]{64}', raw[0]):
                        raise ValueError()
                    revision = raw[0]
                if offset and revision is None:
                    return response('400 Bad Request', {
                        'code': 'archive_revision_required',
                        'error': '最初の照合で取得した保存記録の版を指定してください。'})
                if set(query) != {'date'} or len(query['date']) != 1:
                    raise ValueError()
                day = query['date'][0]
                if (not re.fullmatch(r'20\d{6}', day)
                        or datetime.strptime(day, '%Y%m%d').strftime('%Y%m%d') != day):
                    raise ValueError()
            except (ValueError, TypeError):
                return response('400 Bad Request', {'error': '開催日を確認してください。'})
            enabled = research79_archive_enabled(settings)
            if review:
                if not enabled:
                    return response('503 Service Unavailable', {'archiveEnabled': False,
                                    'error': '79点予想のサーバー保存が無効です。'})
                try:
                    report = review_archived_reference_batch(
                        settings, day, offset, expected_revision=revision)
                except ArchiveReviewChanged:
                    return response('409 Conflict', {'code': 'archive_changed'})
                except ArchiveReviewWaitingForStart:
                    return response('409 Conflict', {
                        'code': 'archive_races_not_started',
                        'error': '保存したレースの発走予定時刻を過ぎてから照合できます。'})
                except (ArchiveUnavailable, JraPublicProbeError):
                    return response('503 Service Unavailable', {'error': '保存記録またはJRA結果を確認できません。'})
                except ValueError:
                    return response('400 Bad Request', {'error': '対象日と開始位置を確認してください。'})
                return response('200 OK', report)
            saved = []
            if enabled:
                try:
                    saved = read_research79_day(settings, day)
                    verify_research6_draft_receipts(saved, archive_signing_secret(settings), day)
                except (ArchiveUnavailable, DraftReceiptError):
                    return response('503 Service Unavailable', {'error': '79点固定記録を安全に確認できません。'})
            return response('200 OK', {
                'version': 'owner-research79-archive-read-1', 'date': day,
                'archiveEnabled': enabled, 'persistentStorageReady': enabled,
                'available': bool(saved), 'raceCount': len(saved), 'receipts': saved,
                'researchOnly': True, 'officialJraVerified': False,
                'settlementReady': False, 'actualPurchase': False,
            })
        if method == 'GET' and path == '/api/owner-allocation-readiness':
            # Explicit owner tap only: version/opt-in of the same GAS deployment.
            # No Gmail, archive, provider or credential output.
            if (settings.get('KEIBA_RENDER_PRIVATE_ONLY') != '1'
                    or settings.get('KEIBA_RENDER_PREVIEW_ONLY') == '1'
                    or settings.get('GITHUB_ACTIONS') == 'true'):
                return response('404 Not Found', {'error': '本人専用です。'})
            if environ.get('QUERY_STRING', ''):
                return response('400 Bad Request', {'error': '入力形式が不正です。'})
            return response('200 OK', read_allocation_readiness(settings))
        if method == 'GET' and path == '/api/owner-mail-result-comparison':
            # Opt-in comparison computed in the owner's GAS; no new provider
            # calls, paid mail text, raw results, or archive writes.
            if (settings.get('KEIBA_RENDER_PRIVATE_ONLY') != '1'
                    or settings.get('KEIBA_RENDER_PREVIEW_ONLY') == '1'
                    or settings.get('GITHUB_ACTIONS') == 'true'):
                return response('404 Not Found', {'error': '本人専用です。'})
            query = parse_qs(environ.get('QUERY_STRING', ''), keep_blank_values=True)
            if set(query) != {'date'} or len(query['date']) != 1:
                return response('400 Bad Request', {'error': '開催日を確認してください。'})
            try:
                report = read_mail_result_comparison(settings, query['date'][0],
                    now=datetime.fromisoformat(_now_in_jst()))
            except MailReferenceUnavailable:
                return response('503 Service Unavailable', {
                    'error': '成績メール照合を確認できません。GASの対応版と有効化を確認してください。'})
            except ValueError:
                return response('400 Bad Request', {'error': '開催日を確認してください。'})
            return response('200 OK', report)
        if method == 'GET' and path == '/api/owner-mail-reference-review':
            # The owner's GAS trigger has already fixed the candidates.
            # No browser predictions, new paid requests or record writes.
            if (settings.get('KEIBA_RENDER_PRIVATE_ONLY') != '1'
                    or settings.get('KEIBA_RENDER_PREVIEW_ONLY') == '1'
                    or settings.get('GITHUB_ACTIONS') == 'true'):
                return response('404 Not Found', {'error': '本人専用です。'})
            query = parse_qs(environ.get('QUERY_STRING', ''), keep_blank_values=True)
            if (set(query) not in ({'date', 'offset'}, {'date', 'offset', 'revision'})
                    or any(len(values) != 1 for values in query.values())):
                return response('400 Bad Request', {'error': '開催日を確認してください。'})
            try:
                raw_offset = query['offset'][0]
                revision = query.get('revision', [None])[0]
                if (not re.fullmatch(r'(?:0|[1-9][0-9]?)', raw_offset)
                        or (revision is not None and not re.fullmatch(r'[a-f0-9]{64}', revision))
                        or (int(raw_offset) > 0 and revision is None)):
                    raise ValueError()
                report = review_mail_reference_batch(
                    settings, query['date'][0], int(raw_offset), revision=revision,
                    now=datetime.fromisoformat(_now_in_jst()))
            except ArchiveReviewChanged:
                return response('409 Conflict', {'code': 'archive_changed',
                    'error': '保存記録が増えました。再確認してください。'})
            except MailReferenceUnavailable:
                return response('503 Service Unavailable', {
                    'error': '前情・直前の自動保存設定または保存記録の接続を確認できません。'})
            except ValueError:
                return response('400 Bad Request', {'error': '開催日を確認してください。'})
            return response('200 OK', report)
        if method == 'GET' and path == '/api/owner-archive-read':
            # Opt-in Postgres retrieval: original, server-signed prestart
            # research receipts ONLY, never raw JRDB data, credentials,
            # actual purchases, predictions, results or mutable ticket state.
            # No persistent DB is provisioned by this endpoint.
            if (settings.get('KEIBA_RENDER_PRIVATE_ONLY') != '1'
                    or settings.get('KEIBA_RENDER_PREVIEW_ONLY') == '1'
                    or settings.get('GITHUB_ACTIONS') == 'true'):
                return response('404 Not Found',
                                {'error': '本人専用サービスでのみ利用できます。'})
            query = parse_qs(environ.get('QUERY_STRING', ''),
                             keep_blank_values=True)
            if set(query) != {'date'} or len(query['date']) != 1:
                return response('400 Bad Request',
                                {'error': '開催日を正しく選択してください。'})
            selected = query['date'][0]
            try:
                if (not re.fullmatch(r'20\d{2}-\d{2}-\d{2}', selected)
                        or datetime.strptime(selected, '%Y-%m-%d').date().isoformat()
                        != selected):
                    raise ValueError()
            except ValueError:
                return response('400 Bad Request',
                                {'error': '開催日を正しく選択してください。'})
            if not archive_enabled(settings):
                return response('200 OK', {
                    'archiveEnabled': False, 'persistentStorageReady': False,
                    'available': False, 'raceCount': 0, 'receipts': [],
                    'officialScheduleVerified': False,
                    'captureAuditVerified': False,
                    'officialFeedConnected': False, 'actualPurchase': False,
                })
            try:
                signing_secret = archive_signing_secret(settings)
                saved = read_archived_day(settings, signing_secret, selected)
                # Even if a lower-level archive adapter changes, no record
                # is served without independent timestamp/ticket verification.
                verified = verify_preview_receipts(saved, signing_secret, selected)
                if len(saved) != len(verified):
                    raise ReceiptError('Unverified archived receipt count')
            except (ArchiveUnavailable, ReceiptError, ReviewInputError):
                return response('503 Service Unavailable', {
                    'error': 'サーバーの固定済み記録を安全に確認できません。'
                })
            return response('200 OK', {
                'archiveEnabled': True, 'persistentStorageReady': True,
                'available': bool(saved), 'raceCount': len(saved),
                'receipts': saved,
                'officialScheduleVerified': False,
                'captureAuditVerified': False,
                'officialFeedConnected': False, 'actualPurchase': False,
            })
        if method == 'GET' and path == '/api/owner-100yen-archived':
            # Read-only, derived summary of archived signed tickets.
            # Never return raw paid JRDB records, credentials, or receipts.
            if (settings.get('KEIBA_RENDER_PRIVATE_ONLY') != '1'
                    or settings.get('KEIBA_RENDER_PREVIEW_ONLY') == '1'
                    or settings.get('GITHUB_ACTIONS') == 'true'):
                return response('404 Not Found', {'error': '本人専用サービスでのみ利用できます。'})
            query = parse_qs(environ.get('QUERY_STRING', ''), keep_blank_values=True)
            if (set(query) != {'date'} or len(query['date']) != 1):
                return response('400 Bad Request', {'error': '開催日を選択してください。'})
            selected = query['date'][0]
            try:
                if (not isinstance(selected, str)
                        or not re.fullmatch(r'20\d{2}-\d{2}-\d{2}', selected)
                        or datetime.strptime(selected, '%Y-%m-%d').date().isoformat()
                        != selected):
                    raise ValueError()
            except ValueError:
                return response('400 Bad Request', {'error': '開催日を選択してください。'})
            if not archive_enabled(settings):
                return response('200 OK', {
                    'archiveEnabled': False, 'available': False, 'review': None,
                    'officialScheduleVerified': False,
                    'officialFeedConnected': False})
            try:
                signing_secret = archive_signing_secret(settings)
                saved = read_archived_day(settings, signing_secret, selected)
                predictions = verify_preview_receipts(saved, signing_secret, selected)
                report = review_100yen(predictions, [])
            except (ArchiveUnavailable, ReceiptError, ReviewInputError):
                return response('503 Service Unavailable', {
                    'error': '本人専用の保存済み記録を安全に照合できません。'})
            return response('200 OK', {
                'archiveEnabled': True, 'available': bool(report['races']),
                'review': report if report['races'] else None,
                'officialScheduleVerified': False,
                'officialFeedConnected': False})
        if method == 'GET' and path == '/api/owner-100yen-review':
            # Result-source authentication and immutable prestart capture are NOT
            # connected yet. Never promote manually asserted official results.
            if (settings.get('KEIBA_RENDER_PRIVATE_ONLY') != '1'
                    or settings.get('KEIBA_RENDER_PREVIEW_ONLY') == '1'):
                return response('404 Not Found', {'error': '本人専用サービスでのみ利用できます。'})
            query = parse_qs(environ.get('QUERY_STRING', ''), keep_blank_values=True)
            if (set(query) != {'date'} or len(query['date']) != 1):
                return response('400 Bad Request', {'error': '開催日を正しく選択してください。'})
            selected = query['date'][0]
            if not re.fullmatch(r'20\d{2}-\d{2}-\d{2}', selected):
                return response('400 Bad Request', {'error': '開催日を正しく選択してください。'})
            try:
                if datetime.strptime(selected, '%Y-%m-%d').date().isoformat() != selected:
                    raise ValueError()
            except ValueError:
                return response('400 Bad Request', {'error': '開催日を正しく選択してください。'})
            stored = settings.get('KEIBA_OWNER_FROZEN_PREDICTIONS_JSON', '')
            if not stored:
                return response('200 OK', {
                    'available': False, 'review': None,
                    'captureAuditVerified': False, 'officialFeedConnected': False})
            try:
                predictions = decode_frozen_snapshots(stored, selected)
                report = review_100yen(predictions, [])
            except (FrozenSnapshotError, ReviewInputError, ValueError, TypeError):
                return response('503 Service Unavailable', {
                    'error': '発走前固定済みの予想データを安全に検証できません。'})
            return response('200 OK', {
                'available': bool(report['races']), 'review': report if report['races'] else None,
                'captureAuditVerified': False, 'officialFeedConnected': False})
        if method == 'GET' and path in (
                '/api/owner-preday-mail-calendar', '/api/owner-preday-mark-reference',
                '/api/owner-sokaku-calendar'):
            # The derived candidate reference is separately authenticated and
            # not a formal forecast, score or write. No raw paid source rows.
            mark_reference = path == '/api/owner-preday-mark-reference'
            sokaku = path == '/api/owner-sokaku-calendar'
            projection_key = 'reference' if mark_reference else 'calendar'
            read_projection = (fetch_sokaku_calendar if sokaku else
                               fetch_preday_mark_reference if mark_reference else fetch_preday_mail_calendar)
            if (settings.get('KEIBA_RENDER_PRIVATE_ONLY') != '1'
                    or settings.get('KEIBA_RENDER_PREVIEW_ONLY') == '1'
                    or settings.get('GITHUB_ACTIONS') == 'true'):
                return response('404 Not Found', {'error': '本人専用サービスでのみ利用できます。'})
            query = parse_qs(environ.get('QUERY_STRING', ''), keep_blank_values=True)
            if set(query) != {'date'} or len(query['date']) != 1:
                return response('400 Bad Request', {'error': '開催日を正しく選択してください。'})
            day = query['date'][0]
            now = datetime.fromisoformat(_now_in_jst())
            try:
                selected = datetime.strptime(day, '%Y-%m-%d').date()
                if (selected.isoformat() != day
                        or (selected - now.date()).days not in range(4 if sokaku else 3)):
                    raise ValueError()
            except ValueError:
                return response('400 Bad Request', {'error': '対象の開催日を確認してください。'})
            try:
                projection = read_projection(settings, day, now=now)
            except BridgeUnavailable:
                return response('503 Service Unavailable', {
                    'available': False, 'code': ('sokaku_bridge_unverified' if sokaku else
                                                'preday_mark_bridge_unverified' if mark_reference
                                                else 'preday_mail_bridge_unverified'),
                    'error': ('想確メールの受信状況を確認できません。' if sokaku
                              else '前日メールの受信状況を確認できません。')})
            if projection is None:
                return response('200 OK', {'available': False, 'configured': False,
                                           projection_key: None})
            return response('200 OK', {'available': projection['available'], 'configured': True,
                                       projection_key: projection})
        if method == 'GET' and path == '/api/owner-live-notes':
            # Gmail bridge credentials only exist server-side. This endpoint
            # remains owner-authenticated and never changes forecasts/purchases.
            try:
                notes, sync = load_owner_live_notes(settings)
            except BridgeUnavailable:
                return response('503 Service Unavailable', {
                    'error': '当日の追加情報を検証できません。'})
            if notes is None:
                if sync['configured']:
                    return response('200 OK', {
                        'available': False, 'notes': None, 'sync': sync})
                return response('200 OK', {'available': False, 'notes': None})
            result = {'available': True, 'notes': notes}
            if sync['configured']:
                result['sync'] = sync
            return response('200 OK', result)
        if method == 'POST' and path in (
                '/api/owner-decision-freeze', '/api/owner-decision-verify'):
            # Only the authenticated owner may initiate or verify an editorial
            # prestart decision receipt. Neither operation fetches JRDB/JRA,
            # stores server-side captures, revises picks or confirms results.
            if (settings.get('KEIBA_RENDER_PRIVATE_ONLY') != '1'
                    or settings.get('KEIBA_RENDER_PREVIEW_ONLY') == '1'
                    or settings.get('GITHUB_ACTIONS') == 'true'):
                return response('404 Not Found',
                                {'error': '本人専用サービスでのみ利用できます。'})
            if (environ.get('QUERY_STRING', '')
                    or environ.get('CONTENT_TYPE', '').split(';')[0].strip().lower()
                    != 'application/json'):
                return response('400 Bad Request',
                                {'error': '入力形式が不正です。'})
            try:
                size = int(environ.get('CONTENT_LENGTH', '0'))
                freeze = path == '/api/owner-decision-freeze'
                if size <= 0 or size > (128 if freeze else 50000):
                    raise ValueError()
                raw = environ['wsgi.input'].read(size)
                if len(raw) != size:
                    raise ValueError()
                args = json.loads(raw)
                if (type(args) is not dict
                        or set(args) != ({'date'} if freeze
                                         else {'date', 'captures'})
                        or type(args.get('date')) is not str
                        or not re.fullmatch(r'20\d{2}-\d{2}-\d{2}',
                                            args['date'])):
                    raise ValueError()
                selected = datetime.strptime(
                    args['date'], '%Y-%m-%d').date().isoformat()
                if selected != args['date']:
                    raise ValueError()
            except (ValueError, TypeError, UnicodeError, KeyError):
                return response('400 Bad Request',
                                {'error': '開催日または記録の形式が不正です。'})
            try:
                secret = (archive_signing_secret(settings)
                          if archive_enabled(settings) else password)
                if freeze:
                    plain = settings.get('KEIBA_OWNER_FORECAST_JSON', '')
                    packed = settings.get(OWNER_FORECAST_ENV_KEY, '')
                    if not plain and not packed:
                        return response('200 OK', {
                            'available': False, 'captures': [],
                            'reason': 'reference_not_registered'})
                    forecast = (decode_plain_owner_snapshot(plain) if plain
                                else decode_forecast(packed))
                    if forecast['date'] != selected:
                        return response('409 Conflict', {
                            'error': 'この日の本人用参考予想は登録されていません。'})
                    report = issue_decision_captures(
                        forecast, secret, selected)
                    return response('200 OK', {
                        'available': bool(report['captures']), **report})
                report = verify_decision_captures(
                    args['captures'], secret, selected)
                return response('200 OK', report)
            except (OwnerForecastError, DecisionReceiptError,
                    ArchiveUnavailable):
                return response('400 Bad Request', {
                    'error': '発走前の判断記録を安全に確認できません。'
                             '古い記録は書き換えていません。'})
        if method == 'GET' and path == '/api/owner-stage-forecast':
            if (settings.get('KEIBA_RENDER_PRIVATE_ONLY') != '1'
                    or settings.get('KEIBA_RENDER_PREVIEW_ONLY') == '1'
                    or settings.get('GITHUB_ACTIONS') == 'true'):
                return response('404 Not Found', {'error': '本人専用です。'})
            query = parse_qs(environ.get('QUERY_STRING', ''), keep_blank_values=True)
            if set(query) != {'date'} or len(query['date']) != 1:
                return response('400 Bad Request', {'error': '開催日を指定してください。'})
            try:
                report = fetch_stage_forecasts(settings, query['date'][0],
                    now=datetime.fromisoformat(_now_in_jst()))
            except BridgeUnavailable:
                return response('503 Service Unavailable', {'error': '段階別メール未確認。'})
            return response('200 OK', {'available': bool(report and (report['earlyCount'] or report['finalCount'])),
                                       'stage': report})
        if method == 'GET' and path == '/api/owner-chat-alpha':
            # Separate, exact-date owner-authored comparison; no model/provider
            # requests, official result assertions, score or receipt mutations.
            if (settings.get('KEIBA_RENDER_PRIVATE_ONLY') != '1'
                    or settings.get('KEIBA_RENDER_PREVIEW_ONLY') == '1'
                    or settings.get('GITHUB_ACTIONS') == 'true'):
                return response('404 Not Found', {'error': '本人専用です。'})
            query = parse_qs(environ.get('QUERY_STRING', ''), keep_blank_values=True)
            if set(query) != {'date'} or len(query['date']) != 1:
                return response('400 Bad Request', {'error': '開催日を指定してください。'})
            try:
                report = load_chat_alpha(settings, query['date'][0],
                                         now=datetime.fromisoformat(_now_in_jst()))
            except ChatAlphaError:
                return response('503 Service Unavailable',
                                {'error': 'ChatGPT補正の資料を確認できません。'})
            return response('200 OK', {'available': bool(report and report['raceCount']),
                                       'comparison': report})
        if method == 'GET' and path == '/api/owner-score-reference':
            # Read only the already-computed bounded private projection.
            # No provider calls, storage writes or new paid request.
            if not score_reference_enabled:
                return response('404 Not Found', {'error': '本人用参考点は未設定です。'})
            query = parse_qs(environ.get('QUERY_STRING', ''), keep_blank_values=True)
            if set(query) != {'date'} or len(query['date']) != 1:
                return response('400 Bad Request', {'error': '開催日を指定してください。'})
            try:
                report = score_reference.read(query['date'][0],
                    now=datetime.fromisoformat(_now_in_jst()))
            except (ValueError, TypeError):
                return response('400 Bad Request', {'error': '開催日を確認してください。'})
            if report["available"] and score_memo_key is not None:
                try:
                    report["memo"] = seal_score_memo(report, score_memo_key)
                except (ValueError, TypeError, KeyError):
                    pass
            return response('200 OK', report)
        if method == 'POST' and path == '/api/owner-score-reference-restore':
            # Restore only signed, bounded prior reference points into memory.
            # Auth and private same-origin header are checked above. No writes
            # to research receipts, external provider calls or archive calls.
            if not score_reference_enabled or score_memo_key is None:
                return response('404 Not Found', {'error': '参考点の端末保存は未設定です。'})
            if (environ.get('QUERY_STRING', '')
                    or environ.get('CONTENT_TYPE', '').split(';')[0].strip().lower()
                    != 'application/json'):
                return response('400 Bad Request', {'error': '入力形式が不正です。'})
            try:
                size = int(environ.get('CONTENT_LENGTH', '0'))
                if not 0 < size <= MAX_BODY:
                    raise ValueError()
                raw = environ['wsgi.input'].read(size)
                if len(raw) != size:
                    raise ValueError()
                body = json.loads(raw)
                if not isinstance(body, dict) or set(body) != {'date', 'memo'}:
                    raise ValueError()
                report = score_reference.restore(body['memo'], score_memo_key, body['date'],
                    now=datetime.fromisoformat(_now_in_jst()))
                if report["available"]:
                    report["memo"] = seal_score_memo(report, score_memo_key)
            except (ValueError, TypeError, KeyError, OverflowError):
                return response('400 Bad Request', {'error': '参考点の署名・開催日を確認してください。'})
            return response('200 OK', report)
        if method == 'GET' and path == '/api/owner-preday-forecast':
            # Only owner-authenticated, same-origin requests reach this endpoint.
            # Render's private env holds a compressed editorial forecast, not
            # licensed JRDB email rows, provider indices or actual wagers.
            stored_plain = settings.get('KEIBA_OWNER_FORECAST_JSON', '')
            stored_forecast = settings.get(OWNER_FORECAST_ENV_KEY, '')
            # A default forecast screen can hand off to the EXISTING same-day
            # weekend auto-draft screen if BOTH saved sources are empty.
            # This is only a date/configuration hint: no provider calls, writes,
            # approval of new paid reads, or proof of actual data publication.
            delivery = {}
            if (settings.get('KEIBA_RENDER_PRIVATE_ONLY') == '1'
                    and settings.get('KEIBA_RENDER_PREVIEW_ONLY') != '1'
                    and settings.get('GITHUB_ACTIONS') != 'true'
                    and archive_enabled(settings)):
                delivery['autoArchiveEnabled'] = True
            if score_reference_enabled and score_reference.has_snapshot():
                delivery['scoreReferenceEnabled'] = True
            if (settings.get('KEIBA_RENDER_PRIVATE_ONLY') == '1'
                    and settings.get('KEIBA_RENDER_PREVIEW_ONLY') != '1'
                    and settings.get('GITHUB_ACTIONS') != 'true'
                    and (bridge_enabled(settings) or stored_preday_reference_configured(settings))):
                delivery['predayMailCalendarEnabled'] = True
                delivery['predayMarkReferenceEnabled'] = True
            if wakusoku_reference_configured(settings):
                delivery['predayMarkReferenceEnabled'] = True
            if stage_forecast_configured(settings):
                delivery['stageForecastEnabled'] = True
            if chat_alpha_configured(settings):
                delivery['chatAlphaEnabled'] = True
            if settings.get('GITHUB_ACTIONS') != 'true' and sokaku_calendar_configured(settings):
                delivery['sokakuCalendarEnabled'] = True
            delivery_now = datetime.fromisoformat(_now_in_jst())
            today = delivery_now.date()
            if score_reference_enabled and settings.get('KEIBA_PRESTART_BODY_ENABLED') == '1':
                prestart_material = prestart_material_reference.read(now=delivery_now)
                if prestart_material is not None:
                    delivery['prestartMaterialReference'] = prestart_material
            if (today.weekday() in (5, 6)
                    and settings.get('JRDB_PRIVATE_ENABLED') == '1'
                    and settings.get('KEIBA_RENDER_PRIVATE_ONLY') == '1'
                    and settings.get('KEIBA_RENDER_PREVIEW_ONLY') != '1'
                    and settings.get('GITHUB_ACTIONS') != 'true'
                    and approved_api_base(settings.get('JRDB_API_BASE_URL', ''))
                    and all(settings.get(k) for k in ('JRDB_API_KEY', 'JRDB_AUTH_KEY'))):
                delivery['existingAutoRouteDay'] = today.isoformat()
            if not stored_plain and not stored_forecast:
                return response('200 OK', {'available': False, 'forecast': None, **delivery})
            try:
                forecast = (decode_plain_owner_snapshot(stored_plain)
                            if stored_plain else decode_forecast(stored_forecast))
            except OwnerForecastError:
                return response('503 Service Unavailable', {
                    'error': '本人用の予想データの検証に失敗しました。'})
            return response('200 OK', {'available': True, 'forecast': forecast, **delivery})
        if method == 'GET' and path == '/api/status':
            ready = settings.get('JRDB_PRIVATE_ENABLED') == '1' and all(settings.get(k) for k in ('JRDB_API_KEY', 'JRDB_AUTH_KEY')) and settings.get('GITHUB_ACTIONS') != 'true' and approved_api_base(settings.get('JRDB_API_BASE_URL', ''))
            return response('200 OK', {'jrdbConfigured': ready,
                                       'historyConfigured': bool(ready and settings.get('KEIBA_HISTORY_ENABLED') == '1'),
                                       'manualComparisonConfigured': bool(ready and settings.get('KEIBA_MANUAL_REFERENCE_ENABLED') == '1'),
                                       'livePredictionEnabled': False})
        if method == 'GET' and path == '/api/setup':
            # Strictly coarse, owner-only flags. This endpoint never pings JRDB,
            # discloses credentials, claims entitlement, or authorizes predictions.
            configured = settings.get('JRDB_PRIVATE_ENABLED') == '1' and all(
                isinstance(settings.get(k), str) and bool(settings.get(k).strip())
                for k in ('JRDB_API_KEY', 'JRDB_AUTH_KEY')) and settings.get('GITHUB_ACTIONS') != 'true' and approved_api_base(settings.get('JRDB_API_BASE_URL', ''))
            return response('200 OK', {
                'transport': 'https' if secure else 'local-dev',
                'jrdbConfigured': configured,
                'prestartBodyEnabled': bool(configured and settings.get('KEIBA_PRESTART_BODY_ENABLED') == '1'),
                'historyConfigured': bool(configured and settings.get('KEIBA_HISTORY_ENABLED') == '1'),
                'liveConnectionVerified': False,
                'realPredictionEnabled': False,
                'nextStep': ('本人専用のHTTPS環境でJRDB実接続を検証する' if configured
                             else 'β版の専用API認証情報と本人専用HTTPS環境を準備する'),
            })
        if method == 'GET' and path == '/api/jra/advance-programme':
            # Explicit owner opt-in: ONE public, fixed-host scheduled JRA
            # calendar GET. Planned race times/distances are NOT final
            # starters, scratches, going, official start times or betting.
            # No paid provider reads, ticket/receipt mutation or persistence.
            query = parse_qs(environ.get('QUERY_STRING', ''),
                             keep_blank_values=True)
            if (set(query) != {'date'} or len(query['date']) != 1
                    or not re.fullmatch(r'20\d{2}-\d{2}-\d{2}',
                                        query['date'][0])):
                return response('400 Bad Request', {
                    'error': '開催予定の照合日を1つ指定してください。'})
            try:
                report = probe_advance_programme(query['date'][0])
            except AdvanceProgrammeError as exc:
                if str(exc) in (
                    'Invalid JRA calendar date',
                    'JRA calendar date outside review window'
                ):
                    return response('400 Bad Request', {
                        'error': '開催予定の照合日・掲載期間を確認してください。'})
                return response('502 Bad Gateway', {
                    'error': 'JRA予定競馬番組を安全に確認できませんでした。'
                             'JRA公式サイトで直接確認してください。'})
            return response('200 OK', report)
        if method == 'GET' and path == '/api/jra/official-pdf-links':
            # One on-demand visit to the fixed JRA HTML index. Only PDF links
            # are discovered: no PDF download, runner mapping or verification.
            query = parse_qs(environ.get('QUERY_STRING', ''), keep_blank_values=True)
            if set(query) != {'date'} or len(query['date']) != 1:
                return response('400 Bad Request', {'error': '開催日を1つ指定してください。'})
            try:
                result = discover_official_pdf_links(query['date'][0])
            except JRAIndexError as exc:
                if 'Date' in str(exc) or 'date' in str(exc):
                    return response('400 Bad Request', {'error': '開催日の形式・掲載期間を確認してください。'})
                return response('502 Bad Gateway', {'error': 'JRA公式PDF一覧へ接続・解析できませんでした。後ほどJRA公式ページで確認してください。'})
            return response('200 OK', result)
        if method == 'GET' and path == '/api/jra/result-report-links':
            query = parse_qs(environ.get('QUERY_STRING', ''), keep_blank_values=True)
            if set(query) != {'date'} or len(query['date']) != 1:
                return response('400 Bad Request', {'error': '開催日を1つ指定してください。'})
            try:
                report = discover_result_report_links(query['date'][0])
            except ResultReportError as exc:
                if str(exc) == 'Invalid result report day':
                    return response('400 Bad Request', {'error': '開催日を確認してください。'})
                if str(exc) == 'Result report access denied':
                    return response('503 Service Unavailable', {
                        'error': 'JRA公式サイトが成績表一覧の取得を拒否しました。'})
                return response('502 Bad Gateway', {'error': 'JRA成績表PDFの掲載を確認できません。'})
            return response('200 OK', report)
        if method == 'GET' and path == '/api/jra/selected-race-card-link':
            # Explicit owner opt-in: JRA homepage + one identified card page
            # at most, NEVER a JRDB API call, receipt mutation, or official
            # verification. The result is just a public official-site link.
            query = parse_qs(environ.get('QUERY_STRING', ''), keep_blank_values=True)
            if (set(query) != {'date', 'track', 'race'}
                    or any(len(values) != 1 for values in query.values())):
                return response('400 Bad Request', {
                    'error': 'JRA参照用の開催日・競馬場・Rを1つずつ指定してください。'})
            date, track, number = (
                query['date'][0], query['track'][0], query['race'][0]
            )
            if (not re.fullmatch(r'20\d{2}-\d{2}-\d{2}', date)
                    or not re.fullmatch(r'(?:[1-9]|1[0-2])', number)
                    or track not in ('札幌', '函館', '福島', '新潟', '東京',
                                    '中山', '中京', '京都', '阪神', '小倉')):
                return response('400 Bad Request', {
                    'error': '開催日・競馬場・レース番号の形式を確認してください。'})
            try:
                result = resolve_racecard_link(date, track, int(number))
            except JraLinkResolutionError:
                return response('502 Bad Gateway', {
                    'error': '公式サイトのリンクを安全に特定できませんでした。JRA出馬表を直接確認してください。'})
            return response('200 OK', result)
        if method == 'GET' and path in ('/api/jra/prestart-card-candidate', '/api/jra/selected-race-win-odds'):
            odds_only = path == '/api/jra/selected-race-win-odds'
            if odds_only and (settings.get('KEIBA_RENDER_PRIVATE_ONLY') != '1'
                    or settings.get('KEIBA_RENDER_PREVIEW_ONLY') == '1'
                    or settings.get('GITHUB_ACTIONS') == 'true'):
                return response('404 Not Found', {'error': '本人専用サービスでのみ利用できます。'})
            # One opt-in HTTPS JRA racecard page, exact date/venue/R.
            # This has NO JRDB reads and CANNOT independently authenticate
            # the official source or approve any ten-factor prediction.
            query = parse_qs(environ.get('QUERY_STRING', ''), keep_blank_values=True)
            if (set(query) != {'date', 'track', 'race', 'url'}
                    or any(len(values) != 1 for values in query.values())):
                return response('400 Bad Request', {
                    'error': 'JRA出馬表の開催日・競馬場・R・URLを1つずつ指定してください。'})
            try:
                date = query['date'][0]
                track = query['track'][0]
                number = query['race'][0]
                url = query['url'][0]
                if not re.fullmatch(r'(?:[1-9]|1[0-2])', number):
                    raise JraPrestartCardError('Invalid race number')
                race = int(number)
                validate_racecard_url(url, date, track, race)
                if odds_only and date != _now_in_jst()[:10]:
                    raise JraPrestartCardError('Only current day odds')
            except (ValueError, TypeError, JraPrestartCardError):
                return response('400 Bad Request', {
                    'error': 'JRA公式出馬表のURL・開催日・競馬場・レース番号を確認してください。'})
            try:
                result = (probe_prestart_card(url, date, track, race, include_win_odds=True)
                          if odds_only else probe_prestart_card(url, date, track, race))
            except JraSourceAccessDenied:
                return response('503 Service Unavailable', {
                    'code': 'official_source_access_denied',
                    'error': 'JRA公式サイトがサーバーからの出馬表取得を拒否したため、照合は保留です。'})
            except JraPrestartCardError:
                return response('502 Bad Gateway', {
                    'error': 'JRA出馬表の候補情報を安全に読み取れませんでした。公式ページを直接確認してください。'})
            if odds_only:
                # Only a display projection of public racecard odds; no
                # scoring inputs, popularity, tickets or persistence.
                return response('200 OK', {
                    'version': 'owner-jra-win-odds-v1', 'date': date,
                    'track': track, 'race': race,
                    'readAt': _now_in_jst()[11:16],
                    'odds': result.get('winOddsCandidate'),
                    'displayOnly': True, 'officialFreshnessVerified': False,
                })
            return response('200 OK', result)
        if method == 'POST' and path == '/api/jra/day-result-links':
            # Private, bounded link discovery; never settlement or a paid read.
            if (settings.get('KEIBA_RENDER_PRIVATE_ONLY') != '1'
                    or settings.get('KEIBA_RENDER_PREVIEW_ONLY') == '1'
                    or settings.get('GITHUB_ACTIONS') == 'true'):
                return response('404 Not Found', {'error': '本人専用サービスでのみ利用できます。'})
            if (environ.get('QUERY_STRING', '')
                    or environ.get('CONTENT_TYPE', '').split(';')[0].strip().lower()
                    != 'application/json'):
                return response('400 Bad Request', {'error': '入力形式が不正です。'})
            try:
                size = int(environ.get('CONTENT_LENGTH', '0'))
                if not 0 < size <= 8192:
                    raise ValueError()
                raw = environ['wsgi.input'].read(size)
                if len(raw) != size:
                    raise ValueError()
                args = json.loads(raw)
                if not isinstance(args, dict) or set(args) != {'date', 'races'}:
                    raise ValueError()
                report = resolve_day_result_links(args['date'], args['races'])
            except (ValueError, TypeError, KeyError, UnicodeDecodeError):
                return response('400 Bad Request', {'error': '開催日・対象レースを確認してください。'})
            return response('200 OK', report)
        if method == 'POST' and path == '/api/owner-draw-weight-calibration':
            # Existing neutral categories/counts and signatures only, returned
            # aggregate metrics. No provider reads or server/device writes.
            if (settings.get('KEIBA_RENDER_PRIVATE_ONLY') != '1'
                    or settings.get('KEIBA_RENDER_PREVIEW_ONLY') == '1'
                    or settings.get('GITHUB_ACTIONS') == 'true'):
                return response('404 Not Found', {'error': '本人専用サービスでのみ利用できます。'})
            from owner_draw_weight_study import calibrate_draw_history
            try:
                if (environ.get('QUERY_STRING', '')
                        or environ.get('CONTENT_TYPE', '').split(';')[0].strip().lower()
                        != 'application/json'):
                    raise ValueError()
                size = int(environ.get('CONTENT_LENGTH', '0'))
                if not 0 < size <= 2500000:
                    raise ValueError()
                raw = environ['wsgi.input'].read(size)
                if len(raw) != size:
                    raise ValueError()
                args = json.loads(raw)
                if type(args) is not dict or set(args) != {'records'}:
                    raise ValueError()
                secret = archive_signing_secret(settings) if archive_enabled(settings) else password
                report = calibrate_draw_history(args['records'], secret)
            except ArchiveUnavailable:
                return response('503 Service Unavailable', {'error': '研究署名の確認を保留します。'})
            except (ValueError, TypeError, KeyError, UnicodeDecodeError, RecursionError):
                return response('400 Bad Request', {'error': '枠斤量研究の確認形式が不正です。'})
            return response('200 OK', report)
        if method == 'POST' and path == '/api/owner-verify-jra-factor-study':
            # Owner-authenticated revalidation of existing study signatures.
            # No provider calls, persistence, score or settlement changes.
            if (settings.get('KEIBA_RENDER_PRIVATE_ONLY') != '1'
                    or settings.get('KEIBA_RENDER_PREVIEW_ONLY') == '1'
                    or settings.get('GITHUB_ACTIONS') == 'true'):
                return response('404 Not Found', {'error': '本人専用サービスでのみ利用できます。'})
            from owner_jra_factor_reference import verify_calibration_batch
            try:
                if (environ.get('QUERY_STRING', '')
                        or environ.get('CONTENT_TYPE', '').split(';')[0].strip().lower()
                        != 'application/json'):
                    raise ValueError()
                size = int(environ.get('CONTENT_LENGTH', '0'))
                if not 0 < size <= 384000:
                    raise ValueError()
                raw = environ['wsgi.input'].read(size)
                if len(raw) != size:
                    raise ValueError()
                args = json.loads(raw)
                if type(args) is not dict or set(args) != {'records'}:
                    raise ValueError()
                secret = archive_signing_secret(settings) if archive_enabled(settings) else password
                report = verify_calibration_batch(args['records'], secret)
            except ArchiveUnavailable:
                return response('503 Service Unavailable', {'error': '研究署名の確認を保留します。'})
            except (ValueError, TypeError, KeyError, UnicodeDecodeError, RecursionError):
                return response('400 Bad Request', {'error': '研究記録の確認形式が不正です。'})
            return response('200 OK', report)
        if ((method == 'GET' and path in ('/api/jra/result-candidate', '/api/jra/result-auto-candidate'))
                or (method == 'POST' and path == '/api/jra/result-factor-candidate')):
            # Same existing bounded JRA read. Optional POST verifies the
            # previously signed research pair; only its comparison categories
            # are signed. Never attest the official result or mutate records.
            if (settings.get('KEIBA_RENDER_PRIVATE_ONLY') != '1'
                    or settings.get('KEIBA_RENDER_PREVIEW_ONLY') == '1'
                    or settings.get('GITHUB_ACTIONS') == 'true'):
                return response('404 Not Found', {
                    'error': '本人専用サービスでのみ利用できます。'})
            factor_pair = None
            if method == 'POST':
                # Keep signed research data out of URLs and logs. No client
                # result/candidate or verification flags are accepted.
                try:
                    if (environ.get('QUERY_STRING', '')
                            or environ.get('CONTENT_TYPE', '').split(';')[0].strip().lower()
                            != 'application/json'):
                        raise ValueError()
                    size = int(environ.get('CONTENT_LENGTH', '0'))
                    if not 0 < size <= 32000:
                        raise ValueError()
                    raw = environ['wsgi.input'].read(size)
                    if len(raw) != size:
                        raise ValueError()
                    args = json.loads(raw)
                    if (type(args) is not dict or set(args) != {'date','track','race','url','factorReceipt','factorOutcome'}
                            or type(args['date']) is not str or type(args['track']) is not str
                            or type(args['race']) is not int or type(args['url']) is not str
                            or len(args['url']) > 500 or type(args['factorReceipt']) is not dict
                            or type(args['factorOutcome']) is not dict):
                        raise ValueError()
                    date, track, number = args['date'], args['track'], str(args['race'])
                    url = args['url'] or None
                    automatic = url is None
                    factor_pair = (args['factorReceipt'], args['factorOutcome'])
                except (ValueError, TypeError, KeyError, UnicodeDecodeError):
                    return response('400 Bad Request', {'error': '開催日・研究記録の入力形式を確認してください。'})
            else:
                query = parse_qs(environ.get('QUERY_STRING', ''),
                                 keep_blank_values=True)
                automatic = path == '/api/jra/result-auto-candidate'
                fields = {'date', 'track', 'race'} if automatic else {'date', 'track', 'race', 'url'}
                if (set(query) != fields
                        or any(len(values) != 1 for values in query.values())):
                    return response('400 Bad Request', {
                        'error': '開催日・競馬場・レースの指定を確認してください。'})
                date, track, number = query['date'][0], query['track'][0], query['race'][0]
                url = None if automatic else query['url'][0]
            try:
                if (not re.fullmatch(r'(?:[1-9]|1[0-2])', number)
                        or not re.fullmatch(r'20\d{2}-\d{2}-\d{2}', date)
                        or track not in ('札幌', '函館', '福島', '新潟', '東京',
                                         '中山', '中京', '京都', '阪神', '小倉')):
                    raise JraPublicProbeError('Invalid race identity')
                race = int(number)
                if not automatic:
                    validate_jra_result_identity(date, track, race, url)
            except (JraPublicProbeError, TypeError, ValueError):
                return response('400 Bad Request', {
                    'error': 'JRA公式結果のURL・開催日・競馬場・レース番号が一致しません。'})
            if automatic:
                try:
                    url = resolve_result_link(date, track, race)
                    validate_jra_result_identity(date, track, race, url)
                except JraSourceAccessDenied:
                    return response('503 Service Unavailable', {
                        'code': 'official_source_access_denied',
                        'error': 'JRA公式サイトがサーバーからの結果取得を拒否しました。結果待ちとして保留します。',
                        'officialJraVerified': False, 'settlementReady': False})
                except (ResultLinkError, JraPublicProbeError):
                    return response('409 Conflict', {
                        'code': 'result_link_pending',
                        'error': '公式結果リンクが未確認のため保留です。',
                        'officialJraVerified': False, 'settlementReady': False})
            try:
                candidate = probe_official_result_page(url, date, track, race)
            except JraSourceAccessDenied:
                return response('503 Service Unavailable', {
                    'code': 'official_source_access_denied',
                    'error': 'JRA公式サイトがサーバーからの結果取得を拒否しました。結果待ちとして保留します。',
                    'officialJraVerified': False, 'settlementReady': False})
            except JraRefundReviewRequired as exc:
                return response('409 Conflict', {
                    'code': 'refund_review_required',
                    'date': date, 'track': track, 'race': race,
                    'displayedPostTime': exc.displayed_post_time,
                    'nonstarterNumberCandidates': list(exc.nonstarters),
                    'displayedRefundHorseNumbers': list(exc.refund_numbers),
                    'error': '取消・除外・返還等の表示があるため照合保留です。',
                    'officialJraVerified': False, 'settlementReady': False})
            except JraPublicProbeError:
                return response('502 Bad Gateway', {
                    'error': '公式ページの結果候補を検証できませんでした。公式サイトで直接確認してください。'})
            if factor_pair is not None:
                from owner_jra_factor_reference import issue_jra_factor_reference
                try:
                    secret = archive_signing_secret(settings) if archive_enabled(settings) else password
                except ArchiveUnavailable:
                    secret = None
                candidate = dict(candidate)
                candidate['factorReferenceReview'] = issue_jra_factor_reference(
                    *factor_pair, candidate, secret, date, track, race,
                    now=datetime.fromisoformat(_now_in_jst()))
            return response('200 OK', candidate)
        if method == 'GET' and path == '/api/jrdb/connection-test':
            # Owner-initiated single /tra request. No paid ROWS or dates are
            # returned to logs, stored, shared with Pages or used to predict.
            # Log only fixed outcome codes so connection can be checked in
            # private Render logs without revealing any provider material.
            configured = (settings.get('JRDB_PRIVATE_ENABLED') == '1'
                          and settings.get('GITHUB_ACTIONS') != 'true'
                          and approved_api_base(settings.get('JRDB_API_BASE_URL', ''))
                          and all(isinstance(settings.get(k), str) and settings[k].strip()
                                  for k in ('JRDB_API_KEY', 'JRDB_AUTH_KEY')))
            if not configured:
                return response('503 Service Unavailable', {
                    'error': 'JRDB β版の専用APIキーと非公開接続設定が必要です。'})
            query = parse_qs(environ.get('QUERY_STRING', ''), keep_blank_values=True)
            if (set(query) != {'date'} or len(query['date']) != 1
                    or not _valid_date(query['date'][0])):
                return response('400 Bad Request', {
                    'error': '確認する開催日をYYYYMMDDで正しく指定してください。'})
            date = query['date'][0]
            try:
                programme = normalize_program_rows(fetch_race_program(date), date)
            except JRDBError as exc:
                message = str(exc)
                if 'HTTP 401' in message:
                    hint = 'JRDBのAPIキーまたはユーザー認証キーが正しいか確認してください。'
                elif 'HTTP 403' in message:
                    hint = 'JRDB β版アカウントの利用権限・有効期限を確認してください。'
                elif 'HTTP 429' in message:
                    hint = 'JRDBの通信回数制限です。再試行の間隔を空けてください。'
                else:
                    hint = 'JRDBとの通信に失敗しました。接続先やβ版アカウントを確認してください。'
                code = ('auth' if 'HTTP 401' in message else
                        'entitlement' if 'HTTP 403' in message else
                        'rate_limit' if 'HTTP 429' in message else 'network_or_response')
                logging.warning('KEIBA_JRDB_CONNECTION_TEST status=failed kind=%s', code)
                return response('502 Bad Gateway', {'error': hint})
            except (ProgrammeFormatError, ValueError, TypeError):
                logging.warning('KEIBA_JRDB_CONNECTION_TEST status=invalid_programme')
                return response('502 Bad Gateway', {
                    'error': 'JRDBからの番組形式または開催日が一致しません。β版の仕様を確認してください。'})
            # No query day, API keys, paid rows or exact source counts in logs.
            logging.warning(
                'KEIBA_JRDB_CONNECTION_TEST status=connected programme=%s',
                'present' if programme else 'empty',
            )
            return response('200 OK', {
                'date': date, 'connectionVerified': True,
                'programmeCount': len(programme),
                'providerDataStored': False, 'predictionReady': False,
            })
        if method == 'GET' and path == '/api/jrdb/program':
            if settings.get('JRDB_PRIVATE_ENABLED') != '1' or settings.get('GITHUB_ACTIONS') == 'true':
                return response('503 Service Unavailable', {'error': 'JRDB接続はまだ有効になっていません。'})
            query = parse_qs(environ.get('QUERY_STRING', ''), keep_blank_values=True)
            if set(query) != {'date'} or len(query['date']) != 1:
                return response('400 Bad Request', {'error': '開催日を1つ指定してください。'})
            try:
                rows = fetch_race_program(query['date'][0])
                preview = normalize_program_rows(rows, query['date'][0])
            except (JRDBError, ProgrammeFormatError):
                return response('502 Bad Gateway', {'error': 'JRDB番組データを安全に確認できませんでした。API接続・開催日・応答形式を確認してください。'})
            return response('200 OK', {'rows': preview, 'programmeOnly': True})
        if method == 'GET' and path == '/api/jrdb/context':
            if settings.get('JRDB_PRIVATE_ENABLED') != '1' or settings.get('GITHUB_ACTIONS') == 'true':
                return response('503 Service Unavailable', {'error': 'JRDB接続はまだ有効になっていません。'})
            query = parse_qs(environ.get('QUERY_STRING', ''), keep_blank_values=True)
            if set(query) != {'date'} or len(query['date']) != 1:
                return response('400 Bad Request', {'error': '開催日を1つ指定してください。'})
            try:
                date = query['date'][0]
                programme = normalize_program_rows(fetch_race_program(date), date)
                conditions = fetch_venue_conditions(date)
                audit = audit_race_context(programme, conditions, date)
            except (JRDBError, ProgrammeFormatError, RaceContextError):
                return response('502 Bad Gateway', {
                    'error': 'コース・馬場の照合に失敗しました。開催日・応答形式を確認してください。'})
            return response('200 OK', audit)
        if method == 'GET' and path == '/api/jrdb/race-day':
            if settings.get('JRDB_PRIVATE_ENABLED') != '1' or settings.get('GITHUB_ACTIONS') == 'true':
                return response('503 Service Unavailable', {'error': 'JRDB接続はまだ有効になっていません。'})
            query = parse_qs(environ.get('QUERY_STRING', ''), keep_blank_values=True)
            if set(query) != {'date'} or len(query['date']) != 1 or not _valid_date(query['date'][0]):
                return response('400 Bad Request', {'error': '正しい開催日を1つ指定してください。'})
            try:
                date = query['date'][0]
                programme = normalize_program_rows(fetch_race_program(date), date)
                entries = fetch_horse_entries(date)
                conditions = fetch_venue_conditions(date)
                report = audit_race_day_checks(programme, entries, conditions, date)
                report['prestartFreshness'] = audit_prestart_freshness(
                    programme, conditions, date, _now_in_jst()
                )
                # No authorized independent JRA source adapter is connected
                # yet. Never accept a browser-provided snapshot or claim an
                # official check based on provider data alone.
                report['independentComparison'] = compare_independent_race_snapshot(
                    programme, entries, conditions, date, None
                )
            except (JRDBError, ProgrammeFormatError, CoverageError, RaceContextError,
                    FreshnessError, ReferenceCompareError, ValueError):
                return response('502 Bad Gateway', {
                    'error': '出走取消・馬場の資料が安全に照合できませんでした。'})
            return response('200 OK', report)
        if method == 'POST' and path == '/api/operator/factor-note':
            # Own enumerated manual input only; no JRDB request, storage, or
            # evaluation. Keep the route behind the existing owner auth.
            if (environ.get('QUERY_STRING', '')
                    or environ.get('CONTENT_TYPE', '').split(';')[0].strip().lower() != 'application/json'):
                return response('400 Bad Request', {'error': '本人入力の形式が不正です。'})
            try:
                size = int(environ.get('CONTENT_LENGTH', '0'))
                if not 0 < size <= 350:
                    raise ValueError()
                raw = environ['wsgi.input'].read(size)
                if len(raw) != size:
                    raise ValueError()
                result = validate_operator_factor_note(json.loads(raw), _now_in_jst())
            except (ValueError, TypeError, KeyError, UnicodeError):
                return response('400 Bad Request', {
                    'error': '開催日・競馬場・レース・馬番・資料項目を確認してください。'})
            return response('200 OK', result)
        if method == 'POST' and path == '/api/jrdb/compare-manual':
            # One owner-entered race only, no storage and no claiming JRA
            # authenticity. Validate the entire input BEFORE any provider call.
            if (settings.get('JRDB_PRIVATE_ENABLED') != '1'
                    or settings.get('KEIBA_MANUAL_REFERENCE_ENABLED') != '1'
                    or settings.get('GITHUB_ACTIONS') == 'true'
                    or not all(settings.get(k) for k in ('JRDB_API_KEY', 'JRDB_AUTH_KEY'))):
                return response('503 Service Unavailable', {
                    'error': '本人用の手入力照合は有効になっていません。'})
            if (environ.get('QUERY_STRING', '')
                    or environ.get('CONTENT_TYPE', '').split(';')[0].strip().lower() != 'application/json'):
                return response('400 Bad Request', {'error': 'JSON形式が必要です。'})
            try:
                length = int(environ.get('CONTENT_LENGTH', '0'))
                if not 0 < length <= 1400:
                    raise ValueError()
                raw = environ['wsgi.input'].read(length)
                if len(raw) != length:
                    raise ValueError()
                manual = validate_single_manual_reference(json.loads(raw))
            except (ValueError, KeyError, TypeError, UnicodeError, ReferenceCompareError):
                return response('400 Bad Request', {
                    'error': '手入力した開催日・レース・取消・馬場・時刻の形式を確認してください。'})
            try:
                date = manual['date']
                programme = normalize_program_rows(fetch_race_program(date), date)
                entries = fetch_horse_entries(date)
                conditions = fetch_venue_conditions(date)
                report = compare_independent_race_snapshot(
                    programme, entries, conditions, date, manual
                )
            except (JRDBError, ProgrammeFormatError, CoverageError,
                    RaceContextError, ReferenceCompareError, ValueError):
                return response('502 Bad Gateway', {
                    'error': '本人用の独立資料との比較に失敗しました。接続とデータ形式を確認してください。'})
            # Only aggregate differences; never source horse identifiers.
            return response('200 OK', report)
        if method == 'GET' and path == '/api/jrdb/coverage':
            if settings.get('JRDB_PRIVATE_ENABLED') != '1' or settings.get('GITHUB_ACTIONS') == 'true':
                return response('503 Service Unavailable', {'error': 'JRDB接続はまだ有効になっていません。'})
            query = parse_qs(environ.get('QUERY_STRING', ''), keep_blank_values=True)
            if set(query) != {'date'} or len(query['date']) != 1:
                return response('400 Bad Request', {'error': '開催日を1つ指定してください。'})
            try:
                date = query['date'][0]
                programme = normalize_program_rows(fetch_race_program(date), date)
                entries = fetch_horse_entries(date)
                coverage = audit_race_coverage(programme, entries, date)
            except (JRDBError, ProgrammeFormatError, CoverageError):
                return response('502 Bad Gateway', {'error': '全レースの照合ができませんでした。API接続・開催日・データ形式を確認してください。'})
            return response('200 OK', coverage)
        if method == 'GET' and path == '/api/jrdb/day-pipeline':
            # Owner-initiated full-day gate: one /tra, /tky, /tcy, /tze, /tka
            # call each. Never a scheduled paid fetch or live predictor.
            if (settings.get('JRDB_PRIVATE_ENABLED') != '1'
                    or settings.get('GITHUB_ACTIONS') == 'true'
                    or not all(isinstance(settings.get(k), str) and settings[k].strip()
                               for k in ('JRDB_API_KEY', 'JRDB_AUTH_KEY'))):
                return response('503 Service Unavailable', {
                    'error': 'JRDBのβ版認証情報が未発行・未設定のため一括資料取得は停止中です。'})
            query = parse_qs(environ.get('QUERY_STRING', ''), keep_blank_values=True)
            if (set(query) != {'date'} or len(query['date']) != 1
                    or not _valid_date(query['date'][0])):
                return response('400 Bad Request', {'error': '開催日をYYYYMMDDで1つ指定してください。'})
            try:
                date = query['date'][0]
                programme = normalize_program_rows(fetch_race_program(date), date)
                entries = fetch_horse_entries(date)
                training = fetch_training_analysis(date)
                recent = fetch_recent_runs(date)
                conditions = fetch_venue_conditions(date)
                report = inspect_day(programme, entries, training, recent,
                                     conditions, date)
                freshness = audit_prestart_freshness(
                    programme, conditions, date, _now_in_jst()
                )
                report['reviewQueue'] = build_day_review_queue(report, freshness)
                report['factorProgress'] = summarize_day_factor_progress(
                    programme, entries, training, recent, date, report
                )
                report['sourceMaterials'] = summarize_day_materials(
                    programme, entries, training, recent, date, report
                )
            except (JRDBError, ProgrammeFormatError, CoverageError,
                    RaceContextError, FreshnessError, ValueError, KeyError, TypeError):
                return response('502 Bad Gateway', {
                    'error': '全レースの資料を安全に一括照合できませんでした。'})
            return response('200 OK', report)
        if method == 'GET' and path == '/api/jrdb/historical-training-check':
            # Explicit research-only two-provider-call historical ONE-DAY
            # audit. An old /dky index is not a pre-off frozen tcy/tch score;
            # no threshold fitting, betting, actual ROI or grade promotion.
            if (settings.get('JRDB_PRIVATE_ENABLED') != '1'
                    or settings.get('KEIBA_HISTORY_ENABLED') != '1'
                    or settings.get('GITHUB_ACTIONS') == 'true'
                    or not all(isinstance(settings.get(k), str) and settings[k].strip()
                               for k in ('JRDB_API_KEY', 'JRDB_AUTH_KEY'))):
                return response('503 Service Unavailable', {
                    'error': '過去調教資料の本人専用研究接続は未設定です。'})
            query = parse_qs(environ.get('QUERY_STRING', ''), keep_blank_values=True)
            if (set(query) != {'date'} or len(query['date']) != 1
                    or not _valid_date(query['date'][0])):
                return response('400 Bad Request', {
                    'error': '比較する過去開催日を1日だけ指定してください。'})
            day = query['date'][0]
            today = _now_in_jst()[:10].replace('-', '')
            if (day >= today
                    or (datetime.strptime(today, '%Y%m%d') -
                        datetime.strptime(day, '%Y%m%d')).days > 180):
                return response('400 Bad Request', {
                    'error': '過去180日以内の終了済み開催日を指定してください。'})
            try:
                study = compare_one_historical_training_day(
                    fetch_one_historical_day_training(day),
                    fetch_one_historical_day_finishes(day), day)
            except (JRDBError, CoverageError, ValueError, KeyError, TypeError):
                return response('502 Bad Gateway', {
                    'error': '過去の調教指数と着順を安全に照合できませんでした。'})
            return response('200 OK', study)
        if method == 'GET' and path == '/api/jrdb/training-source-crosscheck':
            # The owner must explicitly opt in to four separate same-day
            # /tra,/tky,/tcy,/tch licensed reads. Nothing is cached, billed
            # automatically at startup or inferred to be a formal grade.
            if (settings.get('JRDB_PRIVATE_ENABLED') != '1'
                    or settings.get('GITHUB_ACTIONS') == 'true'
                    or not all(isinstance(settings.get(k), str) and settings[k].strip()
                               for k in ('JRDB_API_KEY', 'JRDB_AUTH_KEY'))):
                return response('503 Service Unavailable', {
                    'error': 'JRDB調教比較の本人専用接続が利用できません。'})
            query = parse_qs(environ.get('QUERY_STRING', ''), keep_blank_values=True)
            now = _now_in_jst()
            if (set(query) != {'date'} or len(query['date']) != 1
                    or not _valid_date(query['date'][0])
                    or query['date'][0] != now[:10].replace('-', '')):
                return response('400 Bad Request', {
                    'error': '調教比較は日本時間の当日のみ照合できます。'})
            if now[11:16] >= '18:30':
                return response('409 Conflict', {
                    'error': '発走前の調教比較は終了しています。'})
            day = query['date'][0]
            try:
                programme = normalize_program_rows(fetch_race_program(day), day)
                if not any(isinstance(p.get('post_time'), str)
                           and p['post_time'] > now[11:16]
                           for p in programme):
                    return response('409 Conflict', {
                        'error': '対象日の発走前レースがありません。'})
                entries = fetch_horse_entries(day)
                training = fetch_training_analysis(day)
                main = fetch_main_workout_detail(day)
                report = crosscheck_training_sources(
                    programme, entries, training, main, day)
            except (JRDBError, ProgrammeFormatError, CoverageError,
                    ValueError, KeyError, TypeError):
                return response('502 Bad Gateway', {
                    'error': 'JRDB調教分析と本追切を安全に照合できませんでした。'})
            return response('200 OK', report)
        if method == 'GET' and path == '/api/jrdb/main-workout-evidence':
            # JRDB /tch is an optional third paid source, NEVER invoked by
            # startup, automatic forecasts, scheduled work or day refresh.
            # The registered owner explicitly taps to analyze same-day
            # prestart availability (no actual indices or training times).
            if (settings.get('JRDB_PRIVATE_ENABLED') != '1'
                    or settings.get('GITHUB_ACTIONS') == 'true'
                    or not all(isinstance(settings.get(k), str) and settings[k].strip()
                               for k in ('JRDB_API_KEY', 'JRDB_AUTH_KEY'))):
                return response('503 Service Unavailable', {
                    'error': 'JRDB本追切資料の本人専用接続が利用できません。'})
            query = parse_qs(environ.get('QUERY_STRING', ''), keep_blank_values=True)
            now = _now_in_jst()
            if (set(query) != {'date'} or len(query['date']) != 1
                    or not _valid_date(query['date'][0])
                    or query['date'][0] != now[:10].replace('-', '')):
                return response('400 Bad Request', {
                    'error': '本追切資料は日本時間の当日のみ照合できます。'})
            day = query['date'][0]
            # A late-evening click is known to be after normal JRA racing.
            # Avoid even the first paid provider read in that situation.
            if now[11:16] >= '18:30':
                return response('409 Conflict', {
                    'error': '発走前の本追切比較は終了しています。'})
            try:
                programme = normalize_program_rows(fetch_race_program(day), day)
                if not any(isinstance(p.get('post_time'), str)
                           and p['post_time'] > now[11:16]
                           for p in programme):
                    return response('409 Conflict', {
                        'error': '対象日の発走前レースがありません。'})
                entries = fetch_horse_entries(day)
                workouts = fetch_main_workout_detail(day)
                report = audit_main_workouts(programme, entries, workouts, day)
            except (JRDBError, ProgrammeFormatError, CoverageError,
                    ValueError, KeyError, TypeError):
                return response('502 Bad Gateway', {
                    'error': 'JRDB本追切資料を安全に照合できませんでした。'})
            return response('200 OK', report)
        if method == 'GET' and path == '/api/jrdb/prestart-body':
            # Separate explicit opt-in for up to three JRDB reads: /tra,/tky,/tpd.
            # Not part of the day pipeline, not auto-polled, never uses odds.
            if (settings.get('JRDB_PRIVATE_ENABLED') != '1'
                    or settings.get('KEIBA_PRESTART_BODY_ENABLED') != '1'
                    or settings.get('GITHUB_ACTIONS') == 'true'
                    or not all(isinstance(settings.get(k), str) and settings[k].strip()
                               for k in ('JRDB_API_KEY', 'JRDB_AUTH_KEY'))):
                return response('503 Service Unavailable', {
                    'error': '直前の馬体資料取得はまだ有効になっていません。'})
            query = parse_qs(environ.get('QUERY_STRING', ''), keep_blank_values=True)
            now = _now_in_jst()
            if (set(query) != {'date'} or len(query['date']) != 1
                    or not _valid_date(query['date'][0])
                    or query['date'][0] != now[:10].replace('-', '')):
                return response('400 Bad Request', {
                    'error': '直前情報は日本時間の当日のみ、開催日を1つ選んでください。'})
            try:
                date = query['date'][0]
                programme = normalize_program_rows(fetch_race_program(date), date)
                entries = fetch_horse_entries(date)
                prestart = fetch_prestart_body(date)
                report = audit_prestart_body(programme, entries, prestart, date)
                # Same already-validated TPD data, not a fourth provider call.
                report['bodyOneEvidencePreflight'] = body_one_evidence_preflight(report)
                # Optional derived bands; never extend the existing provider reads.
                report['bodyStudyReceipts'] = []
                report['paddockStudyReceipts'] = []
                if (settings.get('KEIBA_RENDER_PRIVATE_ONLY') == '1'
                        and settings.get('KEIBA_RENDER_PREVIEW_ONLY') != '1'):
                    try:
                        from owner_body_weight_study import issue_body_locks
                        from owner_paddock_study import issue_paddock_locks
                        study_now = datetime.fromisoformat(_now_in_jst())
                        # Reuse the existing explicit three reads; keep only anonymous counts.
                        if score_reference_enabled:
                            try:
                                prestart_material_reference.capture(
                                    programme, entries, prestart, report, now=study_now)
                            except (ValueError, TypeError, KeyError, ArithmeticError):
                                prestart_material_reference.clear()
                        key = (archive_signing_secret(settings)
                               if archive_enabled(settings) else password)
                        for field, capture in (
                            ('bodyStudyReceipts', issue_body_locks),
                            ('paddockStudyReceipts', issue_paddock_locks),
                        ):
                            try:
                                report[field] = capture(
                                    programme, entries, prestart, date, key, study_now)
                            except (ValueError, TypeError, KeyError, ArithmeticError, ArchiveUnavailable):
                                pass
                    except (ValueError, TypeError, KeyError, ArithmeticError, ArchiveUnavailable):
                        pass
                report['bodyStudyReceiptCount'] = len(report['bodyStudyReceipts'])
                report['paddockStudyReceiptCount'] = len(report['paddockStudyReceipts'])
            except (JRDBError, ProgrammeFormatError, CoverageError,
                    ValueError, KeyError, TypeError):
                prestart_material_reference.clear()
                return response('502 Bad Gateway', {
                    'error': '当日の馬体・パドック資料を安全に照合できませんでした。'})
            return response('200 OK', report)
        if method == 'GET' and path == '/api/jrdb/one-day-trial':
            # Explicit owner-click only. Five date-scoped source reads
            # ONCE for the entire day (including venue conditions /tka),
            # not one request per race. Do not claim official JRA verification.
            if (settings.get('JRDB_PRIVATE_ENABLED') != '1'
                    or settings.get('GITHUB_ACTIONS') == 'true'
                    or not all(settings.get(k) for k in ('JRDB_API_KEY', 'JRDB_AUTH_KEY'))):
                return response('503 Service Unavailable', {
                    'error': 'JRDB β版のAPI接続がまだ有効ではありません。'})
            query = parse_qs(environ.get('QUERY_STRING', ''), keep_blank_values=True)
            if (set(query) != {'date'} or len(query['date']) != 1
                    or not _valid_date(query['date'][0])):
                return response('400 Bad Request', {
                    'error': '開催日を1つ正しく選んでください。'})
            date = query['date'][0]
            try:
                programme = normalize_program_rows(fetch_race_program(date), date)
                trial = build_day_trial(
                    programme, fetch_horse_entries(date),
                    fetch_training_analysis(date), fetch_recent_runs(date), date,
                    fetch_venue_conditions(date)
                )
            except (JRDBError, ProgrammeFormatError, CoverageError,
                    RaceContextError, ValueError, KeyError, TypeError):
                return response('502 Bad Gateway', {
                    'error': '全Rの調教・近走データを安全に照合できませんでした。'
                             'API接続または対象日の元資料を確認してください。'})
            return response('200 OK', trial)
        if method == 'GET' and path == '/api/jrdb/one-race-trial':
            # Private, user-triggered pilot only: compare TWO provisional
            # source-derived factors. Do not publish, forecast a winner,
            # create a ticket, retain provider rows or claim JRA verification.
            if (settings.get('JRDB_PRIVATE_ENABLED') != '1'
                    or settings.get('GITHUB_ACTIONS') == 'true'
                    or not all(settings.get(k) for k in ('JRDB_API_KEY', 'JRDB_AUTH_KEY'))):
                return response('503 Service Unavailable', {
                    'error': 'JRDB β版の専用API接続がまだ有効ではありません。'})
            query = parse_qs(environ.get('QUERY_STRING', ''), keep_blank_values=True)
            if (set(query) != {'date', 'track', 'race'}
                    or any(len(values) != 1 for values in query.values())):
                return response('400 Bad Request', {
                    'error': '日付・競馬場・レースを1つ選んでください。'})
            date, track, number = (query['date'][0], query['track'][0], query['race'][0])
            if (not _valid_date(date)
                    or track not in {'札幌', '函館', '福島', '新潟', '東京',
                                     '中山', '中京', '京都', '阪神', '小倉'}
                    or number not in {str(i) for i in range(1, 13)}):
                return response('400 Bad Request', {'error': 'レース指定が不正です。'})
            try:
                programme = normalize_program_rows(fetch_race_program(date), date)
                # A one-race trial should not pay for three additional
                # day-wide sources when /tra does not contain the requested
                # race. This happens legitimately before publication and
                # must not be interpreted as 'no JRA meeting scheduled'.
                selected = [row for row in programme
                            if row.get('track') == track
                            and row.get('race') == int(number)]
                if len(selected) != 1:
                    return response('409 Conflict', {
                        'error': '指定レースは現在のJRDB番組資料に見つかりません。'
                                 '配信前または開催日・競馬場の選択を確認してください。',
                        'status': 'one_race_programme_not_observed',
                        'sourceReadsMade': 1,
                        'officialJraVerified': False,
                        'formalTenFactorReady': False,
                        'bettingReady': False,
                    })
                trial = build_one_race_trial(
                    programme, fetch_horse_entries(date),
                    fetch_training_analysis(date), fetch_recent_runs(date),
                    date, track, int(number)
                )
            except (JRDBError, ProgrammeFormatError, CoverageError,
                    ValueError, KeyError, TypeError):
                return response('502 Bad Gateway', {
                    'error': '調教・近走の資料を安全に自動照合できませんでした。'
                             'API接続や元資料を確認してください。'})
            return response('200 OK', trial)
        if method == 'GET' and path == '/api/jrdb/day-runner-research':
            # Exactly one owner action -> four per-day provider requests.
            # Never enable on the general preview or without owner login.
            if (settings.get('JRDB_PRIVATE_ENABLED') != '1'
                    or settings.get('KEIBA_RENDER_PRIVATE_ONLY') != '1'
                    or settings.get('KEIBA_RENDER_PREVIEW_ONLY') == '1'
                    or settings.get('GITHUB_ACTIONS') == 'true'
                    or not all(settings.get(k) for k in ('JRDB_API_KEY', 'JRDB_AUTH_KEY'))):
                return response('503 Service Unavailable', {
                    'error': '本人専用のJRDBデータ取得は未設定です。'})
            query = parse_qs(environ.get('QUERY_STRING', ''), keep_blank_values=True)
            if (set(query) != {'date'} or len(query['date']) != 1
                    or not _valid_date(query['date'][0])):
                return response('400 Bad Request', {
                    'error': '開催日を正しく1つ選んでください。'})
            date = query['date'][0]
            try:
                programme = normalize_program_rows(fetch_race_program(date), date)
                report = owner_day_research(
                    programme, fetch_horse_entries(date),
                    fetch_training_analysis(date), fetch_recent_runs(date),
                    date
                )
            except (JRDBError, ProgrammeFormatError, CoverageError,
                    ValueError, KeyError, TypeError):
                # No provider details, credentials or horse data in errors.
                logging.warning('KEIBA_JRDB_DAY_RESEARCH=provider_or_validation_failed')
                return response('502 Bad Gateway', {
                    'error': '開催日の資料に不整合があります。予想や買い目は作成しません。'})
            return response('200 OK', report)
        if method == 'GET' and path == '/api/owner-saturday-preflight':
            # A voluntary private, zero-JRDB-read diagnosis before Saturday.
            # Key/host presence is not real provider authentication or JRA truth.
            query = parse_qs(environ.get('QUERY_STRING', ''),
                             keep_blank_values=True)
            if (set(query) != {'date'} or len(query['date']) != 1
                    or not _valid_date(query['date'][0])):
                return response('400 Bad Request', {
                    'error': '診断対象の開催日を正しく選択してください。'})
            report = owner_saturday_config_preflight(
                settings, query['date'][0],
                server_now=datetime.fromisoformat(_now_in_jst()))
            return response('200 OK', report)
        if method == 'GET' and path == '/api/jrdb/owner-auto-draft':
            # At most four core owner-triggered reads. Empty /tra means
            # no /tky, /tcy or /tze reads for this request; an empty
            # programme is NOT evidence that JRA has no races scheduled.
            # No background polling, purchase or paid row persistence.
            if (settings.get('JRDB_PRIVATE_ENABLED') != '1'
                    or settings.get('KEIBA_RENDER_PRIVATE_ONLY') != '1'
                    or settings.get('KEIBA_RENDER_PREVIEW_ONLY') == '1'
                    or settings.get('GITHUB_ACTIONS') == 'true'
                    or not approved_api_base(settings.get('JRDB_API_BASE_URL', ''))
                    or not all(settings.get(k) for k in ('JRDB_API_KEY', 'JRDB_AUTH_KEY'))):
                return response('503 Service Unavailable', {
                    'error': '本人専用のJRDB研究用自動取得は未設定です。'})
            query = parse_qs(environ.get('QUERY_STRING', ''), keep_blank_values=True)
            if (set(query) != {'date'} or len(query['date']) != 1
                    or not _valid_date(query['date'][0])):
                return response('400 Bad Request', {
                    'error': '開催日を正しく選択してください。'})
            day = query['date'][0]
            setup = archive_setup_status(settings)
            if setup['storageBackend'] == 'google_sheets' and setup['requiresOwnerSetup']:
                return response('503 Service Unavailable', {
                    'code': 'archive_sheets_configuration_required',
                    'error': 'Google Sheetsの発走前保存に必要な設定が不足しています。'})
            # Fixed stage labels only. Never log exception text, HTTP URLs,
            # paid fields, credentials, race keys or horse identifiers.
            stage = 'programme'
            try:
                logging.warning('KEIBA_AUTO_DRAFT_SOURCE stage=programme state=begin')
                programme = normalize_program_rows(fetch_race_program(day), day)
                logging.warning('KEIBA_AUTO_DRAFT_SOURCE stage=programme state=returned')
                # Do not make three more possibly billable JRDB reads when
                # /tra returns zero races. This is a provisional EMPTY
                # programme, never a JRA-certified no-racing-day result.
                entries, training, recent = [], [], []
                source_reads = 1
                if programme:
                    stage = 'entries'
                    logging.warning('KEIBA_AUTO_DRAFT_SOURCE stage=entries state=begin')
                    entries = fetch_horse_entries(day)
                    logging.warning('KEIBA_AUTO_DRAFT_SOURCE stage=entries state=returned')
                    stage = 'training'
                    logging.warning('KEIBA_AUTO_DRAFT_SOURCE stage=training state=begin')
                    training = fetch_training_analysis(day)
                    logging.warning('KEIBA_AUTO_DRAFT_SOURCE stage=training state=returned')
                    stage = 'recent'
                    logging.warning('KEIBA_AUTO_DRAFT_SOURCE stage=recent state=begin')
                    recent = fetch_recent_runs(day)
                    logging.warning('KEIBA_AUTO_DRAFT_SOURCE stage=recent state=returned')
                    source_reads = 4
                stage = 'day_research'
                research = owner_day_research(
                    programme, entries, training, recent, day,
                    source_read_count=source_reads)
                # _now_in_jst() intentionally returns an ISO string for
                # other owner endpoints; draft and receipt signing require
                # the same timezone-aware datetime object instead.
                # Never replace it with browser time or a second clock read.
                captured_at = datetime.fromisoformat(_now_in_jst())
                stage = 'draft_generation'
                report = build_owner_auto_drafts(
                    programme, research, day, now=captured_at)
                stage = 'receipt_signing'
                has_archive = archive_enabled(settings)
                signing_secret = (archive_signing_secret(settings)
                                  if has_archive else password)
                receipts = seal_auto_research_drafts(
                    report, signing_secret, now=captured_at)
                report['archiveEnabled'] = has_archive
                report['archiveRecordCount'] = 0
                report['archiveConflictCount'] = 0
                if has_archive:
                    stage = 'receipt_archiving'
                    selected_day = day[:4] + '-' + day[4:6] + '-' + day[6:]
                    # Persist only signed tickets, not any licensed source rows.
                    # DB clock guards races that have already started.
                    try:
                        saved = save_first_and_read(
                            settings, signing_secret, selected_day, receipts)
                    except ArchiveDeadlinePassed:
                        # The original batch wrote no rows. Redact only races
                        # now past off, then retry the remaining signed drafts.
                        report['researchReceipts'] = receipts
                        report['researchReceiptCount'] = len(receipts)
                        retry_time = datetime.fromisoformat(_now_in_jst())
                        if not expire_undelivered_drafts(report, retry_time):
                            raise
                        receipts = report['researchReceipts']
                        saved = save_first_and_read(
                            settings, signing_secret, selected_day, receipts)
                    report['archiveRecordCount'] = len(saved)
                    fresh_receipts_by_race = {
                        (x['snapshot']['track'], x['snapshot']['race']): x
                        for x in receipts
                    }
                    matches, conflicting_races = [], set()
                    for original in saved:
                        snapshot = original['snapshot']
                        coord = (snapshot['track'], snapshot['race'])
                        current = fresh_receipts_by_race.get(coord)
                        if current is None:
                            continue
                        # Tickets AND the off-time must match the FIRST
                        # server-stored receipt, never the latest analysis.
                        if same_archived_draft(snapshot, current['snapshot']):
                            matches.append(original)
                        else:
                            conflicting_races.add(coord)
                    # The current calculation may disagree with the immutable
                    # original. It must never be displayed as a fresh usable
                    # formation while only the older one is actually archived.
                    for row in report['races']:
                        if (row['track'], row['race']) in conflicting_races:
                            row.update({
                                'status': 'hold', 'reason': 'archived_earlier_draft',
                                'runners': [], 'first': [], 'second': [],
                                'third': [], 'tickets': [], 'points': 0,
                                'amountYen': 0,
                            })
                    if conflicting_races:
                        report['draftCount'] = sum(
                            r['status'] == 'provisional_draft' for r in report['races'])
                        report['holdCount'] = sum(
                            r['status'] == 'hold' for r in report['races'])
                        reasons = {}
                        for row in report['races']:
                            if row['status'] == 'hold':
                                code = row['reason']
                                reasons[code] = reasons.get(code, 0) + 1
                        report['holdReasons'] = reasons
                    receipts = matches
                    report['archiveConflictCount'] = len(conflicting_races)
                report['researchReceipts'] = receipts
                report['researchReceiptCount'] = len(receipts)
                report['serverStamped'] = True
                report['captureAuditVerified'] = False
                # The owner-private 10-factor contract is a faithful
                # projection of the SAME guarded 2-factor snapshot. It
                # explicitly marks eight factors unassessed and provides
                # the agreed weights/grade thresholds; it MUST NOT
                # manufacture a ten-factor score or change sealed tickets.
                report['tenFactorPreview'] = ten_factor_contract(report)
                # A successful /tcy HTTP response is not proof that any
                # training record belongs to today's runners. Diagnose the
                # original SAME /tra,/tky,/tcy,/tze reads separately.
                # Only aggregate counts and a fixed status reach the owner;
                # no new JRDB read or invented "provider not published" claim.
                stage = 'training_source_delivery'
                try:
                    report['trainingSourceDelivery'] = observe_training_source_delivery(
                        programme, entries, training, recent, day,
                        source_read_count=source_reads)
                except (CoverageError, ValueError, TypeError, KeyError):
                    logging.warning('KEIBA_TRAINING_DELIVERY=unavailable')
                # Optional source evidence requires all four underlying
                # reads. A one-read empty /tra programme has no material
                # coverage to evaluate (and NOT zero graded horses).
                report['sourceMaterials'] = unavailable_draft_materials()
                if programme:
                    # Diagnostic sink is ephemeral, contains only counters
                    # and fixed codes, and is NEVER sent in the response.
                    material_diag = {}
                    try:
                        report['sourceMaterials'] = observe_owner_draft_materials_isolated(
                            programme, entries, training, recent, day,
                            diagnostics=material_diag)
                    except (CoverageError, ValueError, TypeError, KeyError) as exc:
                        logging.warning(
                            'KEIBA_AUTO_DRAFT_MATERIALS=unavailable reason=%s',
                            safe_material_error_code(exc))
                    if report['sourceMaterials']['status'] != 'observed':
                        logging.warning(
                            'KEIBA_AUTO_DRAFT_MATERIALS status=%s '
                            'whole_day=%s fallback=%s verified=%s rejected=%s',
                            report['sourceMaterials']['status'],
                            material_diag.get('wholeDayCode', 'not_attempted'),
                            'yes' if material_diag.get('fallbackUsed') else 'no',
                            material_diag.get('verifiedRaces', 0),
                            material_diag.get('rejectedRaces', 0))
                # Fifth, optional owner-private source read: current /tka
                # ground condition context. Never infer actual aptitude from
                # venue conditions alone; a separate, explicitly provisional
                # muddy-ground research signal may combine vetted /tky codes.
                # A missing/invalid response
                # must NOT affect already-sealed prestart forecasts.
                # The normalized /tra programme is still usable when /tka
                # is temporarily unavailable.
                report['raceContext'] = audit_race_context(programme, [], day)
                report['raceContext']['conditionProviderReadCount'] = 0
                report['raceContext']['conditionProviderFetchStatus'] = 'unavailable'
                # A fixed owner-safe category; never serialize JRDBError itself.
                report['raceContext']['conditionProviderFailureCode'] = 'not_attempted'
                if programme:
                    report['raceContext']['conditionProviderReadCount'] = 1
                    try:
                        logging.warning(
                            'KEIBA_AUTO_DRAFT_SOURCE stage=optional_going state=begin')
                        conditions = fetch_venue_conditions(day)
                        logging.warning(
                            'KEIBA_AUTO_DRAFT_SOURCE stage=optional_going state=returned')
                        # The JRDB venue update must be no later than the
                        # original server-side forecast lock, not the final
                        # response time after the optional source read.
                        checked = audit_race_context(
                            programme, conditions, day,
                            assessment_cutoff=captured_at)
                        checked['conditionProviderReadCount'] = 1
                        checked['conditionProviderFetchStatus'] = 'received'
                        checked['conditionProviderFailureCode'] = 'none'
                        report['raceContext'] = checked
                    except (JRDBError, RaceContextError, ValueError,
                            TypeError, KeyError) as exc:
                        # Only a stable enum; NEVER the exception string,
                        # which could contain licensed provider fields.
                        code = safe_context_error_code(exc)
                        report['raceContext']['conditionProviderFailureCode'] = code
                        logging.warning(
                            'KEIBA_AUTO_DRAFT_CONTEXT=unavailable reason=%s',
                            code)
                # Optional /tka and source analysis can outlast a provisional
                # start time. Re-check the SERVER clock immediately before
                # return; suppress any newly late formation/receipt in this
                # response without touching an earlier archived HMAC record.
                # Never reuse browser time or create post-off betting evidence.
                stage = 'final_prestart_gate'
                final_prestart_checked_at = datetime.fromisoformat(_now_in_jst())
                expired_before_delivery = expire_undelivered_drafts(
                    report, final_prestart_checked_at)
                if expired_before_delivery:
                    report['tenFactorPreview'] = ten_factor_contract(report)
                # Cross-check prior-result keys in the SAME /tky source with
                # the /tze-derived recent evidence (never a new paid read).
                # Post-off and withdrawn races remain held; this cannot sign
                # new wagers or turn sparse evidence into official grades.
                stage = 'recent_crossfeed_diagnostic'
                try:
                    report['recentCrossfeedDiagnostic'] = recent_crossfeed_diagnostics(
                        programme, entries, report, day)
                except (CoverageError, ValueError, TypeError, KeyError):
                    logging.warning('KEIBA_RECENT_CROSSFEED=unavailable')
                # /tky includes a separate analyst 'training_index' even
                # when /tcy has no current workout records. Show only a
                # read-only observed-order study for PRESTART held races.
                # Never substitute this different index for /tcy grades,
                # assign fabricated 30pt scores, or create signed tickets.
                # Reuse today's validated inputs; no extra provider reads.
                try:
                    provisional_factors = isolated_automatic_factor_scores(
                        programme, entries, recent, day,
                        now=final_prestart_checked_at,
                        race_context=report.get('raceContext'))
                    # Compare against the FINAL race-day draft/held roster,
                    # including archive conflicts and expired races. A
                    # mismatch quarantines only optional research points.
                    report['automaticFactorScores'] = reconcile_factor_rosters_with_drafts(
                        provisional_factors, report)
                    isolated = report['automaticFactorScores']['isolatedHeldRaces']
                    logging.warning(
                        'KEIBA_AUTOMATIC_FACTOR_ISOLATION invalid_races=%s '
                        'other_races=%s formal=ungraded jra=unverified',
                        isolated,
                        len(report['automaticFactorScores']['races']) - isolated)
                except (CoverageError, ValueError, TypeError, KeyError):
                    logging.warning('KEIBA_AUTOMATIC_FACTOR_SCORES=unavailable')
                # Research only: never replace held 2-factor drafts or issue
                # receipts. Reuse today's five hypothesis scores; zero reads.
                if 'automaticFactorScores' in report:
                    try:
                        report['comparableFactorResearch'] = preview_comparable_factor_holds(
                            report, report['automaticFactorScores'], day,
                            now=final_prestart_checked_at)
                        # Counts only; useful for the next live weekend.
                        # No day, venue, horse, wager, paid record or URL.
                        comp = report['comparableFactorResearch']
                        counts = comp['diagnostics']
                        logging.warning(
                            'KEIBA_COMPARABLE_FACTOR_SUMMARY reviewed=%s previews=%s '
                            'training_missing=%s insufficient_shared_weight=%s '
                            'tie_or_point_limit=%s roster_mismatch=%s '
                            'factor_invalid=%s time_unavailable=%s ineligible=%s '
                            'jra=unverified formal=ungraded',
                            comp['reviewedHeldRaces'], comp['unsignedReferenceCount'],
                            counts['training_missing'],
                            counts['insufficient_shared_weight'],
                            counts['tie_or_point_limit'], counts['roster_mismatch'],
                            counts['factor_invalid'], counts['time_unavailable'],
                            counts['ineligible'])
                    except (CoverageError, ValueError, TypeError, KeyError):
                        logging.warning('KEIBA_COMPARABLE_FACTOR_RESEARCH=unavailable')
                # Existing issued 2-factor research drafts can ALSO be
                # compared with all currently observed common-source factors.
                # This second read-only reference is not a replacement:
                # no new issue/signature, change in rank, archive or ROI.
                if 'automaticFactorScores' in report:
                    stage = 'provisional_seven_factor_reference'
                    try:
                        report['provisionalFactorResearch'] = preview_provisional_seven_factors(
                            report, report['automaticFactorScores'], day,
                            now=final_prestart_checked_at)
                        p7 = report['provisionalFactorResearch']
                        logging.warning(
                            'KEIBA_PROVISIONAL_SEVEN_FACTOR reviewed=%s '
                            'previews=%s jra=unverified formal=ungraded',
                            p7['reviewedPrestartDraftRaces'],
                            p7['unsignedReferenceCount'])
                    except (CoverageError, ValueError, TypeError, KeyError):
                        logging.warning('KEIBA_PROVISIONAL_SEVEN_FACTOR=unavailable')
                stage = 'tky_training_study'
                try:
                    report['tkyTrainingStudy'] = tky_training_index_study(
                        programme, entries, report, day,
                        now=final_prestart_checked_at)
                except (CoverageError, ValueError, TypeError, KeyError):
                    logging.warning('KEIBA_TKY_TRAINING_STUDY=unavailable')
                # When ALL current runners have expert arrows, preserve
                # exact equal-value tiers in an independent unsigned 3連単
                # research example. This never changes the held 2-factor
                # draft, assessment status or any signed/wager record.
                stage = 'tky_arrow_formation_preview'
                if 'tkyTrainingStudy' in report:
                    try:
                        report['tkyArrowFormationPreview'] = preview_tky_arrow_formations(
                            report, report['tkyTrainingStudy'], day,
                            now=final_prestart_checked_at)
                    except (CoverageError, ValueError, TypeError, KeyError):
                        logging.warning('KEIBA_TKY_ARROW_FORMATION=unavailable')
                # Source-presence per horse: derive from the SAME four
                # in-memory reads, AFTER the final server prestart gate has
                # suppressed any newly late draft. Never re-create a hidden
                # held race's runner list, introduce grades, or pay for more
                # provider reads. Fail closed if optional evidence differs.
                stage = 'runner_source_observations'
                try:
                    report['runnerSourceEvidence'] = observe_owner_runner_sources(
                        programme, entries, training, recent, day, report)
                except (CoverageError, ValueError, TypeError, KeyError):
                    report['runnerSourceEvidence'] = {
                        'version': 'owner-runner-source-hints-1',
                        'raceCount': 0, 'races': [],
                        'observedRaceCount': 0, 'unavailableRaceCount': 0,
                        'factorFields': ['pedigree', 'draw_weight',
                                         'jockey_stable', 'rotation',
                                         'past_corner'],
                        'verifiedNewFactorCount': 0,
                        'officialJraVerified': False,
                        'overallPredictionReady': False,
                        'bettingReady': False,
                        'researchOnly': True, 'privateOwnerOnly': True,
                        'newProviderRequests': 0,
                        'rawSourceRowsIncluded': False,
                    }
                    logging.warning(
                        'KEIBA_AUTO_DRAFT_RUNNER_MATERIALS=unavailable')
                # Re-audit the FINAL response, which may now hold newly
                # started races. No additional provider reads and no grades.
                report['sourcePassport'] = safe_owner_day_source_passport(report)
                # Aggregate only validated same-day provisional 33pt grades
                # and the five existing uncalibrated 57pt research rules.
                # This cannot rank, publish, verify JRA or issue tickets.
                # A bad optional observation never blocks an older draft.
                if 'automaticFactorScores' in report:
                    stage = 'seven_factor_read_only'
                    try:
                        report['sevenFactorCoverage'] = seven_factor_research_coverage(
                            report, now=final_prestart_checked_at)
                    except (CoverageError, ValueError, TypeError, KeyError):
                        logging.warning('KEIBA_SEVEN_FACTOR_COVERAGE=unavailable')
                # Run the ACTUAL full-ten gate using today's vetted date,
                # venue, race, horse-number and post-time coordinates. The
                # JRDB 2+5 experimental grades are *never* promoted:
                # formal assessments are all 未評価; JRA flags are false.
                # No new provider calls, rank, ticket, receipt or wager.
                stage = 'formal_ten_live_shadow'
                try:
                    report['formalGateShadow'] = live_formal_gate_shadow(
                        report, day, now=final_prestart_checked_at)
                except (CoverageError, ValueError, TypeError, KeyError):
                    logging.warning('KEIBA_FORMAL_TEN_SHADOW=unavailable')
                # The missing 3-point recent factor may be bounded without
                # assigning any imaginary grade. Only race groups invariant
                # under ALL possible recent grades get a separate read-only
                # research example. Keep ordinary sealed 2-factor drafts,
                # archive and official gates exactly as they were.
                stage = 'uncertain_recent_preview'
                try:
                    report['uncertainRecentResearch'] = preview_missing_recent_holds(
                        report, day, now=final_prestart_checked_at)
                except (CoverageError, ValueError, TypeError, KeyError):
                    # Optional experiment must not fail a signed forecast.
                    logging.warning('KEIBA_UNCERTAIN_RECENT=unavailable')
                    report['uncertainRecentResearch'] = {
                        'version': 'owner-uncertain-recent-preview-1',
                        'date': day, 'raceCount': report['raceCount'],
                        'reviewedPrestartMissingFactorRaces': 0,
                        'safeResearchPreviewCount': 0, 'races': [],
                        'researchOnly': True, 'privateOwnerOnly': True,
                        'independentJraVerified': False,
                        'officialJraVerified': False,
                        'formalTenFactorReady': False,
                        'predictionReady': False, 'bettingReady': False,
                        'changesExistingDrafts': False,
                        'changesExistingReceipts': False,
                        'newProviderRequests': 0, 'ticketsIssued': 0,
                        'note': '追加の研究用候補は確認できません。',
                    }
                # Held complete-score ties may yield an UNSIGNED 12-48 point
                # research shape without splitting exact score groups. Never
                # amend existing drafts or backfill races after their off.
                stage = 'held_tie_48_preview'
                try:
                    report['heldTie48Research'] = preview_held_ties_48(
                        report, day, now=final_prestart_checked_at)
                except (CoverageError, ValueError, TypeError, KeyError):
                    logging.warning('KEIBA_HELD_TIE_48=unavailable')
                    report['heldTie48Research'] = {
                        'version': 'owner-held-tie-48-preview-1',
                        'date': day, 'raceCount': report['raceCount'],
                        'reviewedPrestartTieHolds': 0,
                        'unsignedReferenceCount': 0, 'races': [],
                        'researchOnly': True, 'privateOwnerOnly': True,
                        'officialJraVerified': False,
                        'formalTenFactorReady': False,
                        'predictionReady': False, 'bettingReady': False,
                        'changesExistingDrafts': False,
                        'changesExistingReceipts': False,
                        'newProviderRequests': 0, 'ticketsIssued': 0,
                        'note': '同点レースの追加参考は確認できません。',
                    }
                # Optional, read-only real workout-index order within the
                # SAME provisional S/A/B/C grade. No invented centipoints,
                # raw JRDB values, additional provider calls or new tickets.
                # Use the FINAL server clock, not the earlier draft clock.
                stage = 'workout_index_order'
                try:
                    report['workoutIndexOrder'] = workout_index_order(
                        programme, entries, training, report, day,
                        now=final_prestart_checked_at)
                except (CoverageError, ValueError, TypeError, KeyError):
                    report['workoutIndexOrder'] = unavailable_workout_order(
                        day, report['raceCount'])
                    logging.warning('KEIBA_WORKOUT_ORDER=unavailable')
                # Freeze ONLY originally observed prestart rank-order groups
                # with a separate HMAC domain. This makes future out-of-time
                # provider study possible without revising existing bet slips
                # or retaining raw licensed /tcy index numbers.
                report['workoutOrderReceipts'] = []
                # Separate numeric research, never signed or used as a
                # formal score. Reuse the same request's verified order.
                try:
                    report['workoutNumericComparison'] = workout_numeric_comparison(
                        programme, entries, training, report['workoutIndexOrder'],
                        day, now=final_prestart_checked_at)
                except (CoverageError, ValueError, TypeError, KeyError):
                    logging.warning('KEIBA_WORKOUT_NUMERIC_COMPARISON=unavailable')
                # Independent partial-index reference; never an input to the
                # original paired model, saved picks or signed studies.
                try:
                    report['workoutSingleIndexComparison'] = workout_single_index_comparison(
                        programme, entries, training, report, day,
                        now=final_prestart_checked_at)
                except (CoverageError, ValueError, TypeError, KeyError):
                    logging.warning('KEIBA_WORKOUT_SINGLE_INDEX_COMPARISON=unavailable')
                stage = 'workout_order_locks'
                try:
                    report['workoutOrderReceipts'] = issue_workout_locks(
                        report, signing_secret, final_prestart_checked_at)
                except (WorkoutLockError, ValueError, TypeError, KeyError):
                    logging.warning('KEIBA_WORKOUT_LOCK=unavailable')
                report['workoutOrderReceiptCount'] = len(
                    report['workoutOrderReceipts'])
                # Store only derived, versioned research observations of the
                # same source at the final prestart gate (no reads after it).
                # Independent HMAC, no extra provider or clock calls.
                report['factorObservationReceipts'] = []
                if 'sevenFactorCoverage' in report:
                    try:
                        report['factorObservationReceipts'] = issue_factor_captures(
                            report, signing_secret, final_prestart_checked_at, programme=programme)
                    except (FactorCaptureError, CoverageError, ValueError,
                            TypeError, KeyError, ArithmeticError):
                        logging.warning('KEIBA_FACTOR_OBSERVATIONS=unavailable')
                report['factorObservationReceiptCount'] = len(
                    report['factorObservationReceipts'])
                # Separate neutral cohort labels, never a direction or grade.
                from owner_draw_weight_study import issue_draw_locks
                report['drawWeightReceipts'] = []
                try:
                    report['drawWeightReceipts'] = issue_draw_locks(
                        programme, entries, report, signing_secret, final_prestart_checked_at)
                except (FactorCaptureError, CoverageError, ValueError, TypeError, KeyError, ArithmeticError):
                    logging.warning('KEIBA_DRAW_WEIGHT_STUDY=unavailable')
                report['drawWeightReceiptCount'] = len(report['drawWeightReceipts'])
                from owner_pedigree_capture import issue_pedigree_locks
                report['pedigreeStudyReceipts'] = []
                try:
                    report['pedigreeStudyReceipts'] = issue_pedigree_locks(
                        programme, entries, report, signing_secret, final_prestart_checked_at)
                except (FactorCaptureError, CoverageError, ValueError, TypeError, KeyError, ArithmeticError):
                    logging.warning('KEIBA_PEDIGREE_STUDY=unavailable')
                report['pedigreeStudyReceiptCount'] = len(report['pedigreeStudyReceipts'])
                from owner_staff_capture import issue_staff_locks
                report['staffStudyReceipts'] = []
                try:
                    report['staffStudyReceipts'] = issue_staff_locks(
                        programme, entries, report, signing_secret, final_prestart_checked_at)
                except (FactorCaptureError, CoverageError, ValueError, TypeError, KeyError, ArithmeticError):
                    logging.warning('KEIBA_STAFF_COHORT=unavailable')
                report['staffStudyReceiptCount'] = len(report['staffStudyReceipts'])
                from owner_rotation_study import issue_rotation_locks
                report['rotationStudyReceipts'] = []
                try:
                    report['rotationStudyReceipts'] = issue_rotation_locks(
                        programme, entries, recent, report, signing_secret, final_prestart_checked_at)
                except (FactorCaptureError, CoverageError, ValueError, TypeError, KeyError, ArithmeticError):
                    logging.warning('KEIBA_ROTATION_STUDY=unavailable')
                report['rotationStudyReceiptCount'] = len(report['rotationStudyReceipts'])
                # Operator-only one-line evidence of finishing a private
                # request: one /tra read for empty days or four core reads
                # plus optional /tka for a populated programme.
                # Fixed, aggregate values only: NO date, horse, race key,
                # paid source row, credentials, host URL, or ticket contents.
                # A live connection probe alone is not evidence of this step.
                logging.warning(
                    'KEIBA_AUTO_DRAFT_PIPELINE status=complete '
                    'programme=%s source_reads=%s drafts=%s holds=%s receipts=%s '
                    'material=%s course=%s hold_causes=%s factor_gaps=%s '
                    'factor_gap_causes=%s recent_crossfeed=%s unsigned_sparse_previews=%s '
                    'tie_boundary_rescues=%s unsigned_tie_48_previews=%s training_feed=%s '
                    'training_index_rows=%s expired_on_return=%s '
                    'jra=unverified formal=ungraded',
                    'present' if report['raceCount'] else 'empty',
                    report['sourceReadCount'],
                    report['draftCount'], report['holdCount'],
                    report['researchReceiptCount'],
                    report['sourceMaterials']['status'],
                    report['raceContext']['conditionProviderFetchStatus'],
                    compact_hold_diagnostics(report),
                    compact_factor_shortage_diagnostics(report),
                    compact_missing_reason_diagnostics(report),
                    compact_recent_crossfeed_log(report.get('recentCrossfeedDiagnostic')),
                    report['uncertainRecentResearch']['safeResearchPreviewCount'],
                    sum(1 for row in report['races']
                        if row['status'] == 'provisional_draft'
                        and len(row['first']) == 2
                        and len(row['second']) == 6
                        and len(row['third']) == 6
                        and row['points'] == 40),
                    report['heldTie48Research']['unsignedReferenceCount'],
                    report.get('trainingSourceDelivery', {}).get('status', 'unavailable'),
                    report.get('trainingSourceDelivery', {}).get(
                        'trainingRunnersWithBothIndices', 0),
                    expired_before_delivery,
                )
            except ArchiveAuthorizationRequired:
                return response('503 Service Unavailable', {
                    'code': 'archive_sheets_authorization_required',
                    'error': 'Apps ScriptにGoogle Sheetsのアクセス許可が必要です。',
                    'failureStage': stage, 'failureKind': 'receipt_guard',
                    'failureDetail': None})
            except (JRDBError, ProgrammeFormatError, CoverageError,
                    ReceiptError, ArchiveUnavailable, ValueError, TypeError, KeyError) as exc:
                if isinstance(exc, JRDBError):
                    # Safe, coarse operator diagnostics for Saturday. The
                    # private adapter emits HTTP status codes itself; do not
                    # include any source messages, URLs or keys in responses.
                    message = str(exc)
                    if 'HTTP 401)' in message:
                        kind = 'provider_auth'
                    elif 'HTTP 403)' in message:
                        kind = 'provider_entitlement'
                    elif 'HTTP 429)' in message:
                        kind = 'provider_rate_limit'
                    else:
                        kind = 'provider'
                elif isinstance(exc, ProgrammeFormatError):
                    kind = 'programme_format'
                elif isinstance(exc, CoverageError):
                    kind = 'source_validation'
                elif isinstance(exc, (ReceiptError, ArchiveUnavailable)):
                    kind = 'receipt_guard'
                else:
                    kind = 'invalid_data'
                detail = (DAY_DRAFT_ISSUES.get(str(exc), 'other')
                          if stage == 'draft_generation' and type(exc) is CoverageError
                          else final_gate_failure_detail(exc)
                          if stage == 'final_prestart_gate' and type(exc) is CoverageError
                          else None)
                logging.warning('KEIBA_AUTO_DRAFT_FAILURE stage=%s kind=%s detail=%s',
                                stage, kind, detail or 'none')
                return response('502 Bad Gateway', {
                    'error': 'JRDB資料を安全に自動照合できませんでした。研究用3連単案は作成しません。',
                    'failureStage': stage, 'failureKind': kind,
                    'failureDetail': detail})
            # Reuse the successful owner-triggered report only; do not make
            # the new reference projection a condition for existing receipts.
            if score_reference_enabled and 'sevenFactorCoverage' in report:
                try:
                    score_reference.capture(report, now=final_prestart_checked_at)
                except (CoverageError, ValueError, TypeError, KeyError, ArithmeticError):
                    logging.warning('KEIBA_OWNER_SCORE_REFERENCE=unavailable')
            return response('200 OK', report)
        if method == 'GET' and path == '/api/jrdb/selected-readiness':
            # Single owner-triggered request with one /tra /tky /tcy /tze /tka
            # read each; only a selected race's redacted counts leave the server.
            if (settings.get('JRDB_PRIVATE_ENABLED') != '1'
                    or settings.get('GITHUB_ACTIONS') == 'true'
                    or not all(settings.get(k) for k in ('JRDB_API_KEY', 'JRDB_AUTH_KEY'))):
                return response('503 Service Unavailable', {
                    'error': '実データの安全な本人用接続がまだ有効ではありません。'})
            query = parse_qs(environ.get('QUERY_STRING', ''), keep_blank_values=True)
            if (set(query) != {'date', 'track', 'race'}
                    or any(len(values) != 1 for values in query.values())):
                return response('400 Bad Request', {
                    'error': '開催日・競馬場・レースを1つずつ選んでください。'})
            date, track, number = (query['date'][0], query['track'][0], query['race'][0])
            valid_tracks = {
                '札幌', '函館', '福島', '新潟', '東京',
                '中山', '中京', '京都', '阪神', '小倉',
            }
            if (not _valid_date(date) or track not in valid_tracks
                    or number not in {str(i) for i in range(1, 13)}):
                return response('400 Bad Request', {'error': '指定された開催日・競馬場・Rが不正です。'})
            # Stage-only diagnostics: do not log or reveal provider rows,
            # tokens, request URLs, horse IDs, source timestamps, or errors.
            # The owner can distinguish provider retrieval failures from
            # cross-source validation failures without disclosing paid data.
            stage = '番組'
            try:
                programme = normalize_program_rows(fetch_race_program(date), date)
                stage = '出走馬'
                entries = fetch_horse_entries(date)
                stage = '調教'
                training = fetch_training_analysis(date)
                stage = '近走'
                recent = fetch_recent_runs(date)
                stage = '馬場'
                venue_status = 'ok'
                venue_note = None
                venue_failure_kind = None
                try:
                    conditions = fetch_venue_conditions(date)
                except JRDBError as venue_exc:
                    # /tka is optional for a *research-only coverage report*.
                    # Discard its entire response on ANY failure, including
                    # auth, quota, mismatched echo, schema, and HTTP errors.
                    # Do not merge, infer, reuse or persist venue/going values.
                    # The FOUR previously validated sources remain usable
                    # for redacted coverage diagnostics only. Never forecast.
                    msg = str(venue_exc)
                    if 'HTTP 401' in msg or 'HTTP 403' in msg:
                        venue_failure_kind = 'permission'
                    elif 'HTTP 429' in msg:
                        venue_failure_kind = 'rate_limit'
                    elif 'HTTP ' in msg:
                        venue_failure_kind = 'http'
                    elif 'different ' in msg or 'mismatch' in msg:
                        venue_failure_kind = 'inconsistent'
                    elif 'response' in msg or 'unsuccessful' in msg:
                        venue_failure_kind = 'provider_response'
                    else:
                        venue_failure_kind = 'connection'
                    conditions = []
                    venue_status = 'unavailable'
                    venue_note = ('JRDB馬場APIの取得に失敗。馬場は未確認。'
                                  '他の資料の件数のみ表示します。'
                                  'JRA公式照合・AI予想・馬券生成は未実施。')
                stage = '資料照合'
                validation_diag = {}
                report = selected_race_readiness(
                    programme, entries, training, recent, conditions,
                    date, track, int(number), _now_in_jst(),
                    diagnostic=validation_diag,
                    include_runner_research=(
                        settings.get("KEIBA_RENDER_PRIVATE_ONLY") == "1"
                        and settings.get("KEIBA_RENDER_PREVIEW_ONLY") != "1"
                    )
                )
                # Only coarse coverage status leaves the authenticated service.
                # No raw venue errors, timestamps, horses, or API credentials.
                report['venueFetchStatus'] = venue_status
                report['venueFetchNotice'] = venue_note
                report['venueFailureKind'] = venue_failure_kind
            except (JRDBError, ProgrammeFormatError, CoverageError,
                    RaceContextError, FreshnessError, ValueError, KeyError, TypeError) as exc:
                category = ('API応答' if isinstance(exc, JRDBError)
                            else '資料整合性' if isinstance(
                                exc, (ProgrammeFormatError, CoverageError,
                                      RaceContextError, FreshnessError))
                            else '入力形式')
                safe_stage_names = {
                    'source_selection': '選択レースの資料範囲',
                    'evidence_and_entries': '出走馬・調教の突合',
                    'provider_day_status': '取消・馬場の突合',
                    'venue_freshness': '馬場更新日時',
                    'training_coverage': '調教資料の対応',
                    'recent_coverage': '近走資料の対応',
                    'factor_pairing': '調教と近走の比較',
                    'factor_matrix': '評価資料の結合',
                    'factor_summary': '評価資料の集計',
                    'entry_materials': '血統・斤量・ローテ',
                    'entry_summary': '血統・斤量・ローテの集計',
                    'personnel_materials': '騎手・厩舎・馬体資料',
                    'cross_source_validation': '集計結果の整合性',
                }
                detail_code = validation_diag.get('stage') if stage == '資料照合' else None
                detail = safe_stage_names.get(detail_code)
                # Log a fixed diagnostic code ONLY. Never log exc, URLs,
                # request values, raw provider data or tokens.
                logging.warning("KEIBA_JRDB_SAFE_VALIDATION_STAGE=%s CATEGORY=%s",
                                detail_code if detail else 'fetch',
                                'api' if isinstance(exc, JRDBError)
                                else 'coverage' if isinstance(
                                    exc, (ProgrammeFormatError, CoverageError,
                                          RaceContextError, FreshnessError))
                                else 'format')
                return response('502 Bad Gateway', {
                    'error': ('対象レースの資料を安全に照合できませんでした。'
                              '（停止箇所：' + (detail or stage) + '／' + category + '）')})
            return response('200 OK', report)
        if method == 'GET' and path == '/api/jrdb/evidence':
            if settings.get('JRDB_PRIVATE_ENABLED') != '1' or settings.get('GITHUB_ACTIONS') == 'true':
                return response('503 Service Unavailable', {'error': 'JRDB接続はまだ有効になっていません。'})
            query = parse_qs(environ.get('QUERY_STRING', ''), keep_blank_values=True)
            if set(query) != {'date'} or len(query['date']) != 1:
                return response('400 Bad Request', {'error': '開催日を1つ指定してください。'})
            try:
                date = query['date'][0]
                programme = normalize_program_rows(fetch_race_program(date), date)
                entries = fetch_horse_entries(date)
                training = fetch_training_analysis(date)
                previous = fetch_recent_runs(date)
                coverage = audit_evidence_coverage(programme, entries, training, previous, date)
                coverage['assessmentPreflight'] = audit_assessment_preflight(coverage)
                training_hints = build_training_hints(programme, entries, training, date)
                recent_hints = build_recent_hints(programme, entries, previous, date)
                coverage['trainingHypothesis'] = summarize_training_hints(training_hints)
                coverage['recentHypothesis'] = summarize_recent_hints(recent_hints)
                coverage['positionObservations'] = summarize_position_observations(recent_hints)
                coverage['dualFactorReadiness'] = summarize_dual_factor_readiness(
                    training_hints, recent_hints)
            except (JRDBError, ProgrammeFormatError, CoverageError, ValueError):
                return response('502 Bad Gateway', {'error': '資料件数や評価準備の照合ができませんでした。接続や応答形式を確認してください。'})
            return response('200 OK', coverage)
        if method == 'POST' and path == '/api/jrdb/history':
            # Separate opt-in: no page load, scheduler, or public feed invokes this.
            if (settings.get('JRDB_PRIVATE_ENABLED') != '1'
                    or settings.get('KEIBA_HISTORY_ENABLED') != '1'
                    or settings.get('GITHUB_ACTIONS') == 'true'
                    or not all(settings.get(k) for k in ('JRDB_API_KEY', 'JRDB_AUTH_KEY'))):
                return response('503 Service Unavailable', {
                    'error': '本人用の過去履歴照合はまだ有効になっていません。'})
            if environ.get('QUERY_STRING', '') or environ.get('CONTENT_TYPE', '').split(';')[0].strip().lower() != 'application/json':
                return response('400 Bad Request', {'error': 'JSONで開催日を指定してください。'})
            try:
                size = int(environ.get('CONTENT_LENGTH', '0'))
                if not 0 < size <= 128:
                    raise ValueError()
                raw = environ['wsgi.input'].read(size)
                if len(raw) != size:
                    raise ValueError()
                args = json.loads(raw)
                if not isinstance(args, dict) or set(args) - {'date', 'limit', 'staffSample', 'staffBatchRaces'}:
                    raise ValueError()
                date, limit = args.get('date'), args.get('limit', 8)
                staff_sample = args.get('staffSample', False)
                staff_batch = args.get('staffBatchRaces', 1)
                if (not _valid_date(date) or type(limit) is not int
                        or not 1 <= limit <= 8 or type(staff_sample) is not bool
                        or type(staff_batch) is not int or staff_batch not in (1, 3)
                        or ('staffBatchRaces' in args and not staff_sample)):

                    raise ValueError()
            except (ValueError, TypeError, UnicodeError, KeyError):
                return response('400 Bad Request', {'error': '開催日または取得上限が不正です。'})
            # Two extra paid historical requests must be an explicit click
            # in the private owner service, never a background/default read.
            if staff_sample and (
                settings.get('KEIBA_RENDER_PRIVATE_ONLY') != '1'
                or settings.get('KEIBA_RENDER_PREVIEW_ONLY') == '1'
            ):
                return response('403 Forbidden', {
                    'error': '過去の騎手厩舎追加照合は本人サービス専用です。'})
            try:
                programme = normalize_program_rows(fetch_race_program(date), date)
                entries = fetch_horse_entries(date)
                previous = fetch_recent_runs(date)
                training = fetch_training_analysis(date)
                current_conditions = fetch_venue_conditions(date)
                preview = run_bounded_history_audit(
                    programme, entries, previous, current_conditions, date,
                    fetch_dra=fetch_historical_race_program,
                    fetch_dka=fetch_historical_venue_conditions, limit=limit,
                    training=training)
                # Server time, not browser time. A receipt exists ONLY if
                # a nonempty research watch was generated before the
                # *provisional JRDB* off-time. This does not attest an
                # independently verified JRA schedule or final result.
                stamp = datetime.fromisoformat(_now_in_jst())
                preview['watchCapture'] = issue_rebound_watch_receipts(
                    preview, programme, password, date, now=stamp
                )
                # Independently sealed, uncalibrated 70-point research.
                # Older mock snapshots without the new research module
                # are kept compatible, and no outcome is ever supplied.
                if 'threeCoreResearch' in preview:
                    preview['coreCapture'] = issue_three_core_receipts(
                        preview, programme, password, date, now=stamp
                    )
                # Separately freeze all FIVE research bands before off.
                # No change to existing 70-point receipts or 3連単.
                if 'fiveCoreResearch' in preview:
                    preview['fiveCoreCapture'] = issue_five_core_receipts(
                        preview, programme, password, date, now=stamp
                    )
                # New policy tickets use their OWN HMAC domain and do not
                # mutate the legacy 70/85 study or signed 2-factor drafts.
                if 'research6FiveDrafts' in preview:
                    preview['research6DraftCapture'] = issue_research6_draft_receipts(
                        preview, programme, password, date, now=stamp
                    )
                    # Preserve the original device receipt and its password
                    # signature. Archive only a separate server-made copy,
                    # signed with the independent persistent archive key.
                    if research79_archive_enabled(settings):
                        try:
                            archive_capture = issue_research6_draft_receipts(
                                preview, programme, archive_signing_secret(settings),
                                date, now=stamp)
                            archived = save_research79_first(
                                settings, date, archive_capture['receipts'])
                            preview['research79Archive'] = {
                                'enabled': True, 'available': bool(archived),
                                'recordCount': len(archived), 'storageReady': True}
                        except ArchiveAuthorizationRequired:
                            preview['research79Archive'] = {
                                'enabled': True, 'available': False,
                                'recordCount': None, 'storageReady': False,
                                'code': 'archive_sheets_authorization_required'}
                        except (ArchiveUnavailable, DraftReceiptError):
                            preview['research79Archive'] = {
                                'enabled': True, 'available': False,
                                'recordCount': None, 'storageReady': False}
                    else:
                        preview['research79Archive'] = {
                            'enabled': False, 'available': False,
                            'recordCount': None, 'storageReady': False}
                # Separate HMAC research provenance from the ungraded
                # sparse/near-missing recent preview. No signing on
                # browser-provided scores, no new source calls, no bets.
                if 'sparseFiveRecentReferences' in preview:
                    preview['sparseFiveCapture'] = issue_sparse_reference_receipts(
                        preview, programme, password, date, now=stamp
                    )
                if staff_sample:
                    # Only the prevalidated fixed first 1 or 3 historical
                    # races. No retries or arbitrary browser-supplied keys.
                    # The original single-race response remains compatible.
                    staff_fn = (inspect_three_past_staff_samples if
                                staff_batch == 3 else inspect_one_past_staff_sample)
                    staff_key = ('pastStaffBatch' if staff_batch == 3
                                 else 'pastStaffSample')
                    # Reuse exactly the /dse responses already fetched by the
                    # explicit 1R/3R staff study; never make a provenance
                    # query or expose raw licensed records to the browser.
                    fetched_dse_rows = []

                    def observe_existing_dse(racekey):
                        rows = fetch_historical_finished_runners(racekey)
                        fetched_dse_rows.append(rows)
                        return rows

                    preview[staff_key] = staff_fn(
                        programme, entries, previous, date,
                        fetch_dky=fetch_historical_runner_staff,
                        fetch_dse=observe_existing_dse,
                        limit=limit,
                    )
                    preview['pastResultUpdateAudit'] = audit_dse_update_fields(
                        fetched_dse_rows, captured_at=stamp
                    )
                    if staff_batch == 3 and preview[staff_key]['providerReadCount']>0:
                        # Unidentified aggregate only; no charged data or
                        # racekeys persist. Signing is server initiated.
                        preview['staffStudyCapture'] = issue_staff_study_receipt(
                            preview[staff_key], password, date, now=stamp
                        )
            except (JRDBError, ProgrammeFormatError, CoverageError,
                    HistoryFetchError, WatchReceiptError, CoreReceiptError,
                    FiveCoreReceiptError, DraftReceiptError,
                    SparseReferenceReceiptError, StaffStudyReceiptError, ValueError,
                    TypeError, KeyError):
                return response('502 Bad Gateway', {
                    'error': '過去馬場の照合に失敗しました。履歴や実接続を確認してください。'})
            return response('200 OK', preview)
        if method == 'POST' and path == '/api/owner-staff-study-verify':
            # Verify only already-issued private aggregate signatures.
            # NO paid provider fetch, new signatures or receipt writes.
            if (settings.get('KEIBA_RENDER_PRIVATE_ONLY') != '1'
                    or settings.get('KEIBA_RENDER_PREVIEW_ONLY') == '1'
                    or settings.get('GITHUB_ACTIONS') == 'true'):
                return response('404 Not Found', {
                    'error': '本人専用でのみ集計記録の署名を確認できます。'})
            if (environ.get('QUERY_STRING', '')
                    or environ.get('CONTENT_TYPE', '').split(';')[0].strip().lower()
                    != 'application/json'):
                return response('400 Bad Request', {
                    'error': '集計記録の確認形式が不正です。'})
            try:
                length = int(environ.get('CONTENT_LENGTH', '0'))
                if not 0 < length <= 250000:
                    raise StaffStudyReceiptError('Invalid request size')
                raw = environ['wsgi.input'].read(length)
                if len(raw) != length:
                    raise StaffStudyReceiptError('Invalid request body')
                args = json.loads(raw)
                if not isinstance(args, dict) or set(args) != {'receipts'}:
                    raise StaffStudyReceiptError('Invalid study confirmation fields')
                verified = verify_staff_study_receipts(
                    args['receipts'], password)
            except (StaffStudyReceiptError, ValueError, TypeError, KeyError):
                return response('400 Bad Request', {
                    'error': '過去の騎手・厩舎研究記録を検証できませんでした。'})
            return response('200 OK', {
                'version': 'owner-staff-study-verify-1',
                'serverSigned': True, 'verifiedDateCount': len(verified),
                'researchOnly': True, 'privateOwnerOnly': True,
                'independentHistoricRaceDedupVerified': False,
                'officialJraVerified': False, 'formalTenPointReady': False,
                'bettingReady': False, 'actualPurchase': False,
                'sourceProviderReadCount': 0,
            })
        if method == 'POST' and path == '/api/owner-sparse-five-verify':
            # Verify only the first-written *research reference* HMAC.
            # No JRDB source reads, result settlement, purchases or signing.
            if (settings.get('KEIBA_RENDER_PRIVATE_ONLY') != '1'
                    or settings.get('KEIBA_RENDER_PREVIEW_ONLY') == '1'
                    or settings.get('GITHUB_ACTIONS') == 'true'):
                return response('404 Not Found', {
                    'error': '本人用の発走前研究記録のみ検証できます。'})
            if (environ.get('QUERY_STRING', '')
                    or environ.get('CONTENT_TYPE', '').split(';')[0].strip().lower()
                    != 'application/json'):
                return response('400 Bad Request', {
                    'error': '発走前研究記録の確認形式が不正です。'})
            try:
                size = int(environ.get('CONTENT_LENGTH', '0'))
                if not 0 < size <= 250000:
                    raise SparseReferenceReceiptError('Invalid verification size')
                raw = environ['wsgi.input'].read(size)
                if len(raw) != size:
                    raise SparseReferenceReceiptError('Truncated research record')
                args = json.loads(raw)
                if not isinstance(args, dict) or set(args) != {'date', 'receipts'}:
                    raise SparseReferenceReceiptError('Invalid research fields')
                verified = verify_sparse_reference_receipts(
                    args['receipts'], password, args['date'])
            except (SparseReferenceReceiptError, ValueError, TypeError, KeyError):
                return response('400 Bad Request', {
                    'error': '発走前研究記録の署名を照合できませんでした。'})
            return response('200 OK', {
                'version': 'owner-sparse-five-verify-1',
                'serverSigned': True, 'recordCount': len(verified),
                'researchOnly': True, 'privateOwnerOnly': True,
                'officialJraVerified': False, 'formalPredictionReady': False,
                'bettingReady': False, 'actualPurchase': False,
                'resultComparisonReady': False, 'newProviderReads': 0,
            })
        if method == 'POST' and path == '/api/owner-research6-result-review':
            # Separate owner-only 79-weight result study. Only signed
            # originals; one opt-in /tse read after a provisional off.
            from owner_research6_result_review import compare_research6_results
            if (settings.get('KEIBA_RENDER_PRIVATE_ONLY') != '1'
                    or settings.get('KEIBA_RENDER_PREVIEW_ONLY') == '1'
                    or settings.get('GITHUB_ACTIONS') == 'true'):
                return response('404 Not Found', {
                    'error': '本人専用サービスでのみ利用できます。'})
            if (environ.get('QUERY_STRING', '')
                    or environ.get('CONTENT_TYPE', '').split(';')[0].strip().lower()
                    != 'application/json'):
                return response('400 Bad Request', {'error': '研究記録の形式が不正です。'})
            try:
                length = int(environ.get('CONTENT_LENGTH', '0'))
                if not 0 < length <= 250000:
                    raise DraftReceiptError('Invalid request size')
                raw = environ['wsgi.input'].read(length)
                if len(raw) != length:
                    raise DraftReceiptError('Incomplete request')
                args = json.loads(raw)
                if not isinstance(args, dict) or set(args) != {'date', 'receipts'}:
                    raise DraftReceiptError('Untrusted request fields')
                day = args['date']
                records = verify_research6_draft_receipts(args['receipts'], password, day)
                if not records:
                    raise DraftReceiptError('No verified research6 drafts')
                stamp = datetime.fromisoformat(_now_in_jst())
                from keiba_100yen_review import _time
                if not any(stamp >= _time(p['scheduledOffAt']) for p in records):
                    return response('200 OK', compare_research6_results(
                        records, [], day, now=stamp, source_read_count=0))
            except (ValueError, TypeError, KeyError, DraftReceiptError):
                return response('400 Bad Request', {'error': '79点研究下書きの署名を確認できません。'})
            if (settings.get('JRDB_PRIVATE_ENABLED') != '1'
                    or not all(settings.get(k) for k in ('JRDB_API_KEY', 'JRDB_AUTH_KEY'))):
                return response('503 Service Unavailable', {'error': 'JRDB成績の接続設定が必要です。'})
            try:
                rows = fetch_finished_race_results(day)
                report = compare_research6_results(records, rows, day, now=stamp)
            except (JRDBError, ValueError, TypeError, KeyError):
                return response('502 Bad Gateway', {'error': 'JRDB暫定着順を安全に照合できません。'})
            return response('200 OK', report)
        if method == 'POST' and path == '/api/owner-research6-payoff-review':
            # Separate owner-only 79-weight payoff study. Only signed
            # originals; one opt-in /thj read after a provisional off.
            from owner_research6_result_review import compare_research6_payoffs
            if (settings.get('KEIBA_RENDER_PRIVATE_ONLY') != '1'
                    or settings.get('KEIBA_RENDER_PREVIEW_ONLY') == '1'
                    or settings.get('GITHUB_ACTIONS') == 'true'):
                return response('404 Not Found', {
                    'error': '本人専用サービスでのみ利用できます。'})
            if (environ.get('QUERY_STRING', '')
                    or environ.get('CONTENT_TYPE', '').split(';')[0].strip().lower()
                    != 'application/json'):
                return response('400 Bad Request', {'error': '研究記録の形式が不正です。'})
            try:
                length = int(environ.get('CONTENT_LENGTH', '0'))
                if not 0 < length <= 250000:
                    raise DraftReceiptError('Invalid request size')
                raw = environ['wsgi.input'].read(length)
                if len(raw) != length:
                    raise DraftReceiptError('Incomplete request')
                args = json.loads(raw)
                if not isinstance(args, dict) or set(args) != {'date', 'receipts'}:
                    raise DraftReceiptError('Untrusted request fields')
                day = args['date']
                records = verify_research6_draft_receipts(args['receipts'], password, day)
                if not records:
                    raise DraftReceiptError('No verified research6 drafts')
                stamp = datetime.fromisoformat(_now_in_jst())
                from keiba_100yen_review import _time
                if not any(stamp >= _time(p['scheduledOffAt']) for p in records):
                    return response('200 OK', compare_research6_payoffs(
                        records, [], day, now=stamp, source_read_count=0))
            except (ValueError, TypeError, KeyError, DraftReceiptError):
                return response('400 Bad Request', {'error': '79点研究下書きの署名を確認できません。'})
            if (settings.get('JRDB_PRIVATE_ENABLED') != '1'
                    or not all(settings.get(k) for k in ('JRDB_API_KEY', 'JRDB_AUTH_KEY'))):
                return response('503 Service Unavailable', {'error': 'JRDB払戻の接続設定が必要です。'})
            try:
                rows = fetch_finished_race_payoffs(day)
                report = compare_research6_payoffs(records, rows, day, now=stamp)
            except (JRDBError, ValueError, TypeError, KeyError):
                return response('502 Bad Gateway', {'error': 'JRDB払戻を安全に照合できません。'})
            return response('200 OK', report)
        if method == 'POST' and path == '/api/owner-jvdata-hr-reference-review':
            # The browser may upload only the sanitized JSON created locally.
            # It remains an unauthenticated reference source: no official
            # result/ROI state or archived receipt is written here.
            from owner_jvdata_hr_result import (
                compare_research79_with_sanitized_hr, HrResultError,
            )
            if (settings.get('KEIBA_RENDER_PRIVATE_ONLY') != '1'
                    or settings.get('KEIBA_RENDER_PREVIEW_ONLY') == '1'
                    or settings.get('GITHUB_ACTIONS') == 'true'):
                return response('404 Not Found', {
                    'error': '本人専用サービスでのみ利用できます。'})
            if (environ.get('QUERY_STRING', '')
                    or environ.get('CONTENT_TYPE', '').split(';')[0].strip().lower()
                    != 'application/json'):
                return response('400 Bad Request', {'error': '参考払戻の形式が不正です。'})
            try:
                length = int(environ.get('CONTENT_LENGTH', '0'))
                if not 0 < length <= 350000:
                    raise HrResultError('Invalid request size')
                raw = environ['wsgi.input'].read(length)
                if len(raw) != length:
                    raise HrResultError('Incomplete request')
                args = json.loads(raw)
                if (not isinstance(args, dict)
                        or set(args) != {'date', 'receipts', 'hrReport'}):
                    raise HrResultError('Untrusted request fields')
                report = compare_research79_with_sanitized_hr(
                    args['receipts'], password, args['date'], args['hrReport'])
            except (HrResultError, ValueError, TypeError, KeyError):
                return response('400 Bad Request', {
                    'error': '署名済み発走前記録とHR参考払戻を安全に照合できません。'})
            return response('200 OK', report)
        if method == 'POST' and path == '/api/owner-research6-draft-verify':
            # Verify captured research tickets ONLY. No client-supplied signing,
            # source lookups, official results, purchase or ROI writes.
            if (settings.get('KEIBA_RENDER_PRIVATE_ONLY') != '1'
                    or settings.get('KEIBA_RENDER_PREVIEW_ONLY') == '1'
                    or settings.get('GITHUB_ACTIONS') == 'true'):
                return response('404 Not Found', {
                    'error': '本人専用サービスでのみ利用できます。'})
            if (environ.get('QUERY_STRING', '')
                    or environ.get('CONTENT_TYPE','').split(';')[0].strip().lower()
                    != 'application/json'):
                return response('400 Bad Request', {
                    'error': '79点研究下書きの署名形式が不正です。'})
            try:
                length = int(environ.get('CONTENT_LENGTH', '0'))
                if not 0 < length <= 250000:
                    raise DraftReceiptError('Unexpected verification size')
                raw = environ['wsgi.input'].read(length)
                if len(raw) != length:
                    raise DraftReceiptError('Incomplete verification payload')
                params = json.loads(raw)
                if (not isinstance(params, dict)
                        or set(params) != {'date', 'receipts'}):
                    raise DraftReceiptError('Untrusted verification fields')
                records = verify_research6_draft_receipts(
                    params['receipts'], password, params['date'])
            except (DraftReceiptError, ValueError, TypeError, KeyError):
                return response('400 Bad Request', {
                    'error': '79点研究下書きの署名を確認できませんでした。'})
            return response('200 OK', {
                'version': 'owner-research6-draft-verify-1',
                'serverSigned': True, 'recordCount': len(records),
                'researchOnly': True, 'privateOwnerOnly': True,
                'officialJraVerified': False,
                'independentJraScheduleVerified': False,
                'formalPredictionReady': False,
                'resultComparisonReady': False, 'bettingReady': False,
                'actualPurchase': False, 'autoPurchase': False,
            })
        if method == 'POST' and path == '/api/owner-five-core-verify':
            # Authenticated private route; NO JRDB fetch, outcome or purchase.
            if (settings.get('KEIBA_RENDER_PRIVATE_ONLY') != '1'
                    or settings.get('KEIBA_RENDER_PREVIEW_ONLY') == '1'
                    or settings.get('GITHUB_ACTIONS') == 'true'):
                return response('404 Not Found', {
                    'error': '本人専用サービスでのみ利用できます。'})
            if (environ.get('QUERY_STRING', '')
                    or environ.get('CONTENT_TYPE','').split(';')[0].strip().lower()
                    != 'application/json'):
                return response('400 Bad Request', {
                    'error': '85点研究記録の形式が不正です。'})
            try:
                size = int(environ.get('CONTENT_LENGTH', '0'))
                if not 0 < size <= 250000:
                    raise FiveCoreReceiptError('Unexpected verify size')
                data = environ['wsgi.input'].read(size)
                if len(data) != size:
                    raise FiveCoreReceiptError('Incomplete verify body')
                args = json.loads(data)
                if not isinstance(args, dict) or set(args) != {'date', 'receipts'}:
                    raise FiveCoreReceiptError('Untrusted verify fields')
                records = verify_five_core_receipts(
                    args['receipts'], password, args['date'])
            except (FiveCoreReceiptError, ValueError, TypeError, KeyError):
                return response('400 Bad Request', {
                    'error': '85点研究記録の署名を検証できませんでした。'})
            return response('200 OK', {
                'version': 'owner-five-core-verify-1',
                'serverSigned': True, 'recordCount': len(records),
                'researchOnly': True, 'privateOwnerOnly': True,
                'officialJraVerified': False,
                'independentJraScheduleVerified': False,
                'calibrationReady': False, 'resultComparisonReady': False,
                'bettingReady': False, 'autoPurchase': False,
                'actualPurchase': False,
            })
        if method == 'POST' and path == '/api/owner-three-core-verify':
            # Verify the server-stamped original research, never client
            # results or official status. Never read JRDB or modify tickets.
            if (settings.get('KEIBA_RENDER_PRIVATE_ONLY') != '1'
                    or settings.get('KEIBA_RENDER_PREVIEW_ONLY') == '1'
                    or settings.get('GITHUB_ACTIONS') == 'true'):
                return response('404 Not Found', {
                    'error': '本人専用サービスでのみ利用できます。'})
            if (environ.get('QUERY_STRING', '')
                    or environ.get('CONTENT_TYPE','').split(';')[0].strip().lower()
                    != 'application/json'):
                return response('400 Bad Request', {
                    'error': '研究記録の形式が不正です。'})
            try:
                size = int(environ.get('CONTENT_LENGTH', '0'))
                if not 0 < size <= 180000:
                    raise CoreReceiptError('Invalid body size')
                raw = environ['wsgi.input'].read(size)
                if len(raw) != size:
                    raise CoreReceiptError('Invalid body length')
                args = json.loads(raw)
                if not isinstance(args, dict) or set(args) != {'date', 'receipts'}:
                    raise CoreReceiptError('Invalid verify args')
                records = verify_three_core_receipts(
                    args['receipts'], password, args['date'])
            except (CoreReceiptError, ValueError, TypeError, KeyError):
                return response('400 Bad Request', {
                    'error': '固定済み研究記録の署名を検証できませんでした。'})
            return response('200 OK', {
                'version': 'owner-three-core-verify-1',
                'serverSigned': True, 'recordCount': len(records),
                'researchOnly': True, 'privateOwnerOnly': True,
                'officialJraVerified': False,
                'independentJraScheduleVerified': False,
                'calibrationReady': False, 'resultComparisonReady': False,
                'bettingReady': False, 'autoPurchase': False,
                'actualPurchase': False,
            })
        if method == 'POST' and path == '/api/owner-prestart-tse-review':
            from owner_factor_outcome_review import issue_factor_outcomes, REPORT as FACTOR_OUTCOME_REPORT
            from owner_draw_weight_study import issue_draw_outcomes, REPORT as DRAW_OUTCOME_REPORT
            from owner_body_weight_study import issue_body_outcomes, REPORT as BODY_OUTCOME_REPORT
            from owner_paddock_study import issue_paddock_outcomes, REPORT as PADDOCK_OUTCOME_REPORT
            from owner_pedigree_capture import issue_pedigree_outcomes, REPORT as PEDIGREE_OUTCOME_REPORT
            from owner_staff_capture import issue_staff_outcomes, REPORT as STAFF_OUTCOME_REPORT
            from owner_rotation_study import issue_rotation_outcomes, REPORT as ROTATION_OUTCOME_REPORT
            # Opt-in postrace comparison of existing server-signed 3連単.
            # No client result/payout/odds input; not independent JRA truth.
            if (settings.get('KEIBA_RENDER_PRIVATE_ONLY') != '1'
                    or settings.get('KEIBA_RENDER_PREVIEW_ONLY') == '1'
                    or settings.get('GITHUB_ACTIONS') == 'true'):
                return response('404 Not Found', {
                    'error': '本人専用サービスでのみ利用できます。'})
            if (settings.get('JRDB_PRIVATE_ENABLED') != '1'
                    or not all(settings.get(k) for k in (
                        'JRDB_API_KEY', 'JRDB_AUTH_KEY'))):
                return response('503 Service Unavailable', {
                    'error': 'JRDB暫定成績の取得設定を確認できません。'})
            if (environ.get('QUERY_STRING', '')
                    or environ.get('CONTENT_TYPE', '').split(';')[0].strip().lower()
                    != 'application/json'):
                return response('400 Bad Request', {
                    'error': '発走前固定記録の形式が不正です。'})
            try:
                size = int(environ.get('CONTENT_LENGTH', '0'))
                if not 0 < size <= 1080000:
                    raise ReceiptError('Unexpected review size')
                raw = environ['wsgi.input'].read(size)
                if len(raw) != size:
                    raise ReceiptError('Incomplete review input')
                args = json.loads(raw)
                if (not isinstance(args, dict) or not {'date','receipts'} <= set(args)
                        or not set(args) <= {'date','receipts','factorReceipts','drawReceipts','bodyReceipts','paddockReceipts','pedigreeReceipts','staffReceipts','rotationReceipts'}
                        or (not {'factorReceipts','drawReceipts','bodyReceipts','paddockReceipts','pedigreeReceipts','staffReceipts','rotationReceipts'} & set(args) and size > 70000)
                        or (not {'drawReceipts','bodyReceipts','paddockReceipts','pedigreeReceipts','staffReceipts','rotationReceipts'} & set(args) and size > 400000)
                        or (not {'bodyReceipts','paddockReceipts','pedigreeReceipts','staffReceipts','rotationReceipts'} & set(args) and size > 500000)
                        or (not {'paddockReceipts','pedigreeReceipts','staffReceipts','rotationReceipts'} & set(args) and size > 600000)
                        or (not {'pedigreeReceipts','staffReceipts','rotationReceipts'} & set(args) and size > 700000)
                        or (not {'staffReceipts','rotationReceipts'} & set(args) and size > 850000)
                        or ('rotationReceipts' not in args and size > 1000000)):
                    raise ReceiptError('Results cannot be supplied by client')
                selected = args['date']
                if archive_enabled(settings):
                    signing_secret = archive_signing_secret(settings)
                    try:
                        originals = verify_preview_receipts(
                            args['receipts'], signing_secret, selected)
                    except ReceiptError:
                        # Historical local records retain the old password key.
                        originals = verify_preview_receipts(
                            args['receipts'], password, selected)
                else:
                    originals = verify_preview_receipts(
                        args['receipts'], password, selected)
                if not originals:
                    raise ReceiptError('No verified signed tickets')
                stamp = datetime.fromisoformat(_now_in_jst())
                from keiba_100yen_review import _time
                # Optional factor study is isolated from the ordinary ticket
                # review; always reuse its one result read, never fetch separately.
                def attach_factor_outcomes(report, rows, read_count):
                    if 'factorReceipts' not in args:
                        return report
                    try:
                        factor_key = (archive_signing_secret(settings)
                                      if archive_enabled(settings) else password)
                        report['factorOutcomeReview'] = issue_factor_outcomes(
                            args['factorReceipts'], rows, factor_key,
                            selected.replace('-', ''), now=stamp,
                            source_read_count=read_count, course_context_receipts=args.get('drawReceipts'))
                    except (ValueError, TypeError, KeyError, ArithmeticError, ArchiveUnavailable):
                        report['factorOutcomeReview'] = {
                            'version':FACTOR_OUTCOME_REPORT, 'status':'unavailable',
                            'date':selected.replace('-', ''), 'additionalProviderReads':0,
                            'researchOnly':True, 'officialJraVerified':False,
                            'formalScoreReady':False, 'actualPurchase':False,
                        }
                    return report
                def attach_research_outcomes(report, rows, read_count):
                    report = attach_factor_outcomes(report, rows, read_count)
                    if 'bodyReceipts' in args:
                        try:
                            key = (archive_signing_secret(settings)
                                   if archive_enabled(settings) else password)
                            report['bodyStudyReview'] = issue_body_outcomes(
                                args['bodyReceipts'], rows, key, selected.replace('-', ''),
                                now=stamp, source_read_count=read_count)
                        except (ValueError, TypeError, KeyError, ArithmeticError, ArchiveUnavailable):
                            report['bodyStudyReview'] = {
                                'version':BODY_OUTCOME_REPORT, 'status':'unavailable',
                                'date':selected.replace('-', ''), 'additionalProviderReads':0,
                                'researchOnly':True, 'officialJraVerified':False,
                                'sourceTimestampVerified':False, 'formalScoreReady':False,
                                'actualPurchase':False,
                            }
                    if 'paddockReceipts' in args:
                        try:
                            key = (archive_signing_secret(settings)
                                   if archive_enabled(settings) else password)
                            report['paddockStudyReview'] = issue_paddock_outcomes(
                                args['paddockReceipts'], rows, key, selected.replace('-', ''),
                                now=stamp, source_read_count=read_count)
                        except (ValueError, TypeError, KeyError, ArithmeticError, ArchiveUnavailable):
                            report['paddockStudyReview'] = {
                                'version':PADDOCK_OUTCOME_REPORT, 'status':'unavailable',
                                'date':selected.replace('-', ''), 'additionalProviderReads':0,
                                'researchOnly':True, 'officialJraVerified':False,
                                'sourceTimestampVerified':False, 'formalScoreReady':False,
                                'actualPurchase':False,
                            }
                    if 'pedigreeReceipts' in args:
                        try:
                            key = (archive_signing_secret(settings)
                                   if archive_enabled(settings) else password)
                            observed = datetime.fromisoformat(_now_in_jst()) if read_count else stamp
                            report['pedigreeStudyReview'] = issue_pedigree_outcomes(
                                args['pedigreeReceipts'], rows, key, selected.replace('-', ''),
                                now=observed, source_read_count=read_count)
                        except (ValueError, TypeError, KeyError, ArithmeticError, ArchiveUnavailable):
                            report['pedigreeStudyReview'] = {
                                'version':PEDIGREE_OUTCOME_REPORT, 'status':'unavailable',
                                'date':selected.replace('-', ''), 'additionalProviderReads':0,
                                'researchOnly':True, 'officialJraVerified':False,
                                'lineageIdentityVerified':False, 'formalScoreReady':False,
                                'actualPurchase':False,
                            }
                    if 'staffReceipts' in args:
                        try:
                            key = (archive_signing_secret(settings)
                                   if archive_enabled(settings) else password)
                            observed = datetime.fromisoformat(_now_in_jst()) if read_count else stamp
                            report['staffStudyReview'] = issue_staff_outcomes(
                                args['staffReceipts'], rows, key, selected.replace('-', ''),
                                now=observed, source_read_count=read_count)
                        except (ValueError, TypeError, KeyError, ArithmeticError, ArchiveUnavailable):
                            report['staffStudyReview'] = {
                                'version':STAFF_OUTCOME_REPORT, 'status':'unavailable',
                                'date':selected.replace('-', ''), 'additionalProviderReads':0,
                                'researchOnly':True, 'officialJraVerified':False,
                                'staffIdentityOfficiallyVerified':False, 'formalScoreReady':False,
                                'actualPurchase':False,
                            }
                    if 'rotationReceipts' in args:
                        try:
                            key = (archive_signing_secret(settings)
                                   if archive_enabled(settings) else password)
                            observed = datetime.fromisoformat(_now_in_jst()) if read_count else stamp
                            report['rotationStudyReview'] = issue_rotation_outcomes(
                                args['rotationReceipts'], rows, key, selected.replace('-', ''),
                                now=observed, source_read_count=read_count)
                        except (ValueError, TypeError, KeyError, ArithmeticError, ArchiveUnavailable):
                            report['rotationStudyReview'] = {
                                'version':ROTATION_OUTCOME_REPORT, 'status':'unavailable',
                                'date':selected.replace('-', ''), 'additionalProviderReads':0,
                                'researchOnly':True, 'officialJraVerified':False,
                                'formalScoreReady':False, 'actualPurchase':False,
                            }
                    if 'drawReceipts' not in args:
                        return report
                    try:
                        key = (archive_signing_secret(settings)
                               if archive_enabled(settings) else password)
                        report['drawWeightReview'] = issue_draw_outcomes(
                            args['drawReceipts'], rows, key, selected.replace('-', ''),
                            now=stamp, source_read_count=read_count)
                    except (ValueError, TypeError, KeyError, ArithmeticError, ArchiveUnavailable):
                        report['drawWeightReview'] = {
                            'version':DRAW_OUTCOME_REPORT, 'status':'unavailable',
                            'date':selected.replace('-', ''), 'additionalProviderReads':0,
                            'researchOnly':True, 'officialJraVerified':False,
                            'formalScoreReady':False, 'actualPurchase':False,
                        }
                    return report
                if not any(stamp >= _time(p['scheduledOffAt']) for p in originals):
                    pending = compare_prestart_tickets(
                        originals, [], selected, now=stamp, source_read_count=0)
                    return response('200 OK', attach_research_outcomes(pending, [], 0))
            except (ValueError, TypeError, KeyError, ReceiptError,
                    ReviewInputError, ArchiveUnavailable):
                return response('400 Bad Request', {
                    'error': '発走前固定記録を検証できません。元の記録は変更しません。'})
            try:
                source = fetch_finished_race_results(selected.replace('-', ''))
                comparison = compare_prestart_tickets(
                    originals, source, selected, now=stamp)
            except (JRDBError, ProvisionalResultError, ValueError,
                    TypeError, KeyError, ReceiptError):
                return response('502 Bad Gateway', {
                    'error': 'JRDB暫定着順を安全に照合できません。元の記録は変更しません。'})
            return response('200 OK', attach_research_outcomes(comparison, source, 1))
        if method == 'POST' and path == '/api/owner-prestart-thj-review':
            # Provider /thj supplies 100-yen payoff observations, not JRA-
            # certified historical ROI. Explicit owner tap only: no timer,
            # archive mutation, public view or purchased-wager inference.
            if (settings.get('KEIBA_RENDER_PRIVATE_ONLY') != '1'
                    or settings.get('KEIBA_RENDER_PREVIEW_ONLY') == '1'
                    or settings.get('GITHUB_ACTIONS') == 'true'):
                return response('404 Not Found', {
                    'error': '本人専用サービスでのみ利用できます。'})
            if (settings.get('JRDB_PRIVATE_ENABLED') != '1'
                    or not all(settings.get(k) for k in
                               ('JRDB_API_KEY', 'JRDB_AUTH_KEY'))):
                return response('503 Service Unavailable', {
                    'error': 'JRDB払戻資料の本人専用接続が利用できません。'})
            if (environ.get('QUERY_STRING', '')
                    or environ.get('CONTENT_TYPE', '').split(';')[0].strip().lower()
                    != 'application/json'):
                return response('400 Bad Request', {
                    'error': '発走前記録の送信形式を確認できません。'})
            try:
                size = int(environ.get('CONTENT_LENGTH', '0'))
                if not 0 < size <= 70000:
                    raise ReceiptError('Unexpected payoff review size')
                raw = environ['wsgi.input'].read(size)
                if len(raw) != size:
                    raise ReceiptError('Incomplete payoff review')
                args = json.loads(raw)
                if not isinstance(args, dict) or set(args) != {'date', 'receipts'}:
                    raise ReceiptError('Cannot receive client payout claims')
                day = args['date']
                if archive_enabled(settings):
                    try:
                        verified = verify_preview_receipts(
                            args['receipts'], archive_signing_secret(settings), day)
                    except ReceiptError:
                        verified = verify_preview_receipts(
                            args['receipts'], password, day)
                else:
                    verified = verify_preview_receipts(args['receipts'], password, day)
                if not verified:
                    raise ReceiptError('No signed prestart receipts')
                current = datetime.fromisoformat(_now_in_jst())
                from keiba_100yen_review import _time
                has_finished = any(
                    current >= _time(snap['scheduledOffAt'])
                    for snap in verified)
                # Never bill the provider just to compare future-dated
                # forecasts. The response remains pending for every race.
                if not has_finished:
                    return response('200 OK', compare_verified_prestart_thj(
                        verified, [], day, now=current, provider_read_count=0))
            except (ValueError, TypeError, KeyError, ReceiptError,
                    ReviewInputError, ArchiveUnavailable, CoverageError):
                return response('400 Bad Request', {
                    'error': '署名付き発走前記録を安全に検証できません。'})
            try:
                payout_rows = fetch_finished_race_payoffs(day.replace('-', ''))
                comparison = compare_verified_prestart_thj(
                    verified, payout_rows, day, now=current)
            except (JRDBError, CoverageError, ValueError, TypeError, KeyError):
                return response('502 Bad Gateway', {
                    'error': 'JRDB払戻データの照合が完了しませんでした。記録は変更しません。'})
            return response('200 OK', comparison)
        if method == 'POST' and path == '/api/owner-workout-order-provider-check':
            # A separate opt-in result lookup, NEVER part of the prestart
            # forecast call. Verify every owner HMAC before any paid /tse read.
            # No results, predicted ranks, odds, or point values from browser.
            if (settings.get('KEIBA_RENDER_PRIVATE_ONLY') != '1'
                    or settings.get('KEIBA_RENDER_PREVIEW_ONLY') == '1'
                    or settings.get('GITHUB_ACTIONS') == 'true'):
                return response('404 Not Found', {
                    'error': '本人用サービスのみで利用できます。'})
            if (settings.get('JRDB_PRIVATE_ENABLED') != '1'
                    or not all(settings.get(k) for k in
                        ('JRDB_API_KEY', 'JRDB_AUTH_KEY'))):
                return response('503 Service Unavailable', {
                    'error': 'JRDB暫定結果の利用設定が未完了です。'})
            if (environ.get('QUERY_STRING', '')
                    or environ.get('CONTENT_TYPE', '').split(';')[0].strip().lower()
                    != 'application/json'):
                return response('400 Bad Request', {
                    'error': '調教順位の研究記録形式が不正です。'})
            try:
                size = int(environ.get('CONTENT_LENGTH', '0'))
                if not 0 < size <= 170000:
                    raise WorkoutLockError('Invalid request length')
                raw = environ['wsgi.input'].read(size)
                if len(raw) != size:
                    raise WorkoutLockError('Incomplete request')
                args = json.loads(raw)
                if not isinstance(args, dict) or set(args) != {'date', 'receipts'}:
                    raise WorkoutLockError('Only signed prestart receipts accepted')
                day = args['date']
                from owner_rebound_receipts import _timestamp
                secret = (archive_signing_secret(settings)
                          if archive_enabled(settings) else password)
                original = verify_workout_locks(args['receipts'], secret, day)
                stamp = datetime.fromisoformat(_now_in_jst())
                if not any(stamp >= _timestamp(x['scheduledOffAt']) for x in original):
                    pending = compare_workout_order_with_provider(
                        original, [], day, now=stamp, source_read_count=0)
                    pending['pairObservationReceipts'] = []
                    pending['pairObservationReceiptCount'] = 0
                    pending['crossBandObservationReceipts'] = []
                    pending['crossBandObservationReceiptCount'] = 0
                    return response('200 OK', pending)
            except (WorkoutLockError, ValueError, TypeError, KeyError, OverflowError):
                return response('400 Bad Request', {
                    'error': '発走前の署名付き調教順位を検証できません。'})
            try:
                source = fetch_finished_race_results(day)
                report = compare_workout_order_with_provider(
                    original, source, day, now=stamp)
                observations = issue_workout_pair_observations(
                    report, original, secret, now=stamp)
                cross_observations = issue_cross_band_observations(
                    report, original, secret, now=stamp)
                report['pairObservationReceipts'] = observations
                report['pairObservationReceiptCount'] = len(observations)
                report['crossBandObservationReceipts'] = cross_observations
                report['crossBandObservationReceiptCount'] = len(cross_observations)
            except (JRDBError, WorkoutLockError, ValueError, TypeError, KeyError):
                return response('502 Bad Gateway', {
                    'error': 'JRDB暫定結果との比較に失敗しました。発走前記録は無変更です。'})
            return response('200 OK', report)
        if method == 'POST' and path == '/api/owner-factor-contribution-archive-verify':
            # Anonymous day aggregate HMAC verification and cumulative study.
            # No provider access, no server storage, no result/payout output.
            if (settings.get('KEIBA_RENDER_PRIVATE_ONLY') != '1'
                    or settings.get('KEIBA_RENDER_PREVIEW_ONLY') == '1'
                    or settings.get('GITHUB_ACTIONS') == 'true'):
                return response('404 Not Found', {'error': '本人専用サービスでのみ利用できます。'})
            from owner_factor_outcome_review import verify_contribution_days
            try:
                if (environ.get('QUERY_STRING', '')
                        or environ.get('CONTENT_TYPE', '').split(';')[0].strip().lower()
                        != 'application/json'):
                    raise ValueError()
                size = int(environ.get('CONTENT_LENGTH', '0'))
                if not 0 < size <= 1000000:
                    raise ValueError()
                raw = environ['wsgi.input'].read(size)
                if len(raw) != size:
                    raise ValueError()
                args = json.loads(raw)
                if type(args) is not dict or set(args) != {'records'}:
                    raise ValueError()
                secret = archive_signing_secret(settings) if archive_enabled(settings) else password
                report = verify_contribution_days(args['records'], secret)
            except ArchiveUnavailable:
                return response('503 Service Unavailable', {'error': '研究署名の確認を保留します。'})
            except (ValueError, TypeError, KeyError, UnicodeDecodeError, RecursionError, OverflowError):
                return response('400 Bad Request', {'error': '研究集計の署名を確認できませんでした。'})
            return response('200 OK', report)
        if method == 'POST' and path == '/api/owner-factor-joint-archive-verify':
            # Anonymous day aggregate HMAC verification and cumulative study.
            # No provider access, no server storage, no result/payout output.
            if (settings.get('KEIBA_RENDER_PRIVATE_ONLY') != '1'
                    or settings.get('KEIBA_RENDER_PREVIEW_ONLY') == '1'
                    or settings.get('GITHUB_ACTIONS') == 'true'):
                return response('404 Not Found', {'error': '本人専用サービスでのみ利用できます。'})
            from owner_factor_outcome_review import verify_joint_days
            try:
                if (environ.get('QUERY_STRING', '')
                        or environ.get('CONTENT_TYPE', '').split(';')[0].strip().lower()
                        != 'application/json'):
                    raise ValueError()
                size = int(environ.get('CONTENT_LENGTH', '0'))
                if not 0 < size <= 1200000:
                    raise ValueError()
                raw = environ['wsgi.input'].read(size)
                if len(raw) != size:
                    raise ValueError()
                args = json.loads(raw)
                if type(args) is not dict or set(args) != {'records'}:
                    raise ValueError()
                secret = archive_signing_secret(settings) if archive_enabled(settings) else password
                report = verify_joint_days(args['records'], secret)
            except ArchiveUnavailable:
                return response('503 Service Unavailable', {'error': '研究署名の確認を保留します。'})
            except (ValueError, TypeError, KeyError, UnicodeDecodeError, RecursionError, OverflowError):
                return response('400 Bad Request', {'error': '研究集計の署名を確認できませんでした。'})
            return response('200 OK', report)
        if method == 'POST' and path == '/api/owner-factor-observation-verify':
            # Offline verification only; never calls any data provider or writes.
            if (settings.get('KEIBA_RENDER_PRIVATE_ONLY') != '1'
                    or settings.get('KEIBA_RENDER_PREVIEW_ONLY') == '1'
                    or settings.get('GITHUB_ACTIONS') == 'true'):
                return response('404 Not Found', {'error': '本人用の研究記録のみ確認できます。'})
            if (environ.get('QUERY_STRING','')
                    or environ.get('CONTENT_TYPE','').split(';')[0].strip().lower()
                    != 'application/json'):
                return response('400 Bad Request', {'error': '研究記録の検証形式が不正です。'})
            try:
                size = int(environ.get('CONTENT_LENGTH','0'))
                if not 0 < size <= 250000:
                    raise FactorCaptureError('Invalid input length')
                raw = environ['wsgi.input'].read(size)
                if len(raw) != size:
                    raise FactorCaptureError('Truncated input')
                request = json.loads(raw)
                if type(request) is not dict or set(request) != {'date','receipts'}:
                    raise FactorCaptureError('Invalid verifier fields')
                secret = (archive_signing_secret(settings)
                          if archive_enabled(settings) else password)
                verified = verify_factor_captures(
                    request['receipts'], secret, request['date'])
            except (FactorCaptureError, ValueError, TypeError, KeyError, OverflowError):
                return response('400 Bad Request', {'error': '研究採点の署名を検証できませんでした。'})
            return response('200 OK', {
                'version':'owner-factor-observation-verify-1',
                'date':request['date'],'verifiedRaceCount':len(verified),
                'verifiedRunnerCount':sum(s['runnerCount'] for s in verified),
                'serverSigned':True,'researchOnly':True,
                'privateOwnerOnly':True,'providerCalls':0,
                'officialJraVerified':False,'formalScoreReady':False,
                'actualPurchase':False,'changesExistingReceipts':False,
            })
        if method == 'POST' and path == '/api/owner-workout-cross-band-verify':
            # Server-only offline HMAC verification of *previous* postrace
            # cross-band observations. No provider requests or writes.
            if (settings.get('KEIBA_RENDER_PRIVATE_ONLY') != '1'
                    or settings.get('KEIBA_RENDER_PREVIEW_ONLY') == '1'
                    or settings.get('GITHUB_ACTIONS') == 'true'):
                return response('404 Not Found', {
                    'error': '本人用の調教研究記録のみ確認できます。'})
            if (environ.get('QUERY_STRING','')
                    or environ.get('CONTENT_TYPE','').split(';')[0].strip().lower()
                    != 'application/json'):
                return response('400 Bad Request', {
                    'error': '調教ランク間研究の検証形式が不正です。'})
            try:
                size = int(environ.get('CONTENT_LENGTH','0'))
                if not 0 < size <= 250000:
                    raise WorkoutLockError('Invalid cross-band verifier length')
                raw = environ['wsgi.input'].read(size)
                if len(raw) != size:
                    raise WorkoutLockError('Truncated research record')
                request = json.loads(raw)
                if not isinstance(request,dict) or set(request) != {
                        'date','prestartReceipts','receipts'}:
                    raise WorkoutLockError('Invalid cross-band verifier fields')
                secret = (archive_signing_secret(settings)
                          if archive_enabled(settings) else password)
                original = verify_workout_locks(
                    request['prestartReceipts'], secret, request['date'])
                verified = verify_cross_band_observations(
                    request['receipts'],original,secret,request['date'])
            except (WorkoutLockError, ValueError, TypeError, KeyError, OverflowError):
                return response('400 Bad Request', {
                    'error':'調教ランク間研究の署名を検証できませんでした。'})
            return response('200 OK', {
                'version':'owner-workout-cross-band-verify-1',
                'date':request['date'],'verifiedRaceCount':len(verified),
                'serverSigned':True,'researchOnly':True,
                'privateOwnerOnly':True,'providerCalls':0,
                'officialJraVerified':False,'calibrationReady':False,
                'formalTrainingScore30Ready':False,'bettingReady':False,
                'actualPurchase':False,'changesExistingReceipts':False,
            })
        if method == 'POST' and path == '/api/owner-workout-pair-verify':
            # Verify BOTH HMAC domains locally. No source lookups, logging,
            # score assignment, ticket edits, purchase, or server writes.
            if (settings.get('KEIBA_RENDER_PRIVATE_ONLY') != '1'
                    or settings.get('KEIBA_RENDER_PREVIEW_ONLY') == '1'
                    or settings.get('GITHUB_ACTIONS') == 'true'):
                return response('404 Not Found', {
                    'error': '本人専用サービスのみ利用できます。'})
            if (environ.get('QUERY_STRING', '')
                    or environ.get('CONTENT_TYPE', '').split(';')[0].strip().lower()
                    != 'application/json'):
                return response('400 Bad Request', {
                    'error': '調教研究記録の検証形式が不正です。'})
            try:
                size = int(environ.get('CONTENT_LENGTH', '0'))
                if not 0 < size <= 250000:
                    raise WorkoutLockError('Invalid verifier body length')
                raw = environ['wsgi.input'].read(size)
                if len(raw) != size:
                    raise WorkoutLockError('Verifier request truncated')
                data = json.loads(raw)
                if (not isinstance(data, dict)
                        or set(data) != {'date', 'prestartReceipts', 'receipts'}):
                    raise WorkoutLockError('Only stored signed research allowed')
                secret = (archive_signing_secret(settings)
                          if archive_enabled(settings) else password)
                original = verify_workout_locks(
                    data['prestartReceipts'], secret, data['date'])
                checked = verify_workout_pair_observations(
                    data['receipts'], original, secret, data['date'])
            except (WorkoutLockError, ValueError, TypeError, KeyError, OverflowError):
                return response('400 Bad Request', {
                    'error': '保存済み調教研究の署名・照合を確認できません。'})
            return response('200 OK', {
                'version': 'owner-workout-pair-verify-1',
                'date': data['date'], 'verifiedRaceCount': len(checked),
                'serverSigned': True, 'researchOnly': True,
                'privateOwnerOnly': True, 'providerCalls': 0,
                'officialJraVerified': False, 'calibrationReady': False,
                'formalPredictionReady': False, 'bettingReady': False,
                'changesExistingReceipts': False,
            })
        if method == 'POST' and path == '/api/owner-five-core-provider-check':
            # Only after authenticated HMAC verification. Single opt-in
            # JRDB /tse read; never official JRA validation or ROI.
            if (settings.get('KEIBA_RENDER_PRIVATE_ONLY') != '1'
                    or settings.get('KEIBA_RENDER_PREVIEW_ONLY') == '1'
                    or settings.get('GITHUB_ACTIONS') == 'true'):
                return response('404 Not Found', {
                    'error': '本人専用サービスでのみ利用できます。'})
            if (settings.get('JRDB_PRIVATE_ENABLED') != '1'
                    or not all(settings.get(k) for k in (
                        'JRDB_API_KEY', 'JRDB_AUTH_KEY'))):
                return response('503 Service Unavailable', {
                    'error': 'JRDB成績の取得設定を確認できません。'})
            if (environ.get('QUERY_STRING', '')
                    or environ.get('CONTENT_TYPE', '').split(';')[0].strip().lower()
                    != 'application/json'):
                return response('400 Bad Request', {
                    'error': '85点研究照合の形式が不正です。'})
            try:
                size = int(environ.get('CONTENT_LENGTH', '0'))
                if not 0 < size <= 250000:
                    raise FiveCoreReceiptError('Invalid 85-point comparison body size')
                raw = environ['wsgi.input'].read(size)
                if len(raw) != size:
                    raise FiveCoreReceiptError('Incomplete comparison request')
                args = json.loads(raw)
                if not isinstance(args, dict) or set(args) != {'date', 'receipts'}:
                    raise FiveCoreReceiptError('Client outcome injection rejected')
                day = args['date']
                originals = verify_five_core_receipts(
                    args['receipts'], password, day)
                if not originals:
                    raise FiveCoreReceiptError('No sealed 85-point observations')
                stamp = datetime.fromisoformat(_now_in_jst())
                from owner_rebound_receipts import _timestamp
                if not any(stamp >= _timestamp(r['scheduledOffAt'])
                           for r in originals):
                    return response('200 OK',
                        compare_five_core_provider_results(
                            originals, [], day, now=stamp, source_read_count=0))
            except (FiveCoreReceiptError, ValueError, TypeError, KeyError):
                return response('400 Bad Request', {
                    'error': '発走前85点研究記録を検証できません。保存済み記録は変更しません。'})
            try:
                rows = fetch_finished_race_results(day)
                review = compare_five_core_provider_results(
                    originals, rows, day, now=stamp)
            except (JRDBError, FiveCoreReceiptError,
                    ValueError, TypeError, KeyError):
                return response('502 Bad Gateway', {
                    'error': 'JRDB暫定結果と85点研究記録を安全に照合できませんでした。'})
            return response('200 OK', review)
        if method == 'POST' and path == '/api/owner-three-core-provider-check':
            # Postrace JRDB observations are NOT official JRA results and
            # can never update HMAC study receipts, tickets or ROI.
            # Exactly one voluntary /tse call, only after a sealed race off.
            if (settings.get('KEIBA_RENDER_PRIVATE_ONLY') != '1'
                    or settings.get('KEIBA_RENDER_PREVIEW_ONLY') == '1'
                    or settings.get('GITHUB_ACTIONS') == 'true'):
                return response('404 Not Found', {
                    'error': '本人専用サービスでのみ利用できます。'})
            if (settings.get('JRDB_PRIVATE_ENABLED') != '1'
                    or not all(settings.get(k) for k in (
                        'JRDB_API_KEY', 'JRDB_AUTH_KEY'))):
                return response('503 Service Unavailable', {
                    'error': 'JRDB成績の取得設定を確認できません。'})
            if (environ.get('QUERY_STRING', '')
                    or environ.get('CONTENT_TYPE','').split(';')[0].strip().lower()
                    != 'application/json'):
                return response('400 Bad Request', {
                    'error': '研究記録の入力形式が不正です。'})
            try:
                size = int(environ.get('CONTENT_LENGTH', '0'))
                if not 0 < size <= 180000:
                    raise CoreReceiptError('Invalid core compare size')
                raw = environ['wsgi.input'].read(size)
                if len(raw) != size:
                    raise CoreReceiptError('Incomplete core compare body')
                args = json.loads(raw)
                if not isinstance(args, dict) or set(args) != {'date', 'receipts'}:
                    raise CoreReceiptError('Only sealed research input accepted')
                day = args['date']
                originals = verify_three_core_receipts(
                    args['receipts'], password, day)
                if not originals:
                    raise CoreReceiptError('No saved research snapshots')
                stamp = datetime.fromisoformat(_now_in_jst())
                from owner_rebound_receipts import _timestamp
                if not any(stamp >= _timestamp(p['scheduledOffAt'])
                           for p in originals):
                    return response('200 OK',
                        compare_three_core_provider_results(
                            originals, [], day, now=stamp,
                            source_read_count=0))
            except (CoreReceiptError, ValueError, TypeError, KeyError):
                return response('400 Bad Request', {
                    'error': '発走前の70点研究記録を検証できませんでした。'})
            try:
                rows = fetch_finished_race_results(day)
                observed = compare_three_core_provider_results(
                    originals, rows, day, now=stamp)
            except (JRDBError, CoreReceiptError, ValueError, TypeError, KeyError):
                return response('502 Bad Gateway', {
                    'error': 'JRDB暫定成績の取得・照合に失敗しました。固定研究値は変更していません。'})
            return response('200 OK', observed)
        if method == 'POST' and path == '/api/owner-rebound-provider-check':
            # Explicit owner request: one JRDB /tse call only, after a
            # signed research watch exists. Provider result is NOT independent
            # official JRA truth. No user-supplied "result" or winners.
            if (settings.get('KEIBA_RENDER_PRIVATE_ONLY') != '1'
                    or settings.get('KEIBA_RENDER_PREVIEW_ONLY') == '1'
                    or settings.get('GITHUB_ACTIONS') == 'true'):
                return response('404 Not Found', {
                    'error':'本人専用サービスでのみ利用できます。'})
            if (settings.get('JRDB_PRIVATE_ENABLED') != '1'
                    or not all(settings.get(k) for k in (
                        'JRDB_API_KEY','JRDB_AUTH_KEY'))):
                return response('503 Service Unavailable', {
                    'error':'JRDBの成績取得設定を確認できません。'})
            if (environ.get('QUERY_STRING','')
                    or environ.get('CONTENT_TYPE','').split(';')[0].strip().lower()
                    != 'application/json'):
                return response('400 Bad Request', {'error':'照合の入力形式が不正です。'})
            try:
                size=int(environ.get('CONTENT_LENGTH','0'))
                if not 0<size<=70000:raise WatchReceiptError('Invalid body size')
                raw=environ['wsgi.input'].read(size)
                if len(raw)!=size:raise WatchReceiptError('Invalid body')
                args=json.loads(raw)
                if not isinstance(args,dict) or set(args)!={'date','receipts'}:
                    raise WatchReceiptError('Unexpected source fields')
                day=args['date']
                originals=verify_rebound_watch_receipts(
                    args['receipts'],password,day)
                if not originals:raise WatchReceiptError('No prestart watches')
                stamp=datetime.fromisoformat(_now_in_jst())
                # An unstarted watch can never cause an early provider read.
                from owner_rebound_receipts import _timestamp
                if not any(stamp >= _timestamp(r['scheduledOffAt'])
                           for r in originals):
                    return response('200 OK',
                        summarize_provider_watch_results(
                            originals,[],day,now=stamp,
                            source_read_count=0))
            except (ValueError,TypeError,KeyError,WatchReceiptError):
                return response('400 Bad Request',{
                    'error':'発走前の署名付き候補を検証できません。'})
            try:
                source=fetch_finished_race_results(day)
                preview=summarize_provider_watch_results(
                    originals,source,day,now=stamp)
            except (JRDBError,WatchReceiptError,ValueError,TypeError,KeyError):
                return response('502 Bad Gateway',{
                    'error':'JRDB成績の取得または照合に失敗。候補記録は変更していません。'})
            return response('200 OK',preview)
        if method == 'POST' and path == '/api/owner-rebound-verify':
            # The client may submit signed watch receipts, NEVER race
            # outcomes or an officialVerified flag. Until a trusted JRA
            # results adapter exists, all result comparisons remain pending.
            if (settings.get('KEIBA_RENDER_PRIVATE_ONLY') != '1'
                    or settings.get('KEIBA_RENDER_PREVIEW_ONLY') == '1'
                    or settings.get('GITHUB_ACTIONS') == 'true'):
                return response('404 Not Found', {'error': '本人専用サービスでのみ利用できます。'})
            if (environ.get('QUERY_STRING', '')
                    or environ.get('CONTENT_TYPE','').split(';')[0].strip().lower()
                    != 'application/json'):
                return response('400 Bad Request', {'error':'記録の形式が不正です。'})
            try:
                size=int(environ.get('CONTENT_LENGTH','0'))
                if not 0 < size <= 70000:raise WatchReceiptError('Invalid body size')
                raw=environ['wsgi.input'].read(size)
                if len(raw)!=size:raise WatchReceiptError('Invalid body length')
                args=json.loads(raw)
                if not isinstance(args,dict) or set(args)!={'date','receipts'}:
                    raise WatchReceiptError('Invalid request')
                date=args['date']
                originals=verify_rebound_watch_receipts(
                    args['receipts'],password,date)
                report=compare_watched_winners(originals,[])
            except (WatchReceiptError,ValueError,TypeError,KeyError):
                return response('400 Bad Request', {
                    'error':'巻き返し候補の署名付き記録を照合できませんでした。'})
            return response('200 OK', {
                'available':bool(originals),'serverSigned':True,
                'jraScheduleVerified':False,
                'officialFeedConnected':False,
                'review':report
            })
        if method == 'POST' and path == '/api/research':
            if environ.get('CONTENT_TYPE', '').split(';')[0].strip().lower() != 'application/json':
                return response('415 Unsupported Media Type', {'error': 'JSON形式が必要です。'})
            try:
                length = int(environ.get('CONTENT_LENGTH', '0'))
            except ValueError:
                length = -1
            if length <= 0 or length > MAX_BODY:
                return response('413 Content Too Large', {'error': '入力サイズが範囲外です。'})
            try:
                raw = environ['wsgi.input'].read(length)
                if len(raw) != length:
                    raise ValueError()
                race = json.loads(raw)
                # This sandbox must not accept JRDB or real provider records
                # disguised with the ordinary "test" flag.
                if not isinstance(race, dict) or race.get('recordType') != 'test':
                    raise ValueError()
                for horse in race.get('horses', []):
                    if not isinstance(horse, dict):
                        raise ValueError()
                    assessments = horse.get('assessments') or {}
                    if not isinstance(assessments, dict):
                        raise ValueError()
                    for assessment in assessments.values():
                        if not isinstance(assessment, dict):
                            raise ValueError()
                        sources = assessment.get('evidence', [])
                        if not isinstance(sources, list):
                            raise ValueError()
                        for evidence in sources:
                            if not isinstance(evidence, dict) or evidence.get('sourceId') != 'synthetic':
                                raise ValueError()
                plan = plan_race(race)
            except (ValueError, TypeError, KeyError):
                return response('400 Bad Request', {'error': '架空検証用の入力形式・根拠・時刻を確認してください。'})
            return response('200 OK', plan)
        return response('404 Not Found', {'error': '対象がありません。'})

    return app


if __name__ == '__main__':
    from wsgiref.simple_server import make_server, WSGIRequestHandler

    class QuietHandler(WSGIRequestHandler):
        def log_message(self, format, *args):
            pass

    # Local development only. A production HTTPS WSGI host is not configured here.
    with make_server('127.0.0.1', 8765, create_app(), handler_class=QuietHandler) as server:
        server.serve_forever()
