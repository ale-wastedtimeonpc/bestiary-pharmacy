import os, subprocess, sys, tempfile, time, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def run(tool, *args, env=None, inp=None):
    e = dict(os.environ); e.update(env or {})
    r = subprocess.run([sys.executable, os.path.join(ROOT, tool), *args], capture_output=True, text=True, env=e, input=inp, timeout=60)
    return r.returncode, r.stdout + r.stderr

import http.server, json, threading
SEEN = []
class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        SEEN.append(self.headers.get("api-key"))
        if self.path == "/collections": res = {"collections": [{"name": "docs_v2"}, {"name": "plain"}]}
        elif self.path == "/aliases": res = {"aliases": [{"alias_name": "docs", "collection_name": "docs_v2"}]}
        else: self.send_error(404); return
        body = json.dumps({"result": res, "status": "ok"}).encode()
        self.send_response(200); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
    def log_message(self, *a): pass
SEEN_B = []
class B(http.server.BaseHTTPRequestHandler):      # «another address» that a redirect would send the key to
    def do_GET(self):
        SEEN_B.append(self.headers.get("api-key")); self.send_error(404)
    def log_message(self, *a): pass
class T(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = http.server.HTTPServer(("127.0.0.1", 0), H); cls.url = "http://127.0.0.1:%d" % cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.srv_b = http.server.HTTPServer(("127.0.0.1", 0), B); cls.url_b = "http://127.0.0.1:%d" % cls.srv_b.server_address[1]
        threading.Thread(target=cls.srv_b.serve_forever, daemon=True).start()
        cls.srv_r = http.server.HTTPServer(("127.0.0.1", 0), type("R", (http.server.BaseHTTPRequestHandler,), {
            "do_GET": lambda s: (s.send_response(302), s.send_header("Location", cls.url_b + s.path), s.send_header("Content-Length", "0"), s.end_headers()),
            "log_message": lambda s, *a: None}))
        cls.url_r = "http://127.0.0.1:%d" % cls.srv_r.server_address[1]
        threading.Thread(target=cls.srv_r.serve_forever, daemon=True).start()
    @classmethod
    def tearDownClass(cls): cls.srv.shutdown(); cls.srv_b.shutdown(); cls.srv_r.shutdown()
    def test_redirect_is_not_followed_and_the_key_does_not_travel(self):
        rc, out = run("nome_o_alias", self.url_r, "plain", env={"QDRANT_API_KEY": "fake-key-redir"})
        self.assertEqual(rc, 2, out); self.assertNotIn("fake-key-redir", SEEN_B); self.assertEqual(SEEN_B, []); self.assertNotIn("fake-key-redir", out)
    def test_alias_found(self):
        rc, out = run("nome_o_alias", self.url, "plain", "docs"); self.assertEqual(rc, 1, out); self.assertIn("docs  ->  docs_v2", out); self.assertIn("COLLECTION  plain", out)
    def test_real_collections_are_silent(self):
        rc, out = run("nome_o_alias", self.url, "plain", "docs_v2"); self.assertEqual(rc, 0, out)
    def test_cannot_judge(self):
        self.assertEqual(run("nome_o_alias", self.url, "plain", "ghost")[0], 2)                 # a name that is neither
        self.assertEqual(run("nome_o_alias", "http://127.0.0.1:9", "plain")[0], 2)              # nobody there
        self.assertEqual(run("nome_o_alias", "localhost:6333", "plain")[0], 2)                  # not a URL
        rc, out = run("nome_o_alias"); self.assertEqual(rc, 2); self.assertIn("Usage:", out)
    def test_key_goes_in_the_header_and_is_never_printed(self):
        rc, out = run("nome_o_alias", self.url, "plain", env={"QDRANT_API_KEY": "fake-key-123"})
        self.assertEqual(rc, 0, out); self.assertIn("fake-key-123", SEEN); self.assertNotIn("fake-key-123", out)
if __name__ == "__main__": unittest.main()
