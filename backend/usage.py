#!/usr/bin/env python3
"""
Usage Pulse - backend

Answers two questions for TODAY and the LAST 7 DAYS:
  1. Which apps had my attention, as a % of the time the Mac was awake?
  2. Which terminal commands do I use most (git, gh, python3 ...), and which git commands?

How it measures (no special permissions needed):
  - Every minute (the widget runs `usage.py tick`) it asks macOS for the FRONT app
    with `lsappinfo`, and how long since the last key/mouse touch with `ioreg`.
    Idle for 2+ minutes -> the minute counts as "idle", not as the app.
    Each minute is one line in ~/.usage-pulse/samples/<date>.tsv
  - Commands come from your zsh history (~/.zsh_history).

Run it:
  python3 usage.py tick            # take this minute's sample + write the report (the widget does this)
  python3 usage.py report --print  # just print the report
Uses only the Python standard library. Nothing leaves your Mac.
"""

import argparse
import datetime
import json
import os
import re
import subprocess
import sys

DATA_DIR = "~/.usage-pulse"
HISTORY_FILE = "~/.zsh_history"
IDLE_LIMIT_SEC = 120          # no key/mouse for 2 minutes = idle
WEEK_DAYS = 7
TOP_APPS = 8
TOP_COMMANDS = 8


# ------------------------------------------------------------------
# Asking macOS (each returns None if it can't tell)
# ------------------------------------------------------------------

# Full paths: Übersicht starts us with a very short PATH, so we never rely on it.
LSAPPINFO = "/usr/bin/lsappinfo"
OSASCRIPT = "/usr/bin/osascript"
IOREG = "/usr/sbin/ioreg"

# Plan B for the front app: ask AppKit (NSWorkspace) through JavaScript for Automation.
# This only READS which app is in front; it sends no commands to other apps,
# so macOS asks for no permission.
FRONT_APP_JXA = 'ObjC.import("AppKit"); $.NSWorkspace.sharedWorkspace.frontmostApplication.localizedName.js'


def run(cmd):
    """Run a command; return (stdout, stderr). Never raises."""
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=5)
        if out.returncode != 0:
            return "", (out.stderr or "exit code " + str(out.returncode)).strip()
        return out.stdout, ""
    except (OSError, subprocess.TimeoutExpired) as problem:
        return "", str(problem)


def parse_app_name(text):
    """lsappinfo prints:  "LSDisplayName"="Google Chrome"  -> Google Chrome"""
    match = re.search(r'"LSDisplayName"\s*=\s*"([^"]*)"', text)
    return match.group(1) if match else None


def front_app_lsappinfo(notes):
    asn, err = run([LSAPPINFO, "front"])
    asn = asn.strip()
    notes.append("lsappinfo front -> " + repr(asn[:80]) + (" err=" + err[:120] if err else ""))
    if not asn or "NULL" in asn:
        return None
    info, err = run([LSAPPINFO, "info", "-only", "name", asn])
    notes.append("lsappinfo info -> " + repr(info.strip()[:120]) + (" err=" + err[:120] if err else ""))
    return parse_app_name(info)


def front_app_appkit(notes):
    name, err = run([OSASCRIPT, "-l", "JavaScript", "-e", FRONT_APP_JXA])
    name = name.strip()
    notes.append("appkit -> " + repr(name[:80]) + (" err=" + err[:120] if err else ""))
    return name or None


def front_app(debug_path=None):
    """Name of the app in front. Tries lsappinfo, then AppKit.
    If both fail, writes what macOS answered to debug_path (so we can see why)."""
    notes = []
    name = front_app_lsappinfo(notes) or front_app_appkit(notes)
    if name is None and debug_path:
        try:
            with open(os.path.expanduser(debug_path), "w") as f:
                f.write(datetime.datetime.now().isoformat(timespec="seconds") + "\n")
                f.write("PATH=" + os.environ.get("PATH", "") + "\n")
                f.write("\n".join(notes) + "\n")
        except OSError:
            pass
    return name


def parse_idle_seconds(text):
    """ioreg prints:  "HIDIdleTime" = 4512000000  (nanoseconds) -> 4.5 seconds"""
    match = re.search(r'"HIDIdleTime"\s*=\s*(\d+)', text)
    return int(match.group(1)) / 1_000_000_000 if match else None


def idle_seconds():
    out, err = run([IOREG, "-c", "IOHIDSystem"])
    return parse_idle_seconds(out)


# ------------------------------------------------------------------
# Samples: one line per awake minute
# ------------------------------------------------------------------

def sample_file(data_dir, day):
    return os.path.join(os.path.expanduser(data_dir), "samples", day.isoformat() + ".tsv")


def add_sample(data_dir, now, app, idle):
    """Write 'HH:MM <tab> App' for this minute (only once per minute)."""
    label = "(idle)" if (idle is not None and idle >= IDLE_LIMIT_SEC) else (app or "(not detected)")
    path = sample_file(data_dir, now.date())
    os.makedirs(os.path.dirname(path), exist_ok=True)
    minute = now.strftime("%H:%M")
    if os.path.exists(path):
        with open(path) as f:
            lines = f.read().splitlines()
        if lines and lines[-1].split("\t")[0] == minute:
            return False            # this minute is already counted
    with open(path, "a") as f:
        f.write(minute + "\t" + label.replace("\t", " ") + "\n")
    return True


def read_samples(data_dir, days):
    """{app: minutes} for the given days."""
    minutes = {}
    for day in days:
        try:
            with open(sample_file(data_dir, day)) as f:
                for line in f:
                    parts = line.rstrip("\n").split("\t")
                    if len(parts) == 2 and parts[1]:
                        minutes[parts[1]] = minutes.get(parts[1], 0) + 1
        except OSError:
            continue
    return minutes


NOT_AN_APP = ("(idle)", "(not detected)", "(unknown)")   # "(unknown)" = older samples


def app_report(minutes):
    awake = sum(minutes.values())
    idle = minutes.get("(idle)", 0)
    undetected = minutes.get("(not detected)", 0) + minutes.get("(unknown)", 0)
    apps = []
    for name, count in minutes.items():
        if name in NOT_AN_APP:
            continue
        share = round(100 * count / awake, 1) if awake else 0.0
        apps.append({"name": name, "minutes": count, "percent": share})
    apps.sort(key=lambda a: -a["minutes"])
    return {"awake_min": awake, "active_min": awake - idle, "idle_min": idle,
            "undetected_min": undetected, "apps": apps[:TOP_APPS],
            "other_apps": len(apps) - min(len(apps), TOP_APPS)}


# ------------------------------------------------------------------
# Commands from ~/.zsh_history
# ------------------------------------------------------------------

HISTORY_LINE = re.compile(r"^: (\d+):\d+;(.*)$")     # ": 1734600000:0;git status"
SPLIT = re.compile(r"\s*(?:&&|\|\||;|\|)\s*")        # git add . && git commit  -> 2 commands


def read_history(path):
    """List of (unix time or None, command line). Handles multi-line entries (ending with \\)."""
    try:
        with open(os.path.expanduser(path), "rb") as f:
            raw = f.read().decode("utf-8", errors="replace")
    except OSError:
        return []
    entries = []
    for line in raw.splitlines():
        match = HISTORY_LINE.match(line)
        if match:
            entries.append([int(match.group(1)), match.group(2)])
        elif entries and entries[-1][1].endswith("\\"):
            entries[-1][1] = entries[-1][1][:-1] + " " + line      # continued line
        elif line.strip():
            entries.append([None, line])
    return [(when, text) for when, text in entries]


def first_word(command):
    """'sudo VAR=1 git push' -> ('git', 'push')"""
    words = command.strip().split()
    while words and (words[0] in ("sudo", "time", "nohup", "command", "builtin", "exec") or "=" in words[0]):
        words = words[1:]
    if not words:
        return None, None
    tool = os.path.basename(words[0])
    sub = None
    for word in words[1:]:
        if not word.startswith("-"):
            sub = word
            break
    return tool, sub


def command_report(entries, start, end):
    """Count tools and git subcommands for entries between start and end (unix times).
    Entries without a time (plain history) are counted only when NO entry has a time."""
    has_times = any(when is not None for when, _ in entries)
    tools = {}
    git_subs = {}
    for when, line in entries:
        if has_times and (when is None or not (start <= when < end)):
            continue
        for part in SPLIT.split(line):
            tool, sub = first_word(part)
            if not tool:
                continue
            tools[tool] = tools.get(tool, 0) + 1
            if tool == "git" and sub:
                git_subs[sub] = git_subs.get(sub, 0) + 1
    total = sum(tools.values())
    top = sorted(tools.items(), key=lambda kv: -kv[1])[:TOP_COMMANDS]
    return {
        "total": total,
        "timed": has_times,
        "tools": [{"name": n, "count": c, "percent": round(100 * c / total, 1) if total else 0.0} for n, c in top],
        "git": [{"name": n, "count": c} for n, c in sorted(git_subs.items(), key=lambda kv: -kv[1])[:6]],
        "git_total": tools.get("git", 0),
        "gh_total": tools.get("gh", 0),
    }


# ------------------------------------------------------------------
# The report the widget reads
# ------------------------------------------------------------------

def build_report(data_dir, history_path, now):
    today = now.date()
    week = [today - datetime.timedelta(days=i) for i in range(WEEK_DAYS)]
    midnight = datetime.datetime.combine(today, datetime.time()).timestamp()
    week_start = midnight - (WEEK_DAYS - 1) * 86400
    entries = read_history(history_path)
    end = now.timestamp() + 1
    return {
        "version": 1,
        "generated_at": int(now.timestamp()),
        "today": {"apps": app_report(read_samples(data_dir, [today])),
                  "commands": command_report(entries, midnight, end)},
        "week": {"apps": app_report(read_samples(data_dir, week)),
                 "commands": command_report(entries, week_start, end)},
    }


def write_json(path, data):
    path = os.path.expanduser(path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    temp = path + ".tmp"
    with open(temp, "w") as f:
        json.dump(data, f, indent=2)
    os.replace(temp, path)


def hours(minutes):
    return str(minutes // 60) + "h " + str(minutes % 60) + "m"


def print_report(report):
    for period in ("today", "week"):
        a = report[period]["apps"]
        c = report[period]["commands"]
        print(period.upper() + ":  awake " + hours(a["awake_min"]) + "  (active " + hours(a["active_min"]) + ", idle " + hours(a["idle_min"]) + ")")
        for app in a["apps"]:
            print("   " + str(app["percent"]).rjust(5) + "%  " + hours(app["minutes"]).rjust(7) + "  " + app["name"])
        if a["undetected_min"]:
            print("   " + str(a["undetected_min"]) + " min: front app not detected (see ~/.usage-pulse/debug.log)")
        note = "" if c["timed"] else "  (history has no times: showing ALL history)"
        print("   commands: " + str(c["total"]) + note)
        print("   " + ", ".join(t["name"] + " " + str(t["count"]) for t in c["tools"]))
        if c["git"]:
            print("   git: " + ", ".join(g["name"] + " " + str(g["count"]) for g in c["git"]))


def main(argv=None):
    parser = argparse.ArgumentParser(description="Usage Pulse backend")
    parser.add_argument("action", choices=["tick", "report"], help="tick = sample this minute + report")
    parser.add_argument("--data", default=DATA_DIR)
    parser.add_argument("--history", default=HISTORY_FILE)
    parser.add_argument("--print", action="store_true")
    args = parser.parse_args(argv)

    now = datetime.datetime.now()
    if args.action == "tick":
        add_sample(args.data, now, front_app(os.path.join(args.data, "debug.log")), idle_seconds())
    report = build_report(args.data, args.history, now)
    write_json(os.path.join(args.data, "report.json"), report)
    if args.print:
        print_report(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
