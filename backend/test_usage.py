"""
Tests for usage.py.  Run:  python3 -m unittest -v test_usage.py
No macOS needed: samples and history are small fake files in a temp folder.
"""

import datetime
import json
import os
import tempfile
import unittest
from unittest import mock

import usage as up

NOW = datetime.datetime(2026, 12, 20, 15, 30)


def ts(day_offset, hour, minute=0):
    """unix time for NOW's date + day_offset at hour:minute"""
    d = NOW.date() + datetime.timedelta(days=day_offset)
    return int(datetime.datetime.combine(d, datetime.time(hour, minute)).timestamp())


class MacParsingTests(unittest.TestCase):
    def test_app_name(self):
        self.assertEqual(up.parse_app_name('"LSDisplayName"="Google Chrome"'), "Google Chrome")
        self.assertIsNone(up.parse_app_name(""))

    def test_idle(self):
        text = '| |   "HIDIdleTime" = 4512000000\n| |   "Other" = 1'
        self.assertAlmostEqual(up.parse_idle_seconds(text), 4.512)
        self.assertIsNone(up.parse_idle_seconds("nothing"))


class FrontAppTests(unittest.TestCase):
    """Fake macOS answers to check plan A, plan B and the debug log."""

    def fake_run(self, answers):
        def run(cmd):
            key = "appkit" if "JavaScript" in cmd else ("front" if cmd[-1] == "front" else "info")
            return answers.get(key, ("", "not found"))
        return run

    def test_lsappinfo_works(self):
        answers = {"front": ("ASN:0x0-0x1a01a:\n", ""), "info": ('"LSDisplayName"="Ghostty"\n', "")}
        with mock.patch.object(up, "run", self.fake_run(answers)):
            self.assertEqual(up.front_app(), "Ghostty")

    def test_falls_back_to_appkit(self):
        answers = {"front": ("[ NULL ]", ""), "appkit": ("Google Chrome\n", "")}
        with mock.patch.object(up, "run", self.fake_run(answers)):
            self.assertEqual(up.front_app(), "Google Chrome")

    def test_both_fail_writes_debug_log(self):
        with tempfile.TemporaryDirectory() as d:
            log = os.path.join(d, "debug.log")
            with mock.patch.object(up, "run", self.fake_run({"front": ("", "boom")})):
                self.assertIsNone(up.front_app(log))
            text = open(log).read()
        self.assertIn("lsappinfo front", text)
        self.assertIn("appkit", text)
        self.assertIn("PATH=", text)


class SampleTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.data = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def test_once_per_minute_and_idle(self):
        t = NOW
        self.assertTrue(up.add_sample(self.data, t, "Terminal", 3))
        self.assertFalse(up.add_sample(self.data, t, "Terminal", 3))          # same minute again
        up.add_sample(self.data, t + datetime.timedelta(minutes=1), "Google Chrome", 10)
        up.add_sample(self.data, t + datetime.timedelta(minutes=2), "Google Chrome", 500)   # idle
        up.add_sample(self.data, t + datetime.timedelta(minutes=3), None, None)            # unknown
        minutes = up.read_samples(self.data, [NOW.date()])
        self.assertEqual(minutes, {"Terminal": 1, "Google Chrome": 1, "(idle)": 1, "(not detected)": 1})

    def test_app_report_percentages(self):
        minutes = {"Ghostty": 120, "Google Chrome": 60, "Code": 15, "(idle)": 45}
        r = up.app_report(minutes)
        self.assertEqual((r["awake_min"], r["active_min"], r["idle_min"]), (240, 195, 45))
        self.assertEqual(r["apps"][0], {"name": "Ghostty", "minutes": 120, "percent": 50.0})
        self.assertEqual(r["apps"][1]["percent"], 25.0)
        self.assertEqual([a["name"] for a in r["apps"]], ["Ghostty", "Google Chrome", "Code"])

    def test_not_detected_is_not_an_app(self):
        r = up.app_report({"Ghostty": 30, "(not detected)": 6, "(unknown)": 4, "(idle)": 10})
        self.assertEqual([a["name"] for a in r["apps"]], ["Ghostty"])
        self.assertEqual(r["undetected_min"], 10)
        self.assertEqual(r["awake_min"], 50)
        self.assertEqual(r["apps"][0]["percent"], 60.0)

    def test_empty_day(self):
        r = up.app_report({})
        self.assertEqual((r["awake_min"], r["apps"]), (0, []))


HISTORY = "\n".join([
    ": %d:0;git status" % ts(0, 9),
    ": %d:0;git add . && git commit -m 'x'" % ts(0, 9, 5),
    ": %d:0;git push" % ts(0, 10),
    ": %d:0;gh repo create demo --public" % ts(0, 11),
    ": %d:0;cd ~/Shrinkhal-Github | ls" % ts(0, 12),
    ": %d:0;sudo VAR=1 python3 -m pytest" % ts(0, 13),
    ": %d:0;python3 radar.py \\" % ts(0, 14),
    "--print",
    ": %d:0;git log --oneline -5" % ts(-3, 9),          # this week, not today
    ": %d:0;git push" % ts(-10, 9),                      # older than a week
])


class HistoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, "zsh_history")
        with open(self.path, "w") as f:
            f.write(HISTORY + "\n")
        self.entries = up.read_history(self.path)

    def tearDown(self):
        self.tmp.cleanup()

    def test_multiline_joined(self):
        self.assertIn("python3 radar.py  --print", [t for _, t in self.entries])

    def test_first_word(self):
        self.assertEqual(up.first_word("sudo VAR=1 git push origin"), ("git", "push"))
        self.assertEqual(up.first_word("git -C x status"), ("git", "x"))     # simple rule: first non-flag word
        self.assertEqual(up.first_word("/usr/bin/python3 a.py"), ("python3", "a.py"))
        self.assertEqual(up.first_word("   "), (None, None))

    def test_today(self):
        midnight = ts(0, 0)
        r = up.command_report(self.entries, midnight, ts(0, 23))
        counts = {t["name"]: t["count"] for t in r["tools"]}
        self.assertEqual(counts, {"git": 4, "gh": 1, "cd": 1, "ls": 1, "python3": 2})
        self.assertEqual({g["name"]: g["count"] for g in r["git"]}, {"status": 1, "add": 1, "commit": 1, "push": 1})
        self.assertTrue(r["timed"])
        self.assertEqual(r["total"], 9)
        self.assertEqual(r["tools"][0], {"name": "git", "count": 4, "percent": 44.4})

    def test_week_includes_3_days_ago_not_10(self):
        r = up.command_report(self.entries, ts(-6, 0), ts(0, 23))
        self.assertEqual(r["git_total"], 5)

    def test_plain_history_without_times(self):
        path = os.path.join(self.tmp.name, "plain")
        with open(path, "w") as f:
            f.write("git status\ngit push\nls\n")
        r = up.command_report(up.read_history(path), ts(0, 0), ts(0, 23))
        self.assertFalse(r["timed"])
        self.assertEqual(r["git_total"], 2)

    def test_missing_history(self):
        self.assertEqual(up.read_history(os.path.join(self.tmp.name, "nope")), [])


class ReportTests(unittest.TestCase):
    def test_full_report_today_and_week(self):
        with tempfile.TemporaryDirectory() as data:
            hist = os.path.join(data, "h")
            with open(hist, "w") as f:
                f.write(HISTORY + "\n")
            for i in range(30):
                up.add_sample(data, NOW + datetime.timedelta(minutes=i), "Ghostty", 1)
            old = NOW - datetime.timedelta(days=2)
            for i in range(10):
                up.add_sample(data, old + datetime.timedelta(minutes=i), "Google Chrome", 1)
            r = up.build_report(data, hist, NOW + datetime.timedelta(minutes=31))
            self.assertEqual(r["today"]["apps"]["awake_min"], 30)
            self.assertEqual(r["week"]["apps"]["awake_min"], 40)
            self.assertEqual(r["week"]["apps"]["apps"][1]["name"], "Google Chrome")
            json.dumps(r)    # the widget must be able to read it


if __name__ == "__main__":
    unittest.main()
