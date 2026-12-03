#!/usr/bin/env python3
"""Delete old one-time Google Clock alarms on Alex's Pixel Watch by driving the UI over adb.

Deletes an alarm only when its repeat label is exactly "One time" AND it is switched off
(its toggle reads "Enable alarm ..."). Keeps repeating alarms and any one-time alarm that is
still switched on (it may be set for tomorrow). Never clears the app's data.

Usage: flock ~/.local/state/wear-adb/lock python3 -I clean_alarms_watch.py SERIAL [--dry-run] [--max N]
Re-runnable: if the adb link drops midway, just run it again.
"""
import argparse, re, subprocess, sys, time, json, os

LOG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs")
W = H = 480


def sh(serial, cmd, check=True):
    return subprocess.run(["adb", "-s", serial, "shell", cmd], capture_output=True, text=True,
                          check=check, timeout=30).stdout


class Locked(Exception):
    pass


def locked(serial):
    return "isKeyguardShowing=true" in sh(serial, "dumpsys window | grep isKeyguardShowing", check=False)


def wake(serial):
    """The watch dozes after a few seconds; swipes/taps on the ambient screen do nothing.
    Stops the run if the pattern lock is up: taps there would hit the pattern pad, not Clock."""
    sh(serial, "input keyevent KEYCODE_WAKEUP")
    if locked(serial):
        raise Locked()


def dump(serial):
    wake(serial)
    sh(serial, "uiautomator dump /sdcard/u.xml >/dev/null")
    x = sh(serial, "cat /sdcard/u.xml")
    nodes = []
    for m in re.finditer(r"<node [^>]*>", x):
        n = m.group(0)
        g = lambda k: (re.search(" " + k + r'="([^"]*)"', n) or [None, ""])[1]
        b = list(map(int, re.findall(r"\d+", g("bounds"))))
        nodes.append(dict(text=g("text"), desc=g("content-desc"), rid=g("resource-id"),
                          bounds=b, scrollable=g("scrollable") == "true"))
    return nodes, x


def tap(serial, b):
    wake(serial)
    sh(serial, f"input tap {(b[0] + b[2]) // 2} {(b[1] + b[3]) // 2}")


def swipe_up(serial):  # content moves up -> see further down the list (slow: no fling)
    wake(serial)
    sh(serial, "input swipe 240 380 240 200 900")


def to_top(serial):
    wake(serial)
    for _ in range(12):
        sh(serial, "input swipe 240 100 240 450 80")


def parse_rows(nodes):
    """Alarm rows visible on the list screen: time node + the label below it + its toggle."""
    rows = []
    for i, n in enumerate(nodes):
        m = re.fullmatch(r"Alarm at (.+)", n["desc"])
        if not m:
            continue
        t = m.group(1)
        label, toggle = None, None
        for k in nodes[i + 1:i + 6]:
            if label is None and k["text"] and not k["desc"]:
                label = k["text"]
            if re.fullmatch(r"(Enable|Disable) alarm .+", k["desc"]):
                toggle = k["desc"].split()[0]
                break
        b = n["bounds"]
        fully_visible = b[1] >= 40 and b[3] <= H - 60
        rows.append(dict(time=t, label=label, toggle=toggle, bounds=b, visible=fully_visible))
    return rows


def is_list(nodes):
    return any(n["desc"] == "Add alarm" for n in nodes) or any(n["desc"].startswith("Alarm at ") for n in nodes)


def deletable(r):
    return r["label"] == "One time" and r["toggle"] == "Enable"


def open_list(serial):
    """Bring the Clock alarm list back if the watch fell back to the watch face."""
    if not is_list(dump(serial)[0]):
        sh(serial, "am start -a android.intent.action.SHOW_ALARMS", check=False)
        time.sleep(2)


def scan(serial):
    """Walk the whole list top to bottom; return all rows (dedup by order) and first deletable row on screen."""
    open_list(serial)
    to_top(serial)
    seen, last_sig = [], None
    key = lambda r: (r["time"], r["label"], r["toggle"])
    for _ in range(80):
        nodes, _ = dump(serial)
        rows = [r for r in parse_rows(nodes) if r["visible"] and r["label"] is not None]
        sig = [(key(r), r["bounds"][1]) for r in rows]
        if sig == last_sig:
            break
        last_sig = sig
        # merge: largest suffix of seen that equals a prefix of this screen
        ov = 0
        for k in range(min(len(seen), len(rows)), 0, -1):
            if [key(r) for r in seen[-k:]] == [key(r) for r in rows[:k]]:
                ov = k
                break
        seen.extend(rows[ov:])
        swipe_up(serial)
    return seen


def log(name, data):
    os.makedirs(LOG_DIR, exist_ok=True)
    with open(os.path.join(LOG_DIR, name), "w") as f:
        f.write(data if isinstance(data, str) else json.dumps(data, indent=1))


DELETE_RE = re.compile(r"^(delete|remove)( alarm)?\b", re.I)
CONFIRM_RE = re.compile(r"^(delete|remove|confirm|ok|yes|done)\b", re.I)


def find(nodes, rx):
    for n in nodes:
        for s in (n["text"], n["desc"]):
            if s and rx.search(s):
                return n
    return None


def delete_one(serial, row, step):
    """Open the alarm, find Delete (scrolling down), tap it, confirm if asked. Return True on success."""
    tap(serial, row["bounds"])
    time.sleep(1.2)
    for attempt in range(10):
        nodes, xml = dump(serial)
        if step == 0 and attempt == 0:
            log("detail_screen.xml", xml)
        btn = find(nodes, DELETE_RE)
        if btn and btn["bounds"][3] <= H - 20:
            tap(serial, btn["bounds"])
            time.sleep(1.2)
            break
        swipe_up(serial)
        time.sleep(0.4)
    else:
        log(f"no_delete_{step}.xml", xml)
        sh(serial, "input keyevent KEYCODE_BACK")
        return False
    for _ in range(3):
        nodes, xml = dump(serial)
        if is_list(nodes):
            return True
        if step == 0:
            log("after_delete_tap.xml", xml)
        c = find(nodes, CONFIRM_RE)
        if c:
            tap(serial, c["bounds"])
            time.sleep(1.2)
        else:
            time.sleep(1.5)
    return is_list(dump(serial)[0])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("serial")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--max", type=int, default=500)
    a = ap.parse_args()
    s = a.serial
    sh(s, "input keyevent KEYCODE_WAKEUP")
    sh(s, "am start -a android.intent.action.SHOW_ALARMS", check=False)
    time.sleep(2)
    rows = scan(s)
    log("before.json", rows)
    print(f"found {len(rows)} alarms: {sum(map(deletable, rows))} deletable")
    for r in rows:
        print(f"  {'DEL ' if deletable(r) else 'keep'} {r['time']:>9}  {r['label']}  ({r['toggle']})")
    if a.dry_run:
        return 0
    deleted, fails, step = [], 0, 0
    while step < a.max and fails < 3:
        # first try the current screen, else scroll down from the top
        open_list(s)
        nodes, _ = dump(s)
        vis = [r for r in parse_rows(nodes) if r["visible"] and r["label"] is not None]
        target = next((r for r in vis if deletable(r)), None)
        if not target:
            to_top(s)
        for _ in range(0 if target else 80):
            nodes, _ = dump(s)
            vis = [r for r in parse_rows(nodes) if r["visible"] and r["label"] is not None]
            target = next((r for r in vis if deletable(r)), None)
            if target:
                break
            before = [(r["time"], r["bounds"][1]) for r in vis]
            if not is_list(nodes):
                open_list(s)
                continue
            swipe_up(s)
            after = [(r["time"], r["bounds"][1]) for r in parse_rows(dump(s)[0]) if r["visible"]]
            if before == after:
                break
        if not target:
            break
        ok = delete_one(s, target, step)
        step += 1
        if ok:
            deleted.append(target["time"])
            fails = 0
            print(f"deleted {target['time']}", flush=True)
        else:
            fails += 1
            print(f"FAILED to delete {target['time']}", flush=True)
            sh(s, "am start -a android.intent.action.SHOW_ALARMS", check=False)
            time.sleep(1.5)
    rows = scan(s)
    log("after.json", rows)
    print(f"deleted {len(deleted)}; remaining {len(rows)}:")
    for r in rows:
        print(f"  {r['time']:>9}  {r['label']}  ({r['toggle']})")
    sh(s, "input keyevent KEYCODE_HOME", check=False)
    return 0 if fails < 3 else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Locked:
        print("watch is pattern-locked (isKeyguardShowing=true); stopped, nothing tapped on the lock screen")
        sys.exit(3)
