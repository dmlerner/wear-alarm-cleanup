#!/bin/bash
# Bulk-delete ALL Clock alarms on the Pixel Watch via the watch assistant, typed over adb. Wipes repeating alarms too!
# usage: gemini_delete_alarms_watch.sh <serial>   (run under: flock ~/.local/state/wear-adb/lock)
D=$1
adb -s "$D" shell input keyevent KEYCODE_WAKEUP; sleep 1
adb -s "$D" shell am start -a android.intent.action.VOICE_ASSIST; sleep 4
adb -s "$D" shell input text 'delete%sall%smy%salarms'; sleep 4   # asks "delete these N alarms?"
adb -s "$D" shell input text 'yes'; sleep 5
adb -s "$D" shell input keyevent KEYCODE_HOME
