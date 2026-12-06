"""Smoke-Test: startet die App wirklich (uvicorn) und fragt sie per HTTP ab."""
import base64
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PW = "testpasswort123"


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def req(url, auth=True, data=None, headers=None):
    h = dict(headers or {})
    if auth:
        h["Authorization"] = "Basic " + base64.b64encode(f"x:{PW}".encode()).decode()
    r = urllib.request.Request(url, data=data, headers=h)

    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k):
            return None
    try:
        with urllib.request.build_opener(NoRedirect).open(r, timeout=10) as resp:
            return resp.status, resp.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()


class AppTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.port = free_port()
        env = dict(os.environ, APP_PASSWORD=PW, DB_PATH=os.path.join(cls.tmp.name, "t.db"))
        cls.proc = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(cls.port), "--log-level", "warning"],
            cwd=ROOT, env=env)
        cls.base = f"http://127.0.0.1:{cls.port}"
        for _ in range(50):
            try:
                if req(cls.base + "/health", auth=False)[0] == 200:
                    return
            except Exception:
                time.sleep(0.2)
        raise RuntimeError("Server startet nicht")

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate()
        cls.proc.wait(timeout=10)
        cls.tmp.cleanup()

    def test_auth(self):
        self.assertEqual(req(self.base + "/health", auth=False)[0], 200)
        self.assertEqual(req(self.base + "/", auth=False)[0], 401)
        bad = {"Authorization": "Basic " + base64.b64encode(b"x:falsch").decode()}
        self.assertEqual(req(self.base + "/", auth=False, headers=bad)[0], 401)
        self.assertEqual(req(self.base + "/")[0], 200)

    def test_pages(self):
        code, body = req(self.base + "/")
        self.assertIn("Beispieldaten", body)
        self.assertIn("72%", body)
        code, body = req(self.base + "/aktivitaeten")
        self.assertEqual(code, 200)
        self.assertIn("Joggen", body)
        code, body = req(self.base + "/static/style.css")
        self.assertEqual(code, 200)

    def test_journal_toggle(self):
        form = b"item=alkohol"
        self.assertEqual(req(self.base + "/journal", data=form)[0], 303)
        self.assertIn("✓ Alkohol", req(self.base + "/")[1])
        req(self.base + "/journal", data=form)
        self.assertNotIn("✓ Alkohol", req(self.base + "/")[1])
        self.assertEqual(req(self.base + "/journal", data=b"item=unsinn")[0], 400)
        fremd = {"Origin": "http://boese.example"}
        self.assertEqual(req(self.base + "/journal", data=form, headers=fremd)[0], 403)

    def test_plan(self):
        code, body = req(self.base + "/plan")
        self.assertEqual(code, 200)
        self.assertIn("Woche 1", body)
        self.assertIn("Warum:", body)
        self.assertIn("sehr ehrgeizig", body)
        self.assertIn("Halbmarathon", body)
        # Eingaben werden geprüft
        for q in ("datum=quatsch", "ziel=abc", "ziel=0:30:00", "datum=2000-01-02", "datum=2099-01-04"):
            code, body = req(self.base + "/plan?" + q)
            self.assertEqual(code, 200, q)
            self.assertIn('role="alert"', body, q)
        # kein Sonntag
        code, body = req(self.base + "/plan?datum=2027-04-12")
        self.assertIn("Sonntag", body)
        # HTML-Einschleusung wird maskiert
        code, body = req(self.base + "/plan?ziel=%3Cscript%3E")
        self.assertNotIn("<script>", body)


class StartupTest(unittest.TestCase):
    def run_import(self, **extra):
        env = {k: v for k, v in os.environ.items() if not k.startswith("APP_")}
        env.update(extra)
        return subprocess.run([sys.executable, "-c", "import app.main"], cwd=ROOT, env=env,
                              capture_output=True, text=True)

    def test_refuses_without_password(self):
        r = self.run_import()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("APP_PASSWORD", r.stderr)

    def test_short_password_refused(self):
        self.assertNotEqual(self.run_import(APP_PASSWORD="kurz").returncode, 0)

    def test_open_mode_only_when_explicit(self):
        self.assertEqual(self.run_import(APP_ALLOW_OPEN="1").returncode, 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
