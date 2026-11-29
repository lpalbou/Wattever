import socket
import threading
import unittest
import urllib.request
from unittest.mock import patch

from wattever import keepawake, localnet, server


class LocalNetTests(unittest.TestCase):
    def test_local_hosts(self):
        for host in ("localhost", "127.0.0.1", "::1", "[::1]", "192.168.1.20", "10.0.0.5", "172.20.3.4", "my-pc", "box.local"):
            self.assertTrue(localnet.is_local_host(host), host)
        for host in ("api.openai.com", "8.8.8.8", "", None):
            self.assertFalse(localnet.is_local_host(host), host)

    def test_proxy_skipped_for_local_hosts_only(self):
        handler = localnet.LocalProxyBypass({"http": "http://proxy.example:3128"})
        local = urllib.request.Request("http://127.0.0.1:1234/v1/models")
        self.assertIsNone(handler.proxy_open(local, "http://proxy.example:3128", "http"))
        remote = urllib.request.Request("http://api.example.com/v1/models")
        handler.proxy_open(remote, "http://proxy.example:3128", "http")
        self.assertEqual(remote.host, "proxy.example:3128")

    def test_windows_localhost_goes_to_ipv4_listener(self):
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0)); listener.listen(1)
            port = listener.getsockname()[1]
            handler = localnet.WindowsLocalhost()
            req = urllib.request.Request("http://localhost:%d/v1/models" % port)
            with patch.object(localnet.WindowsLocalhost, "windows", False):
                self.assertEqual(handler.http_request(req).full_url, "http://localhost:%d/v1/models" % port)
            with patch.object(localnet.WindowsLocalhost, "windows", True):
                out = handler.http_request(urllib.request.Request("http://localhost:%d/v1/models" % port))
            self.assertEqual(out.full_url, "http://127.0.0.1:%d/v1/models" % port)
            self.assertEqual(out.unredirected_hdrs.get("Host"), "localhost:%d" % port)


class KeepAwakeTests(unittest.TestCase):
    def test_holds_only_while_busy(self):
        busy = {"value": True}
        awake = keepawake.KeepAwake(lambda: busy["value"], interval_s=0.01)
        calls = []
        with patch.object(keepawake.sys, "platform", "darwin"), \
                patch.object(keepawake.KeepAwake, "_hold", lambda self: (calls.append("hold"), setattr(self, "active", True))), \
                patch.object(keepawake.KeepAwake, "_release", lambda self: (calls.append("release") if self.active else None, setattr(self, "active", False))):
            awake.start()
            for _ in range(200):
                if "hold" in calls: break
                threading.Event().wait(0.01)
            busy["value"] = False
            for _ in range(200):
                if "release" in calls: break
                threading.Event().wait(0.01)
            awake.stop()
        self.assertEqual(calls[:2], ["hold", "release"])

    def test_failing_probe_does_not_hold(self):
        awake = keepawake.KeepAwake(lambda: 1 / 0)
        with patch.object(keepawake.KeepAwake, "_hold") as hold:
            awake.stop_event.set(); awake._loop()
        hold.assert_not_called()


class PortTests(unittest.TestCase):
    def test_find_port_skips_ports_that_cannot_be_bound(self):
        with socket.socket() as taken:
            taken.bind(("127.0.0.1", 0)); taken.listen(1)
            start = taken.getsockname()[1]
            self.assertNotEqual(server.find_port(start, tries=5), start)


if __name__ == "__main__":
    unittest.main()


class ActivityTests(unittest.TestCase):
    def test_reports_other_busy_helpers(self):
        busy = {"port": 8716, "kind": "capability", "model": "m", "suite_id": "s", "done": 1, "total": 2}
        with patch.object(server, "_helper_activity", side_effect=lambda port: busy if port == 8716 else None):
            out = server.activity(8713)
        self.assertTrue(out["busy"]); self.assertEqual(out["other_helpers"], [busy]); self.assertIsNone(out["here"])
        with patch.object(server, "_helper_activity", return_value=None):
            self.assertFalse(server.activity(8713)["busy"])
