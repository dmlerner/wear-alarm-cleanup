#!/bin/bash
# Poll for the watch on adb about once a minute; print serial and exit 0 when connected, exit 1 after $1 minutes.
for i in $(seq 1 "${1:-25}"); do
  s=$(~/.claude/skills/connect-watch/connect.sh 2>/dev/null) && { echo "$s"; exit 0; }
  sleep 60
done
exit 1
