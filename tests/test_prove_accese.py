import os, shutil, subprocess, sys, tempfile, time, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def run(tool, *args, env=None, inp=None):
    e = dict(os.environ); e.update(env or {})
    r = subprocess.run([sys.executable, os.path.join(ROOT, tool), *args], capture_output=True, text=True, env=e, input=inp, timeout=60)
    return r.returncode, r.stdout + r.stderr

class T(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, self.d, True); self.b = os.path.join(self.d, "bin"); os.mkdir(self.b)
        open(os.path.join(self.b, "systemctl"), "w").write('#!/bin/sh\necho "$*" >> "$FAKE_DIR/chiamate"\ncase "$1" in\n list-units) cat "$FAKE_DIR/units";;\n show) cat "$FAKE_DIR/show_$2";;\nesac\n')
        os.chmod(os.path.join(self.b, "systemctl"), 0o755)
    def unit(self, name, hours, fragment="/run/systemd/transient/%s", triggered=""):
        mono = time.clock_gettime(time.CLOCK_MONOTONIC) - hours * 3600
        open(os.path.join(self.d, "units"), "a").write("%s loaded active running something\n" % name)
        open(os.path.join(self.d, "show_" + name), "w").write("FragmentPath=%s\nTriggeredBy=%s\nActiveEnterTimestampMonotonic=%d\nActiveEnterTimestamp=some day\nDescription=a test\n" % (
            fragment % name if "%s" in fragment else fragment, triggered, int(mono * 1e6)))
    def go(self, *a):
        return run("prove_accese", "--systemd", *a, env={"PATH": self.b + ":" + os.environ["PATH"], "FAKE_DIR": self.d})
    def test_forgotten_test_service_found(self):
        self.unit("run-test-copy.service", 3); self.unit("other.service", 5)
        rc, out = self.go(); self.assertEqual(rc, 1, out); self.assertIn("run-test-copy.service", out); self.assertNotIn("other.service", out)
    def test_silent_cases(self):
        self.unit("fresh-test.service", 0.2)                                            # running only 12 minutes
        self.unit("timer-test.service", 5, triggered="timer-test.timer")                # started by a timer: has its own duration
        self.unit("installed-test.service", 5, fragment="/etc/systemd/system/installed-test.service")   # not transient
        rc, out = self.go(); self.assertEqual(rc, 0, out)
        self.assertEqual(self.go("--hours", "0.1")[0], 1)                               # with a shorter limit the fresh one counts
    def test_nothing_to_judge(self):
        open(os.path.join(self.d, "units"), "w").write("")
        rc, out = self.go(); self.assertEqual(rc, 2, out)
        self.assertEqual(run("prove_accese", "--systemd", env={"PATH": "/nonexistent"})[0], 2)
    def test_words_are_words_not_substrings(self):
        self.unit("tpm-attestation.service", 5); self.unit("fetch-latest.service", 5)                    # «test» only as letters inside another word
        rc, out = self.go(); self.assertEqual(rc, 0, out)
        self.unit("run-test-copy.service", 5); self.unit("scratch_dir@x.service", 5)
        rc, out = self.go(); self.assertEqual(rc, 1, out); self.assertIn("run-test-copy.service", out); self.assertIn("scratch_dir@x.service", out)
        self.assertNotIn("tpm-attestation", out); self.assertNotIn("fetch-latest", out)
    def test_no_arguments_prints_help_and_calls_nothing(self):
        self.unit("run-test-copy.service", 3)
        env = {"PATH": self.b + ":" + os.environ["PATH"], "FAKE_DIR": self.d}
        for args in ((), ("--hours", "1")):
            rc, out = run("prove_accese", *args, env=env); self.assertEqual(rc, 2, out); self.assertIn("Usage:", out)
        self.assertFalse(os.path.exists(os.path.join(self.d, "chiamate")))
if __name__ == "__main__": unittest.main()
