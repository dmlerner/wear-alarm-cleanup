#!/usr/bin/env python3
"""Tiny uiautomator helper: dump the screen of an adb device and print text nodes."""
import re, subprocess, sys

def dump(serial):
    subprocess.run(["adb", "-s", serial, "shell", "uiautomator dump /sdcard/u.xml >/dev/null"], check=True)
    x = subprocess.run(["adb", "-s", serial, "shell", "cat /sdcard/u.xml"], capture_output=True, text=True, check=True).stdout
    out = []
    for m in re.finditer(r"<node [^>]*>", x):
        n = m.group(0)
        g = lambda k: (re.search(k + r'="([^"]*)"', n) or [None, ""])[1]
        b = list(map(int, re.findall(r"\d+", g("bounds"))))
        out.append(dict(text=g("text"), desc=g("content-desc"), rid=g("resource-id"),
                        cls=g("class"), bounds=b, clickable=g("clickable") == "true",
                        scrollable=g("scrollable") == "true"))
    return out

if __name__ == "__main__":
    for n in dump(sys.argv[1]):
        if n["text"] or n["desc"] or n["scrollable"]:
            print(repr(n["text"]), repr(n["desc"]), n["rid"].split("/")[-1], n["bounds"], "S" if n["scrollable"] else "")
