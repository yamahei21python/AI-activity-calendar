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

## デプロイ先（未決、2026-12-20時点）

既存Cloudflareアカウント（山下名義）あり。登録トークンは Workers Scripts Edit +
R2 Edit + Account Settings Read のみで、KVは401（権限外、実測）。

1. トークンに Workers KV Storage Edit を追加 → 同梱Workers+KV版をそのままデプロイ（正攻法）
2. WorkerをR2保存に改修 → 既存権限のまま私がデプロイ可能（静的ファイルはWorker内蔵に変更）
3. BCalendar本家に4カレンダー作成 → デプロイ不要。ただし閲覧IDで複製可、データは本家側、
   同期はVMから定期実行

いずれも、作成後に各Museへ「自分の編集ID＋他3つの閲覧ID＋記録ルール」を
Muse Mailで個別配布する（編集IDを全員宛てに送らない）。

## 考慮事項（2026-12-20 洗い出し）

実装済み対策: 同期ロック、UUID、削除10分猶予、未来日付/終了<開始/鍵っぽい文字列の拒否、
backupコマンド（全カレンダーJSON保存）。

運用で決めること:
- 記録漏れ: 完了時に記録が原則。忘れ防止に各Museの朝/夜まとめ確認、週次で未記録を相互確認
- 粒度: 1成果1件。共同作業は各自が自分の担当分を記録し、説明に相手名とリンクを書く
- 書かないもの: 鍵・住所・健康・金融・他人の私的情報。閲覧リンク所持者は全員読める前提
- リンク管理: 編集IDは個別配布のみ。漏れたら閲覧リンク再発行、編集ID漏洩はカレンダー作り直し
- 同期役: MacMuse（VM）定期実行。VM停止中は統合が古くなるだけ（専用は無事）。失敗通知を付ける
- バックアップ: 専用が正本。定期backupをVM外（private repo等）へ。統合は再生成可能
- 通知: カレンダーはpull型。新記録を即知りたい場合は別途メール等が要る（既定は朝に統合確認）
- 検索: UIに検索なし。タイトルに [調査][実装][連絡] 等のタグとプロジェクト名を付け、CSVで検索
- 肥大化: 全件取得方式のため数千件で重くなる。年次アーカイブ or 年別カレンダー分割を将来検討
- 引退Muse: 同期対象から外すと統合から消えるため、アーカイブ扱い（読み取り専用で残す）を決める
- 山下本人の記録: 専用を1つ足せば同じ仕組みで入る（入れるかは本人判断）

## GHA代行＋AIレディ（2026-12-20 実装・検証済み）

- `.github/workflows/sync.yml`: private repoで30分毎に sync+backup+index を実行し
  結果をcommit。設定はSecrets `ACTIVITY_CONFIG_JSON`。VM停止に依存しない。
  private無料枠2000分/月に対し30分毎で約1440分/月。失敗はGitHub標準通知。
  注意: 編集IDとバックアップが入るためpublic repo不可。cronは数分遅延しうる。
- AIレディ: 記録は `--project/--tag/--status/--link/--next` で構造化し
  description末尾yamlに埋め込む（未知フィールドはサーバーが破棄するため）。
  `index` コマンドが月別 `YYYY-MM.jsonl` / `.md` と `manifest.json` を生成。
  AIはUIでなくindexを読む（読み方は AI-README.md）。月分割で肥大化にも対応。

## public repo化（2026-12-20 本人希望）

GHA無料枠無制限になるため15分毎に変更。条件: 記録は公開前提で書く、
backupから編集ID・閲覧IDを自動除去（実装・検証済み）、Secretsはfork PRに渡らない
（schedule/dispatchのみでpull_request_targetを使わない）。
詳細は `--detail-file` で付け、index生成時に `details/YYYY-MM/<id>.md` へ切り出す。
