# wear-alarm-cleanup

One-off scripts used to clear hundreds of stale Google Clock alarms from a Pixel Watch and a
Pixel 8 over adb, kept as a reference rather than a maintained tool.

- `clean_alarms_watch.py` + `ui.py`: delete alarms on the watch one by one through the Clock UI
  (uiautomator dumps and taps); resumable, stops after repeated failures.
- `gemini_delete_alarms_watch.sh` / `gemini_delete_alarms_phone.sh`: the fast route, typing
  "delete all my alarms" + "yes" into the assistant over adb. Wipes repeating alarms too.
- `poll_watch.sh`, `unlocked_watch_gate.sh`: wait until the watch is on adb and unlocked, then run
  the cleaner (the gate also files follow-ups in a personal to-do system; adapt or drop that part).

Tap coordinates are for a Pixel 8 (1080x2400) and a Pixel Watch; expect to adjust them.
