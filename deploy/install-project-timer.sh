#!/usr/bin/env bash
# decisions投影を15分毎に回す systemd user timer を設置する（冪等）。
# 使い方: deploy/install-project-timer.sh <agent> <decisions-dir> [config-path] [--no-enable]
# 例:     deploy/install-project-timer.sh MacMuse ~/muse-brain-curator/decisions
# config既定: ~/.config/ai-activity-calendar/config.json（編集ID入り、権限600で各自保管）
set -euo pipefail

usage() {
  echo "usage: $0 <agent> <decisions-dir> [config-path] [--no-enable]" >&2
}

no_enable=0
args=()
for a in "$@"; do
  case "$a" in
    --no-enable) no_enable=1 ;;
    -h|--help) usage; exit 0 ;;
    -*) echo "unknown option: $a" >&2; usage; exit 2 ;;
    *) args+=("$a") ;;
  esac
done
if [ "${#args[@]}" -lt 2 ] || [ "${#args[@]}" -gt 3 ]; then
  usage; exit 2
fi
agent="${args[0]}"
decisions="${args[1]}"
config="${args[2]:-$HOME/.config/ai-activity-calendar/config.json}"

# 1) 引数の検証（何も書き換える前に全部済ませる）
if ! [[ "$agent" =~ ^[A-Za-z][A-Za-z0-9_-]{0,63}$ ]]; then
  echo "invalid agent name: $agent" >&2; exit 2
fi
if [ ! -d "$decisions" ]; then
  echo "decisions dir not found: $decisions" >&2; exit 1
fi
decisions="$(cd "$decisions" && pwd)"
case "$config" in /*) ;; *) config="$PWD/$config" ;; esac
if [ ! -f "$config" ]; then
  echo "config not found: $config" >&2; exit 1
fi
repo="$(cd "$(dirname "$0")/.." && pwd)"
if [ ! -f "$repo/activity_calendar.py" ]; then
  echo "activity_calendar.py not found in $repo" >&2; exit 1
fi
if ! command -v python3 >/dev/null; then
  echo "python3 not found" >&2; exit 1
fi
# configがJSONとして読めてsourcesがある場合だけ、agentがその中にあるか確認する（読むだけで秘密は出さない）
python3 - "$config" "$agent" <<'PY' || exit 1
import json, sys
try:
    with open(sys.argv[1], encoding="utf-8") as f:
        cfg = json.load(f)
except Exception:
    sys.exit(0)  # 中身の検証は project コマンド側に任せる
if isinstance(cfg, dict) and isinstance(cfg.get("sources"), list) and cfg["sources"]:
    names = [s.get("name") for s in cfg["sources"] if isinstance(s, dict)]
    if sys.argv[2] not in names:
        print(f"agent not found in config sources: {sys.argv[2]}", file=sys.stderr)
        sys.exit(1)
PY
case "$decisions$config" in *$'\n'*) echo "path must not contain newline" >&2; exit 2 ;; esac

# 2) unit生成（同じ内容で上書き。二重登録しない）
# root実行でuser busが無いVMではsystem unitへ入れる（user timerが使えない環境対策）
scope="--user"; unit_dir="$HOME/.config/systemd/user"
if [ "$(id -u)" = 0 ] && ! systemctl --user show-environment >/dev/null 2>&1; then
  scope=""; unit_dir="/etc/systemd/system"
fi
mkdir -p "$unit_dir"
py="$(command -v python3)"
# systemd配下はシェルのproxy環境を引き継がない。設定があれば認証情報を除いてunitへ渡す
proxy_env=""
for v in HTTPS_PROXY HTTP_PROXY; do
  val="${!v:-}"
  if [ -n "$val" ]; then
    val="$(printf '%s' "$val" | sed -E 's#^(https?://)[^/@]*@#\1#')"
    proxy_env="${proxy_env}Environment=$v=$val
"
  fi
done
cat > "$unit_dir/ai-activity-project.service" <<EOF
[Unit]
Description=Project decisions into AI-activity-calendar ($agent)
After=network-online.target

[Service]
Type=oneshot
WorkingDirectory=$repo
Environment=ACTIVITY_CONFIG=$config
${proxy_env}ExecStart=$py $repo/activity_calendar.py project $agent --decisions-dir $decisions
EOF
cat > "$unit_dir/ai-activity-project.timer" <<'EOF'
[Unit]
Description=Run AI-activity-calendar decisions projection every 15 minutes

[Timer]
OnBootSec=2min
OnUnitActiveSec=15min
Persistent=true
Unit=ai-activity-project.service

[Install]
WantedBy=timers.target
EOF
echo "wrote $unit_dir/ai-activity-project.{service,timer}"
if [ "$no_enable" = 1 ]; then
  echo "skipped systemctl (--no-enable)"; exit 0
fi
# shellcheck disable=SC2086
systemctl $scope daemon-reload
# shellcheck disable=SC2086
systemctl $scope enable --now ai-activity-project.timer
# shellcheck disable=SC2086
systemctl $scope list-timers ai-activity-project.timer --no-pager
