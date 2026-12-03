#!/bin/bash
# Bulk-delete ALL Google Clock alarms on Alex's Pixel 8 by typing to the Gemini app over adb. Wipes repeating alarms too!
# Gemini handles at most ~99 alarms per request, so this runs PASSES rounds (default 3; an extra round on an empty list is harmless).
# Silent: opens the Gemini app in text mode (no voice launch, so no earcon/TTS). Tap coordinates are for the Pixel 8 (1080x2400).
# usage: gemini_delete_alarms_phone.sh [PASSES]   -- uses ~/.claude/skills/connect-phone/phone (adb lock + phone-guard).
# Afterwards re-create any repeating alarms with SET_ALARM, e.g.
#   phone adb shell am start -a android.intent.action.SET_ALARM -p com.google.android.deskclock --ei android.intent.extra.alarm.HOUR 6 \
#     --ei android.intent.extra.alarm.MINUTES 30 --eia android.intent.extra.alarm.DAYS 1,2,3,4,5,6,7 --ez android.intent.extra.alarm.SKIP_UI true
# (new alarms are ON; type 'turn off all my alarms' + 'yes' to Gemini to switch them off).
set -e
P=~/.claude/skills/connect-phone/phone
PASSES=${1:-3}
say() {  # type a message into Gemini and send it
  $P adb shell input tap 400 2135; sleep 1.5        # 'Ask Gemini' box (keyboard hidden)
  $P adb shell input text "$1"; sleep 1
  $P adb shell input tap 920 1269                   # send arrow (keyboard shown)
}
$P unlock
for i in $(seq "$PASSES"); do
  $P adb shell am start -n com.google.android.apps.bard/.shellapp.BardEntryPointActivity >/dev/null 2>&1 || true; sleep 3
  say 'delete%sall%smy%salarms'; sleep 12             # "Got it, you want to delete these N alarms?"
  say 'yes'; sleep 15                                # "Alarms deleted."
done
$P adb shell am start -a android.intent.action.SHOW_ALARMS -p com.google.android.deskclock >/dev/null; sleep 3
$P shot /tmp/phone-alarms-after.png                  # check it says "No Alarms"
$P adb shell input keyevent KEYCODE_HOME
$P adb shell input keyevent KEYCODE_SLEEP
