#!/usr/bin/env bash
# Run clean_alarms_watch.py the moment the Pixel Watch is on adb AND unlocked (todo nbdm / 4941).
# The watch is on adb mostly on the charger, where it is pattern-locked, so UI automation can't run there;
# the usable window is a few minutes after Alex puts it on and unlocks it, before its Wi-Fi drops adb.
# Started every 2 min by wear-alarm-clean.timer (systemd user). Cheap when there is nothing to do:
# one `adb devices -l` (~10 ms), plus one dumpsys when the watch is present.
#   exit paths: watch absent / locked / adb lock busy -> try next tick
#               script exit 0 and nothing deletable left -> stamp done, release adb, hand dg2w to Claude, stop timer
#               script exit 1 (3 failed deletes in a row: layout problem) -> hand dg2w to Claude to debug, stop timer
#               anything else (adb dropped mid-run, re-locked mid-run = exit 3) -> resumable, try next tick
set -uo pipefail
HERE=/home/you/.local/share/magic-todo/work/1cgy/tools
LOGS=$HERE/logs
TODO="/home/you/Drive/life/personal/magic-todo/bin/todo"
FOLLOWUP=dg2w
END=2026-12-31
mkdir -p "$LOGS"
log() { echo "$(date '+%F %T') $*" >> "$LOGS/gate.log"; }
stop_timer() { systemctl --user disable --now wear-alarm-clean.timer >/dev/null 2>&1; }
handoff() {  # $1 = note for the follow-up session
  "$TODO" edit "$FOLLOWUP" --add-note "[$(date '+%F %H:%M') unlocked_watch_gate] $1" >/dev/null 2>&1
  "$TODO" edit "$FOLLOWUP" --assign claude --cwd "$HERE" >/dev/null 2>&1
}

if [[ -e "$LOGS/done.stamp" || $(date +%F) > $END ]]; then stop_timer; exit 0; fi

S=$(adb devices -l 2>/dev/null | awk 'NR>1 && $2=="device" && (/device:wisteria/ || /WATCHSERIAL1/ || index($1,"192.168.0.11:")==1) {print $1; exit}')
[[ -z "$S" ]] && exit 0
kg=$(timeout 20 adb -s "$S" shell 'dumpsys window | grep isKeyguardShowing' 2>/dev/null)
[[ "$kg" != *"isKeyguardShowing=false"* ]] && exit 0   # locked, or adb hiccup

RUN="$LOGS/run-$(date +%Y%m%d-%H%M%S).log"
log "watch $S unlocked: running cleanup -> $(basename "$RUN")"
touch "$LOGS/.run-start"
flock -n -E 75 ~/.local/state/wear-adb/lock timeout 1800 python3 -I "$HERE/clean_alarms_watch.py" "$S" > "$RUN" 2>&1
rc=$?
log "cleanup exit $rc"
left=$(python3 -I -c 'import json,sys; r=json.load(open(sys.argv[1])); print(sum(x["label"]=="One time" and x["toggle"]=="Enable" for x in r))' "$LOGS/after.json" 2>/dev/null || echo "?")
if [[ $rc -eq 0 && "$left" == 0 && "$LOGS/after.json" -nt "$LOGS/.run-start" ]]; then
  touch "$LOGS/done.stamp"
  ~/.claude/skills/connect-watch/release.sh "$S" >> "$LOGS/gate.log" 2>&1
  handoff "Cleanup finished: $(grep -m1 "^found" "$RUN"); $(grep -c '^deleted [0-9]' "$RUN") deleted, 0 deletable left. Run log: $RUN, final list: $LOGS/after.json. Verify (from the logs; the watch need not be on adb), report kept alarms, tick pzck b82y dg2w and 4941's hnhd pm6v v43a."
  stop_timer
elif [[ $rc -eq 1 ]]; then
  handoff "Cleanup stopped after 3 failed deletes (exit 1): see $RUN and $LOGS/detail_screen.xml, after_delete_tap.xml, no_delete_*.xml. Fix delete_one() in clean_alarms_watch.py, then re-enable: systemctl --user enable --now wear-alarm-clean.timer"
  stop_timer
fi
exit 0
