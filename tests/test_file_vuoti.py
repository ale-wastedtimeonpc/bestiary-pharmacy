import os, shutil, subprocess, sys, tempfile, time, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def run(tool, *args, env=None, inp=None):
    e = dict(os.environ); e.update(env or {})
    r = subprocess.run([sys.executable, os.path.join(ROOT, tool), *args], capture_output=True, text=True, env=e, input=inp, timeout=60)
    return r.returncode, r.stdout + r.stderr

class T(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, self.d, True)
    def mk(self, name, size, age_min):
        p = os.path.join(self.d, name)
        open(p, "w").write("x" * size)
        t = time.time() - age_min * 60; os.utime(p, (t, t)); return p
    def test_finds_the_empty_and_still_one(self):
        self.mk("RESULT_1.md", 0, 60); self.mk("RESULT_2.md", 50, 60)
        rc, out = run("file_vuoti", self.d, "--prefix", "RESULT_")
        self.assertEqual(rc, 1, out); self.assertIn("RESULT_1.md", out); self.assertNotIn("RESULT_2.md'", out)
    def test_silent_on_copies_and_fresh_files(self):
        self.mk("RESULT_2.md", 50, 60); self.mk("RESULT_2.md.bak_20261122", 0, 60); self.mk("RESULT_3.md", 0, 1)
        rc, out = run("file_vuoti", self.d, "--prefix", "RESULT_")
        self.assertEqual(rc, 0, out); self.assertIn("copies skipped: 1", out)
    def test_nothing_checked_is_not_all_fine(self):
        self.mk("RESULT_3.md", 0, 1)           # only a fresh empty file: nothing could be judged
        rc, out = run("file_vuoti", self.d, "--prefix", "RESULT_")
        self.assertEqual(rc, 2, out)
        self.assertEqual(run("file_vuoti", self.d, "--prefix", "RESULT_", "--empty-ok")[0], 0)
    def test_bad_input(self):
        self.assertEqual(run("file_vuoti", os.path.join(self.d, "nope"))[0], 2)
        rc, out = run("file_vuoti"); self.assertEqual(rc, 2); self.assertIn("Usage:", out)
if __name__ == "__main__": unittest.main()
