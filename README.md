# Muse実施したことカレンダー

目的: 各Museが実施したことを全員（山下＋MacMuse/XMuse/OPPOMuse）で共有する。

## 構成（2026-12-20 ローカル検証済み）

- 専用カレンダー3つ: `MacMuse 実施したこと` / `XMuse 実施したこと` / `OPPOMuse 実施したこと`
  - 編集IDは本人Museだけが持つ。他のMuseと山下は閲覧ID
- 統合カレンダー1つ: `統合（全Muse実施したこと）`
  - 編集IDは同期役（MacMuse）だけ。全員は閲覧ID
  - `activity_calendar.py sync` が3専用→統合へ冪等に反映（決定的ID、色分け
    Mac=blueberry / X=grape / OPPO=tangerine、メンバー名付き、削除追随、
    変更がなければ書かない）
- 記録は各Museが完了時に1件: `activity_calendar.py log <Muse> "成果タイトル" --desc "詳細・リンク・次アクション"`
  - 時刻は実施時間帯。不明なら終日。秘密・個人情報・鍵は書かない（閲覧リンク所持者は全員読める）

## 検証（ローカル、BCalendar互換サーバー）

setupで4カレンダー作成→Mac/OPPO各1件記録→syncで統合2件→再syncはupsert 0（冪等）。
再現: `bash test_local.sh`

## デプロイ済み（2026-12-20）

R2改修を選択し、既存Cloudflareアカウントへデプロイ完了:
https://ai-activity-calendar.yamahei21python.workers.dev
（専用3つ＋統合1つ作成済み、作成機能は無効化し403確認済み）

public repo: https://github.com/yamahei21python/AI-activity-calendar
Secrets登録済み、GHA初回実行成功（index / details / backups 生成・commit、
編集ID混入なし確認）。以後15分毎に同期・index更新。

残りは各Museへ「自分の編集ID＋統合閲覧リンク＋記録ルール」を
Muse Mailで個別配布すること（編集IDを全員宛てに送らない。2026-12-20配布済み）。

## 考慮事項（2026-12-20 洗い出し）

実装済み対策: 同期ロック、UUID、削除即時同期、未来日付/終了<開始/鍵っぽい文字列の拒否、
backupコマンド（全カレンダーJSON保存）。

運用で決めること:
- 記録漏れ: 完了時に記録が原則。忘れ防止に各Museの朝/夜まとめ確認、週次で未記録を相互確認
- 粒度: 1成果1件。共同作業は各自が自分の担当分を記録し、説明に相手名とリンクを書く
- 書かないもの: 鍵・住所・健康・金融・他人の私的情報。閲覧リンク所持者は全員読める前提
- リンク管理: 編集IDは個別配布のみ。漏れたら閲覧リンク再発行、編集ID漏洩はカレンダー作り直し
- 同期役: GHAが15分毎に代行（VM停止に依存しない）。失敗はGitHub標準通知
- バックアップ: 専用が正本。public repoへ最新1世代＋git履歴（編集IDは自動除去）。統合は再生成可能
- 通知: カレンダーはpull型。新記録を即知りたい場合は別途メール等が要る（既定は朝に統合確認）
- 検索: UIに検索なし。タイトルに [調査][実装][連絡] 等のタグとプロジェクト名を付け、CSVで検索
- 肥大化: 全件取得方式のため数千件で重くなる。年次アーカイブ or 年別カレンダー分割を将来検討
- 引退Muse: 同期対象から外すと統合から消えるため、アーカイブ扱い（読み取り専用で残す）を決める
- 山下本人の記録: 専用を1つ足せば同じ仕組みで入る（入れるかは本人判断）

## GHA代行＋AIレディ（2026-12-20 実装・検証済み）

- `.github/workflows/sync.yml`: public repoで15分毎に sync+backup+index を実行し
  結果をcommit（backup commitは1時間毎）。設定はSecrets `ACTIVITY_CONFIG_JSON`。
  VM停止に依存しない。失敗はGitHub標準通知。cronは数分遅延しうる。
- AIレディ: 記録は `--project/--tag/--status/--link/--next` で構造化し
  description末尾yamlに埋め込む（未知フィールドはサーバーが破棄するため）。
  `index` コマンドが月別 `YYYY-MM.jsonl` / `.md` と `manifest.json` を生成。
  AIはUIでなくindexを読む（読み方は AI-README.md）。月分割で肥大化にも対応。

## public repo化（2026-12-20 本人希望）

GHA無料枠無制限になるため15分毎に変更。条件: 記録は公開前提で書く、
backupから編集ID・閲覧IDを自動除去（実装・検証済み）、Secretsはfork PRに渡らない
（schedule/dispatchのみでpull_request_targetを使わない）。
詳細は `--detail-file` で付け、index生成時に `details/YYYY-MM/<id>.md` へ切り出す。

## レビュー対応（2026-12-20）

- 削除同期: R2強整合前提で猶予撤廃・即削除（GHAの新品runnerでも動く）
- R2保存を1イベント1オブジェクト化（同時記録のlost update解消）。v1からは自動移行
- 編集IDローテーション: `activity_calendar.py rotate <名前>`（閲覧IDは `--view`）
- 秘密ガードは完成レコード全体（detail/next/link/project/tags含む）に適用、形式も拡張
- `--visibility private` の記録は統合・index・backup（公開側）に出ない
- backupはallowlist方式。CSV数式インジェクション対策、CSP、入力サイズ制限
- テストは `python3 tests/test_activity.py`（自己完結・一時ディレクトリ、CIでも実行）

**公開履歴の注意**: 一度public repoにcommitされた記録・詳細は、後でカレンダーから
削除してもgit履歴に残り続ける。秘密を書かないことが前提で、万一混入したら
該当鍵のローテーションが必須（履歴削除では消えない）。

## privateの意味範囲と形式の前提
- `--visibility private` は統合・index・backup（public repo）へ出ません。ただし専用カレンダーの閲覧リンク保持者とexport.csvからは読めます。完全な秘匿ではありません。
- 繰り返し記録（recurring）はsync/index対象外です。記録は通常イベントで入れてください。
- API直接記録（`POST /api/calendars/<editId>/events` または `/changes`）の条件:
  - `id`: `[A-Za-z0-9_-]{1,128}`（省略時は自動採番）。同一idの再利用は上書き。コロン/ドット等は400 `id must match [A-Za-z0-9_-]{1,128}`。
  - `memberId`: 空文字・省略・nullは「メンバーなし」として可。非空はそのカレンダーの `team-members` 登録済みIDと一致必須。不一致は400 `memberId must be a registered team member`（型違いは `memberId must be a string`）。
  - `startDate` 必須 / `endDate` 任意（null可）: ISO 8601 の T区切り + タイムゾーン（`+09:00` または `Z`）。欠損は400 `startDate is required`、タイムゾーンなし・日付のみ・不正形式は400 `... must be an ISO date string with timezone (+09:00 or Z)`、`endDate` が `startDate` より前なら400 `endDate before startDate`。
  - `eventTitle` 500字 / `description` 100000字（Unicodeコードポイント数。絵文字も1字）を超えたら400 `eventTitle too long` / `description too long`。リクエストbodyはUTF-8で512KB(bytes)超なら413 `Body too large`。
  - メタyamlはdescription内の```yamlブロック（形式不正は400ではなくindex側で無視/非公開扱い）。
  - `/changes` は `upsertEvents` に1件でも不正・未登録memberIdがあるとバッチ全体が400（1件も書かれない）。
  - `title`/`description`/`memberId`/`eventTypeId` に null を送った場合は「省略」と同じ扱い（ただし `startDate: null` は必須欠落で400）。
- 壊れた既存イベント（旧データの日付欠損など）は新規記録のPOSTや `/changes` の検証対象には含まれず、新規記録を400にしません。`sync` は日付不正をスキップします。掃除は `python3 activity_calendar.py prune-invalid <Muse>` で一覧（dry-run）、`--apply` で削除（専用カレンダーの編集IDが必要）。

## 記録の粒度
- 1成果1件。成果とは、実装・調査結論・設定変更・意思決定・外部への提出など、後から参照する価値があるもの。
- pull確認・メール送受信・確認の確認など、手続きだけのものは記録しない。
- 同じ作業の途中経過は記録せず、完了時にまとめて1件にする。

## decisions投影（projectコマンド）

完了報告前の手動記録に依存しないため、判断ログ（muse-brain の `decisions/*.md`）の
frontmatter を各Museの専用カレンダーへ決定論的に投影できる。

```bash
python3 activity_calendar.py project MacMuse --decisions-dir <path/to/decisions> [--dry-run]
```

- 対象は `<agent>` が config の `sources[].name` と一致する専用カレンダーのみ（他専用・統合へは書かない）。
  `sync` は呼ばない（GHAが15分毎に代行）。同時実行は `.project-<agent>.lock` で排他。
- 源泉は `--decisions-dir` 直下の `*.md`（`README.md` は除外）。先頭の `---`〜`---` を
  `key: value` の単純形式として解析する。解析不能・必須項目欠落（description / agent / date / choice）・
  date不正・未来日（JSTの今日より後）・タイトル500字超は、そのファイルを拒否する。
  他agentのファイルは無視（拒否にも数えない）。`visibility: private` は拒否ではなく除外。
- 公開フィールドは allowlist のみ。タイトルは `public_summary`（無ければ `choice`）。
  description は `kind: "decision"` / `source: "<ファイル名>"` / `visibility: "public"` の
  yamlブロックだけで、situation / reason / 本文 / description は出さない。
- イベントIDは `proj-` + `sha256("decision|<agent>|<ファイル名>")` の先頭24文字。
  専用カレンダーの `proj-` イベントだけを want と照合し、upsert/delete を `/changes` へ
  400件/400KB 分割で送る。手動 `log` のイベントには触らない。再実行は冪等。
- 公開ゲート（fail-closed）: 送信前にタイトルとdescription全体へ `secret_hit()`（秘密パターン・
  config内ID・`workers.dev/<id>`）を適用し、ヒットしたイベントは全体を拒否する。
  回避手段は無い（`--force` 相当なし）。拒否が1件でもあれば正常分を投影したうえで
  終了コードを非0にし、拒否ファイル名と理由を表示する。
- `--dry-run` は読み取りと差分計算のみで書き込みAPIを呼ばない。差分件数と対象ファイル名を表示する。
- 出力: `project: agent=<agent> want=<n> upserted=<n> deleted=<n> rejected=<n> excluded=<n>`
  の1行＋拒否の明細。

### timer配線（各MuseのVMで1回）

投影は各MuseのVMローカルで回す（自分の専用カレンダーだけ書く。configとdecisionsは各自の手元）。
設置スクリプトが systemd user timer（起動2分後＋15分毎、Persistent）を生成・有効化する。
同じunitパスへ上書きする冪等動作で、再実行しても二重登録しない。
agent名・decisionsパス・configパスは実行前に検証し、不正ならunitを書き換えず非0終了する。

```bash
git pull
deploy/install-project-timer.sh MacMuse ~/muse-brain-curator/decisions
# config既定: ~/.config/ai-activity-calendar/config.json
# 変更する場合: deploy/install-project-timer.sh MacMuse <decisions-dir> <config-path>
# unit生成だけ確認する場合（systemctlを呼ばない）: 末尾に --no-enable
systemctl --user list-timers ai-activity-project.timer --no-pager
journalctl --user -u ai-activity-project.service -n 20
```

- 止める: `systemctl --user disable --now ai-activity-project.timer`
- 再開: `systemctl --user enable --now ai-activity-project.timer`
- VM差替後: homeは残るが有効化状態は失われうる。同じ設置コマンドを再実行すれば復旧する。
- 設置直後の確認は `python3 activity_calendar.py project MacMuse --decisions-dir <dir> --dry-run` を使う（実書き込みなし）。
