import os, shutil, subprocess, sys, tempfile, time, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def run(tool, *args, env=None, inp=None):
    e = dict(os.environ); e.update(env or {})
    r = subprocess.run([sys.executable, os.path.join(ROOT, tool), *args], capture_output=True, text=True, env=e, input=inp, timeout=60)
    return r.returncode, r.stdout + r.stderr

import json
class T(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, self.d, True); self.cases = os.path.join(self.d, "cases.txt")
        self.empty = os.path.join(self.d, "empty"); os.mkdir(self.empty)
        open(self.cases, "w").write("# demo\n+ the secret is under the mat\n+ keep it SECRET\n- the secretary called twice\n- a secretion of the gland\n")
    def test_new_wrong_case_is_found(self):
        rc, out = run("banco_controesempi", self.cases, "--", "grep", "-qi", "secret")          # substring filter: fires on «secretary» too
        self.assertEqual(rc, 1, out); self.assertIn("the secretary called twice", out)
        self.assertIn("2 wrong", out)
    def test_silent_when_the_filter_is_right(self):
        open(self.cases, "w").write("+ the secret is under the mat\n+ keep it SECRET\n- the secretary called twice\n- a secretion of the gland\n")
        rc, out = run("banco_controesempi", self.cases, "--", "grep", "-qiw", "secret"); self.assertEqual(rc, 0, out)
    def test_baseline_cycle(self):
        base = self.base()
        self.assertEqual(json.load(open(base))["wrong"], ["- a secretion of the gland", "- the secretary called twice"])
        rc, out = run("banco_controesempi", self.cases, "--base", base, "--", "grep", "-qi", "secret"); self.assertEqual(rc, 0, out)   # known: silent
        rc, out = run("banco_controesempi", self.cases, "--base", base, "--", "grep", "-q", "secret"); self.assertEqual(rc, 1, out)   # now «SECRET» no longer fires: new
        self.assertIn("NEW", out); self.assertIn("must trigger and does not", out)
        rc, out = run("banco_controesempi", self.cases, "--base", base, "--", "grep", "-qiw", "secret"); self.assertEqual(rc, 0, out)  # healed
        self.assertIn("healed since the baseline: 2", out)
    def base(self, *filtro):
        # --print-base writes nothing: the baseline is the standard output, saved here by the test (as a user would with > FILE)
        r = subprocess.run([sys.executable, os.path.join(ROOT, "banco_controesempi"), self.cases, "--print-base", "--", *(filtro or ("grep", "-qi", "secret"))],
                           capture_output=True, text=True, cwd=self.empty)
        self.assertEqual(r.returncode, 2, r.stderr); self.assertEqual(os.listdir(self.empty), [])          # it wrote nothing in its folder
        self.assertIn("baseline printed", r.stderr); self.assertNotIn("baseline", r.stdout)
        path = os.path.join(self.d, "base.json"); open(path, "w").write(r.stdout); return path
    def test_base_follows_the_phrase_not_the_position(self):
        base = self.base()
        open(self.cases, "w").write("+ the secret is under the mat\n+ keep it SECRET\n- the secretary called twice\n- a secretion of the gland\n")
        # a NEW wrong case at the position of a known one: the secretary line is replaced by another phrase the filter also gets wrong
        open(self.cases, "w").write("+ the secret is under the mat\n+ keep it SECRET\n- secretive behaviour\n- a secretion of the gland\n")
        rc, out = run("banco_controesempi", self.cases, "--base", base, "--", "grep", "-qi", "secret")
        self.assertEqual(rc, 1, out); self.assertIn("NEW", out); self.assertIn("secretive behaviour", out); self.assertNotIn("KNOWN", out)
        # a case added at the top does not swap the labels: the old wrong ones stay known
        open(self.cases, "w").write("- a harmless line\n+ the secret is under the mat\n+ keep it SECRET\n- the secretary called twice\n- a secretion of the gland\n")
        rc, out = run("banco_controesempi", self.cases, "--base", base, "--", "grep", "-qi", "secret"); self.assertEqual(rc, 0, out)
        rc, out = run("banco_controesempi", self.cases, "--base", base, "--all", "--", "grep", "-qi", "secret")
        self.assertIn("KNOWN WRONG  must NOT trigger and does: the secretary called twice", out); self.assertNotIn("NEW", out)
    def test_cannot_judge(self):
        self.assertEqual(run("banco_controesempi", self.cases, "--", "sh", "-c", "exit 3")[0], 2)          # broken filter
        self.assertEqual(run("banco_controesempi", self.cases, "--", "/nonexistent/filter")[0], 2)
        self.assertEqual(run("banco_controesempi", self.cases, "--base", os.path.join(self.d, "nope"), "--", "true")[0], 2)
        open(self.cases, "w").write("# no cases\n"); self.assertEqual(run("banco_controesempi", self.cases, "--", "true")[0], 2)
        rc, out = run("banco_controesempi"); self.assertEqual(rc, 2); self.assertIn("Usage:", out)
if __name__ == "__main__": unittest.main()
