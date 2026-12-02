import os, shutil, subprocess, sys, tempfile, time, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def run(tool, *args, env=None, inp=None):
    e = dict(os.environ); e.update(env or {})
    r = subprocess.run([sys.executable, os.path.join(ROOT, tool), *args], capture_output=True, text=True, env=e, input=inp, timeout=60)
    return r.returncode, r.stdout + r.stderr

import json
class T(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, self.d, True); self.tab = os.path.join(self.d, "jobs.txt")
    def table(self, *rows):
        open(self.tab, "w").write("\n".join("%s %d %d" % r for r in rows) + "\n")
    def test_overlap_found_and_clean_case(self):
        self.table(("backup", 10000, 3600), ("report", 11800, 600))      # report starts 30 min before the backup ends
        rc, out = run("orari_sovrapposti", "--table", self.tab); self.assertEqual(rc, 1, out); self.assertIn("backup + report", out)
        self.table(("backup", 10000, 3600), ("report", 14000, 600))
        rc, out = run("orari_sovrapposti", "--table", self.tab); self.assertEqual(rc, 0, out)
    def test_known_and_exclusive(self):
        self.table(("backup", 10000, 3600), ("report", 11800, 600), ("stress", 12000, 300))
        known = os.path.join(self.d, "known.txt"); open(known, "w").write("backup + report\n")
        rc, out = run("orari_sovrapposti", "--table", self.tab, "--known", known)
        self.assertEqual(rc, 1, out); self.assertNotIn("backup + report", out); self.assertIn("backup + stress", out)
        open(known, "w").write("backup + report\nbackup + stress\nreport + stress\n")
        self.assertEqual(run("orari_sovrapposti", "--table", self.tab, "--known", known)[0], 0)
        rc, out = run("orari_sovrapposti", "--table", self.tab, "--known", known, "--exclusive", "stress")   # accepted pair cannot excuse an exclusive job
        self.assertEqual(rc, 1, out); self.assertIn("EXCLUSIVE", out)
    def test_nothing_to_compare(self):
        self.table(("backup", 10000, 3600)); self.assertEqual(run("orari_sovrapposti", "--table", self.tab)[0], 2)
        open(self.tab, "w").write(""); self.assertEqual(run("orari_sovrapposti", "--table", self.tab)[0], 2)
    def test_with_a_fake_systemd(self):
        now = time.time(); b = os.path.join(self.d, "bin"); os.mkdir(b)
        timers = [{"next": int((now + 3600) * 1e6), "unit": "a.timer", "activates": "a.service"},
                  {"next": int((now + 5000) * 1e6), "unit": "b.timer", "activates": "b.service"},
                  {"next": int((now + 9000) * 1e6), "unit": "c.timer", "activates": "c.service"}]
        json.dump(timers, open(os.path.join(self.d, "timers.json"), "w"))
        for u, dur in (("a", 3000), ("b", 600)):     # a: 1 h .. 1 h 50 ; b starts at 1 h 23: overlap ~27 min; c never ran
            open(os.path.join(self.d, "show_%s.service" % u), "w").write("ExecMainStartTimestamp=@1000\nExecMainExitTimestamp=@%d\n" % (1000 + dur))
        open(os.path.join(b, "systemctl"), "w").write('#!/bin/sh\necho "$*" >> "$FAKE_DIR/chiamate"\ncase "$1" in\n list-timers) cat "$FAKE_DIR/timers.json";;\n show) cat "$FAKE_DIR/show_$2";;\nesac\n')
        os.chmod(os.path.join(b, "systemctl"), 0o755)
        env = {"PATH": b + ":" + os.environ["PATH"], "FAKE_DIR": self.d}
        rc, out = run("orari_sovrapposti", "--hours", "5", env=env)                                       # no --systemd: help, systemctl never called
        self.assertEqual(rc, 2, out); self.assertIn("Usage:", out); self.assertFalse(os.path.exists(os.path.join(self.d, "chiamate")))
        rc, out = run("orari_sovrapposti"); self.assertEqual(rc, 2); self.assertIn("Usage:", out)
        rc, out = run("orari_sovrapposti", "--systemd", "--hours", "5", env=env)
        self.assertEqual(rc, 1, out); self.assertIn("a + b", out); self.assertIn("c.service", out)       # c: duration unknown, left out
    def test_exclusive_counts_every_overlap(self):
        self.table(("backup", 10000, 3600), ("stress", 13540, 600))                                       # 1 minute together: under the 2-minute default
        rc, out = run("orari_sovrapposti", "--table", self.tab); self.assertEqual(rc, 0, out)
        rc, out = run("orari_sovrapposti", "--table", self.tab, "--exclusive", "stress")
        self.assertEqual(rc, 1, out); self.assertIn("EXCLUSIVE", out); self.assertIn("1.0 min together", out)
        self.table(("backup", 10000, 3600), ("stress", 13570, 600))                                       # half a minute: still said as 0.5, not 0
        rc, out = run("orari_sovrapposti", "--table", self.tab, "--exclusive", "stress"); self.assertEqual(rc, 1, out); self.assertIn("0.5 min together", out)
        self.table(("backup", 10000, 3600), ("stress", 13600, 600))                                       # touching, not overlapping
        self.assertEqual(run("orari_sovrapposti", "--table", self.tab, "--exclusive", "stress")[0], 0)
if __name__ == "__main__": unittest.main()
