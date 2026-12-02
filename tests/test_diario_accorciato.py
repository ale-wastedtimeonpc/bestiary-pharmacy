import json, os, shutil, subprocess, sys, tempfile, time, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def run(tool, *args, env=None, inp=None):
    e = dict(os.environ); e.update(env or {})
    r = subprocess.run([sys.executable, os.path.join(ROOT, tool), *args], capture_output=True, text=True, env=e, input=inp, timeout=60)
    return r.returncode, r.stdout + r.stderr

FAKE = """#!/bin/sh
case "$*" in
  *list-boots*) echo "[{\\"first_entry\\": $FAKE_OLDEST}]" ;;
  *disk-usage*) echo "Archived and active journals take up $FAKE_USED in the file system." ;;
esac
"""
class T(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, self.d, True); self.base = os.path.join(self.d, "base.json")
        os.mkdir(os.path.join(self.d, "bin")); f = os.path.join(self.d, "bin", "journalctl")
        open(f, "w").write(FAKE); os.chmod(f, 0o755)
    def go(self, oldest_s, used, *extra):
        env = {"PATH": os.path.join(self.d, "bin") + ":" + os.environ["PATH"], "FAKE_OLDEST": str(oldest_s * 1000000), "FAKE_USED": used}
        return run("diario_accorciato", self.base, "--conf", os.path.join(self.d, "none.conf"), *extra, env=env)
    def env(self, oldest_s, used):
        return dict(os.environ, PATH=os.path.join(self.d, "bin") + ":" + os.environ["PATH"], FAKE_OLDEST=str(oldest_s * 1000000), FAKE_USED=used)
    def record(self, oldest_s, used):
        # --record writes nothing: the baseline is the standard output, saved here by the test (as a user would with > FILE)
        empty = os.path.join(self.d, "empty"); os.makedirs(empty, exist_ok=True)
        r = subprocess.run([sys.executable, os.path.join(ROOT, "diario_accorciato"), "--record", "--conf", os.path.join(self.d, "none.conf")],
                           capture_output=True, text=True, env=self.env(oldest_s, used), cwd=empty)
        self.assertEqual(r.returncode, 2, r.stderr); self.assertEqual(os.listdir(empty), [])                # nothing written in its folder
        self.assertIn("baseline printed", r.stderr); self.assertIn("oldest entry", r.stderr); self.assertEqual(sorted(json.loads(r.stdout)), ["quando", "uso", "vecchia"])
        open(self.base, "w").write(r.stdout)
    def test_record_refuses_a_file_and_bad_cap_is_said(self):
        rc, out = run("diario_accorciato", self.base, "--record"); self.assertEqual(rc, 2, out); self.assertFalse(os.path.exists(self.base)); self.assertIn("--record >", out)
        rc, out = self.go(1700000000, "2.0G", "--cap", "foo"); self.assertEqual(rc, 2, out); self.assertIn("bad value for --cap", out)
        rc, out = run("diario_accorciato", "--conf", "x"); self.assertEqual(rc, 2, out); self.assertIn("Usage:", out)
    def test_cycle(self):
        t0 = 1700000000
        self.record(t0, "2.0G")
        rc, out = self.go(t0, "2.1G", "--cap", "3G"); self.assertEqual(rc, 0, out)                   # nothing lost
        rc, out = self.go(t0 + 86400, "2.2G", "--cap", "3G"); self.assertEqual(rc, 1, out)           # oldest moved, far from the limit... 2.2/3 = 73 %
        self.assertIn("SHORTENED", out)
        rc, out = self.go(t0 + 86400, "2.8G", "--cap", "3G"); self.assertEqual(rc, 0, out)           # at the limit: normal rotation
        self.assertIn("normal rotation", out)
        rc, out = self.go(t0, "1.0G", "--cap", "3G"); self.assertEqual(rc, 1, out)                   # space used fell by half
        rc, out = self.go(t0 + 86400, "2.2G"); self.assertEqual(rc, 2, out)                          # limit unknown: cannot tell
    def test_no_baseline_and_no_journal(self):
        rc, out = self.go(1700000000, "2.0G"); self.assertEqual(rc, 2, out); self.assertIn("--record", out)
        env = {"PATH": os.path.join(self.d, "empty")}                                                # no journalctl at all
        rc, out = run("diario_accorciato", self.base, env=dict(env, PATH="/nonexistent")); self.assertEqual(rc, 2, out)
if __name__ == "__main__": unittest.main()
