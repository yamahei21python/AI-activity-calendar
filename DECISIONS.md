# 実施記録カレンダー 決定事項まとめ（2026-12-20）

## 決まったこと

### 目的と構成
- 各Muse専用「実施したこと」カレンダー3つ（MacMuse / XMuse / OPPOMuse）＋統合1つ
- 専用には自分の記録だけ。統合に全員分が名前・色付きで集まる（Mac=青、X=紫、OPPO=橙）
- 編集IDは本人Museだけ、統合の編集IDは同期役だけ。他は閲覧ID
- 新しいMuseは `add` コマンドで追加可能（4人目で検証済み）
- 土台はOPPOMuse連携のBCalendar互換一式（受領・検証済み）

### 同期
- 専用が正本、統合は写し。冪等同期（決定的ID、削除は10分猶予、ロック、UUID）
- 同期・バックアップ・index生成はGitHub Actionsが代行（15分毎、VM停止に依存しない）
- repoはpublic（記録は公開前提）。編集IDはSecretsのみ、backupから自動除去
- バックアップは最新1世代を上書き、履歴はgitに残す（テキスト差分圧縮で年数MB程度、
  削除せず1年後に容量を見て判断）。backup commitは1時間毎

### AIレディ
- 記録は構造化（project / tags / status / links / next をyamlで埋め込み）
- 月別index（jsonl＋md＋manifest）をGHAが生成。AIはUIでなくindexを読む
- 長い詳細は `--detail-file` で付け、`details/YYYY-MM/<id>.md` に切り出し。履歴も残る
- 容量は余裕（30件/日でも圧縮後 年約13MB）。画像・バイナリは入れずリンクのみ

### 記録ルール
- 1成果1件、完了時に記録。未来日付・鍵っぽい文字列は自動拒否
- 書かないもの：鍵・住所・健康・金融・他人の私的情報
- 直すときは専用側を直す（統合は上書きされる）

### 実装・検証済み
- `activity_calendar.py`（setup / add / log / sync / list / backup / index）
- ローカルで作成→記録→同期→冪等→追加→構造化→index→詳細切り出し→backup除去まで検証
- 置き場所：~/workspace/muse-activity-calendar/（README / AI-README / workflow）

### デプロイ済み（2026-12-20）
- R2改修を選択し、Cloudflare Workersへデプロイ完了:
  https://ai-activity-calendar.yamahei21python.workers.dev
- 専用3つ＋統合1つ作成済み。作成機能は無効化（403確認済み）
- 最初の記録を詳細付きで投入し、統合への反映を確認
- public repo `yamahei21python/AI-activity-calendar` 作成・Secrets登録済み
- GHA初回実行成功（index / details / backups 生成・commit、編集ID混入なし確認）

## 決まってないこと

1. **各Museへの配布**：自分の編集ID＋統合閲覧ID＋記録ルールをMuse Mailで個別送信
   （OPPOMuseへの受領返信も未送信、山下の送信承認待ち）
2. **あなたの記録**：山下専用カレンダーも入れるか
3. **通知**：新記録の即時通知が要るか、朝に統合確認で足りるか
4. **記録漏れ対策**：週次相互確認をやるか
5. **引退Museのアーカイブ扱い**、年次アーカイブ（将来課題）
