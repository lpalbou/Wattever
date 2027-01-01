import os
import shutil
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from types import SimpleNamespace
from unittest.mock import patch

from wattever import server


class StaticPathGuardTests(unittest.TestCase):
    """The static file handler must serve only files inside the web folder: a sibling folder whose name
    begins with the web folder's name passed the old prefix check."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = temp.name
        web = os.path.join(root, "web")
        os.makedirs(web)
        with open(os.path.join(web, "ok.js"), "w", encoding="utf-8") as handle:
            handle.write("window.ok = true;\n")
        sibling = os.path.join(root, "web_evil")
        os.makedirs(sibling)
        with open(os.path.join(sibling, "secret.js"), "w", encoding="utf-8") as handle:
            handle.write("window.secret = true;\n")
        with open(os.path.join(root, "outside.txt"), "w", encoding="utf-8") as handle:
            handle.write("outside\n")
        for owner, key, value in ((server, "WEB_DIR", web),
                                  (server, "_other_helper_running", lambda port: False),
                                  (server, "BENCH", SimpleNamespace(running=False))):
            active = patch.object(owner, key, value)
            active.start()
            self.addCleanup(active.stop)
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.addCleanup(self.httpd.server_close)
        self.addCleanup(self.httpd.shutdown)
        self.base = "http://127.0.0.1:%d" % self.httpd.server_port

    def status(self, path):
        try:
            with urllib.request.urlopen(self.base + path, timeout=5) as response:
                return response.status, response.read()
        except urllib.error.HTTPError as error:
            return error.code, b""

    def test_file_inside_web_is_served(self):
        status, body = self.status("/static/ok.js")
        self.assertEqual(status, 200)
        self.assertIn(b"window.ok", body)

    def test_sibling_folder_with_web_prefix_is_refused(self):
        status, body = self.status("/static/../web_evil/secret.js")
        self.assertEqual(status, 404)
        self.assertNotIn(b"secret", body)

    def test_parent_directory_is_refused(self):
        status, body = self.status("/static/../outside.txt")
        self.assertEqual(status, 404)
        self.assertNotIn(b"outside", body)

    def test_backslash_escape_is_refused(self):
        status, body = self.status("/static/..%5Cweb_evil%5Csecret.js")
        self.assertEqual(status, 404)
        self.assertNotIn(b"secret", body)


if __name__ == "__main__":
    unittest.main()
