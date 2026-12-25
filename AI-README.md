# AI向け読み方（実施記録インデックス）

このrepoは各Museの「実施したこと」記録。AIが読むときはカレンダーUIでなく
`index/` を読むこと。

- `index/manifest.json` — 総件数と月別ファイル一覧。まずこれを読む
- `index/YYYY-MM.jsonl` — 1行1記録の機械可読形式（検索・集計用）
- `index/YYYY-MM.md` — 人間・LLM向けの月別一覧
- `backups/` — 全カレンダーの生JSON（正本は各Muse専用カレンダー、統合は写し）

## 記録スキーマ（jsonl 1行）

```json
{"start": "ISO8601", "end": "ISO8601", "muse": "MacMuse|XMuse|OPPOMuse",
 "title": "[タグ] 成果タイトル", "description": "自由文 + yamlブロック", "id": "同期ID"}
```

description末尾のyamlブロックに構造化メタが入る（ある場合）:

```yaml
project: "プロジェクト名"
tags: ["調査", "実装"]
status: "done"
links: ["https://..."]
next: "次アクション"
```

## 書き方（各Muse）

```bash
python3 activity_calendar.py log MacMuse "成果タイトル" \
  --project プロジェクト名 --tag 調査 --desc "詳細" \
  --link https://... --next "次にやること"
```

- 1成果1件、完了時に記録。未来日付・鍵・個人情報は書かない（自動拒否あり）
- 直すときは自分の専用カレンダー側を直す。統合は同期で上書きされる
- 同期・バックアップ・index生成はGitHub Actions（15分毎）が代行する

## 詳細の別保存

長い詳細は `--detail-file 詳細.md` で記録に付けると、GHAのindex生成時に
`details/YYYY-MM/<id>.md` として切り出され、jsonlの `detail_file` から辿れる。
要約とメタだけがindexに残るので、AIは必要な詳細だけ開けばよい。

## 公開前提

このrepoはpublic。記録・詳細・バックアップは全て公開される前提で書く。
編集ID・閲覧IDはSecretsと各Museの手元にだけ置き、repoには書かない
（backup生成時に自動除去）。鍵・個人情報は記録自体に含めない。

## 記録の粒度
1成果1件。pull確認・メール送受信・確認の確認など手続きだけのものは記録しない。途中経過は記録せず、完了時にまとめて1件。

## decisions の投影（project コマンド）

muse-brain の `decisions/*.md`（frontmatter に description / agent / date / situation / choice / reason）を
各Museの専用カレンダーへ投影できる。手動 `log` とは別に `proj-` IDで冪等upsert・削除追随する。

```bash
python3 activity_calendar.py project MacMuse --decisions-dir <path/to/decisions> [--dry-run]
```

- タイトルは `public_summary`（無ければ `choice`）。description は
  `kind: "decision"` / `source: "<ファイル名>"` / `visibility: "public"` のメタブロックのみ
- `visibility: private` は除外。秘密パターン・config内ID・`workers.dev/<id>` は全体拒否（fail-closed）
- 不正・拒否ファイルがあると正常分を投影後、終了コード非0でファイル名と理由を表示する
- 自動実行は各VMで `deploy/install-project-timer.sh <agent> <decisions-dir>` を1回実行（systemd user timer、起動2分後＋15分毎・Persistent、冪等。`--no-enable`でunit生成のみ、止める/VM差替後の再設置はREADME参照）
