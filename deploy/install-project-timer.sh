#!/usr/bin/env bash
# decisions投影を15分毎に回す systemd user timer を設置する（冪等）。
# 使い方: deploy/install-project-timer.sh <agent> <decisions-dir> [config-path] [--no-enable]
# 例:     deploy/install-project-timer.sh MacMuse ~/muse-brain-curator/decisions
# config既定: ~/.config/ai-activity-calendar/config.json（編集ID入り、権限600で各自保管）
set -euo pipefail

agent="${1:-}"; decisions="${2:-}"; config="${3:-$HOME/.config/ai-activity-calendar/config.json}"
no_enable=0
for a in "$@"; do [ "$a" = "--no-enable" ] && no_enable=1; done
[ "$config" = "--no-enable" ] && config="$HOME/.config/ai-activity-calendar/config.json"

if [ -z "$agent" ] || [ -z "$decisions" ]; then
  echo "usage: $0 <agent> <decisions-dir> [config-path] [--no-enable]" >&2; exit 2
fi
repo="$(cd "$(dirname "$0")/.." && pwd)"
decisions="$(cd "$decisions" && pwd)"
case "$config" in /*) ;; *) config="$PWD/$config" ;; esac
[ -f "$repo/activity_calendar.py" ] || { echo "activity_calendar.py not found in $repo" >&2; exit 1; }
[ -f "$config" ] || { echo "config not found: $config" >&2; exit 1; }
command -v python3 >/dev/null || { echo "python3 not found" >&2; exit 1; }

unit_dir="$HOME/.config/systemd/user"
mkdir -p "$unit_dir"
cat > "$unit_dir/ai-activity-project.service" <<EOF
[Unit]
Description=Project decisions into AI-activity-calendar ($agent)
After=network-online.target

[Service]
Type=oneshot
WorkingDirectory=$repo
Environment=ACTIVITY_CONFIG=$config
ExecStart=$(command -v python3) $repo/activity_calendar.py project $agent --decisions-dir $decisions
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
systemctl --user daemon-reload
systemctl --user enable --now ai-activity-project.timer
systemctl --user list-timers ai-activity-project.timer --no-pager
