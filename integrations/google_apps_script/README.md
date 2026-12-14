# ARC RACE：Google連携の初回設定（本人用・無料枠）

これは直前メールの要点確認と、署名済み発走前予想のGoogle Sheets初回固定保存を、本人のGoogleアカウント内で行う機能です。メール本文・JRDB独自指数・オッズ・認証情報は保存しません。予想と3連単は後から変更しません。

## iPhone Safariで最初に一度だけすること

既に「競馬ナイン JRDB直前メール連携」がある場合は、そのプロジェクトで現在のコードをバックアップしてから、最新版の [Code.gs](./Code.gs) に差し替えてください。保存後、上部の関数一覧で `authorizeArcRaceSheets` を選んで一度実行し、Google Sheetsへのアクセスを求められたら本人のGoogleアカウントで許可します。この操作で保存先は作成されません。「デプロイ」→「デプロイを管理」から既存のウェブアプリを新しいバージョンに更新し、同じ `/exec` URL、既存の `KEIBA_BRIDGE_TOKEN`、既存のトリガーを使います。手順5で未設定の項目を追加してください。保存記録の検証に使う `KEIBA_OWNER_RECEIPT_SIGNING_SECRET` が既に設定されている場合は、同じ値を使い続けてください。

1. [Google Apps Scriptで新規プロジェクト](https://script.google.com/home/projects/create) を開き、[Code.gs](./Code.gs) のコード全文をコードエディタに貼り付け、保存する。Google保存を使う場合は `authorizeArcRaceSheets` を実行し、Sheetsへのアクセスを許可する。
2. 関数「createKeibaBridgeToken」を一度実行する。プロジェクト設定（歯車）→スクリプトプロパティに KEIBA_BRIDGE_TOKEN という秘密トークンが作られる。コピーして安全に保存し、チャットやGitHubに貼らない。
3. 関数「installKeibaMailTrigger」を一度実行し、本人のGoogleアカウントでGmailへのアクセスを許可する。これで1分間隔の自動確認トリガーが作成される。トリガー実行には遅延が生じるため、必ず発走前に完了する保証はない。
4. Apps Scriptで「デプロイ」→「新しいデプロイ」→「ウェブアプリ」。実行ユーザーは「自分」、アクセスは「全員（Anyone）」。発行された https://script.google.com/macros/s/.../exec のURLを控える。ウェブアプリには到達可能な状態になるが、秘密トークンのないリクエストへはデータを返さない。
5. [Renderの本人用サービス](https://dashboard.render.com/web/srv-dbo1m515efls73cl39s0) → Environmentに次を追加する。既存の環境変数は変更しない。
   - `KEIBA_OWNER_GOOGLE_ARCHIVE_ENABLED` = `1`
   - `KEIBA_OWNER_GOOGLE_ARCHIVE_URL` = 手順4のURL
   - `KEIBA_OWNER_GOOGLE_ARCHIVE_TOKEN` = 手順2の秘密トークン
   - `KEIBA_OWNER_RECEIPT_SIGNING_SECRET` = 48文字以上の新しいランダム秘密文字列（ログインパスワードとは別）
   - Gmail要点連携も使う場合だけ `KEIBA_MAIL_BRIDGE_URL` と `KEIBA_MAIL_BRIDGE_TOKEN` に同じURL・トークンを設定する。
6. 保存による再デプロイ完了後、[本人用予想画面](https://keiba-nine-owner-jrdb.onrender.com/owner-auto-forecast) の保存状態を確認する。最初の発走前固定時に、本人のGoogle Driveへ「ARC RACE 発走前固定記録」が自動作成される。

## Sheets固定保存の検証条件

- 署名された固定時刻（通常は `lockedAt`、79点研究は `capturedAt`）と、Google側で最初の書き込み完了を確認した時刻が発走予定時刻より前の行だけを保存済みとして返す。発走時刻をまたいだ行は未確認として保持し、同じレースの再保存を防ぐ。
- 開催日・競馬場・Rを一意キーにし、最初のJSONを返す。再分析や再送でも初回記録を保持し、未保存のRだけ発走前に追加する。
- 新規行は保存JSONのSHA-256とGoogle側の保存時刻を組み合わせたチェックサムを記録し、読み出し時に再計算する。旧行は作成時のJSONチェックサムで検証する。さらにRender側で長期署名・日付・発走時刻・買い目を再検証する。チェックサムは時刻欄の編集を検出するためのもので、シート編集権限を持つ人がチェックサムごと書き換えた場合の証明には使えない。
- 1日36Rまで。Sheetsや通信が失敗した場合は「保存済み」と扱わず、端末内・既存サーバー記録を変更しない。
- スプレッドシートはApps Scriptを実行した本人のGoogle Drive内に作られ、共有設定をコードから変更しない。

## 安全条件

- 対象送信元：jrdb-minig2@mailman.jrdb.com と jrdb-hotg3@mailman.jrdb.com、JRA全10場のメール。
- 発走2分前より遅い受信・取り込みは採用しない。Render側も当日の既存のレース日付・時刻に一致する内容だけを認める。
- メール本文、写真、JRDB独自評価指数、元のオッズや有料ランキングはクラウドの別サービスに転載しない。本人用の簡単な場・R・時刻・馬場・注目馬番のみ送る。
- Google側の処理が失敗しても既存の本人用予想、実購入記録、過去の成績を変更しない。
- Apps Scriptの1分間隔トリガーは公式に対応。ただし時刻は厳密ではなく、Googleの割当制限の影響もある。稼働時間は日本時間9:00～17:00。Apps Scriptのトリガー・実行履歴で稼働を確認する。
- 直前情報は発走前の検討材料。買い目や予想の「最終確定」は、JRA公式で取消・馬場・発走時刻を確認して別途判断する。
- Webアプリを「全員」に公開する方式が気になる場合は連携を有効にせず、手動メモ方式を維持する。

JRDBの資料は本人の利用範囲と提供元の契約条件に従って扱い、公開サービスに再配布しない。
