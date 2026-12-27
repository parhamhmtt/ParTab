import subprocess
import unittest
from unittest.mock import Mock, patch

from partab import handler


class FirewallTests(unittest.TestCase):
    def setUp(self):
        self.request = handler.Handler.__new__(handler.Handler)
        self.request.client_address = ("127.0.0.1", 50000)
        self.request.headers = {
            "Host": "localhost:9876",
            "Origin": "http://localhost:9876",
            "X-ParTab-Host-Action": "firewall",
        }
        self.request._respond_json = Mock()
        for target, name, value in [(handler.state, "port", 9876), (handler.sys, "platform", "win32")]:
            change = patch.object(target, name, value)
            change.start()
            self.addCleanup(change.stop)

    @patch("partab.handler.run_firewall_rule")
    def test_denied(self, run):
        for key in list(self.request.headers):
            with patch.dict(self.request.headers, {key: "invalid"}):
                self.request._api_firewall()
                self.assertEqual(self.request._respond_json.call_args.args[0], 403)
        with patch.object(handler.sys, "platform", "linux"):
            self.request._api_firewall()
        self.request.client_address = ("192.168.1.50", 50000)
        self.request._api_firewall()
        run.assert_not_called()

    @patch("partab.handler.run_firewall_rule")
    def test_result(self, run):
        run.side_effect = [True, False, subprocess.TimeoutExpired("powershell", 120), OSError()]
        for expected in [200, 500, 500, 500]:
            self.request._api_firewall()
            self.assertEqual(self.request._respond_json.call_args.args[0], expected)
        with handler.FIREWALL_LOCK:
            self.request._api_firewall()
            self.assertEqual(self.request._respond_json.call_args.args[0], 409)

    @patch.dict("os.environ", {"SystemRoot": "C:/Windows"})
    @patch("partab.handler.subprocess.run")
    def test_fixed_command(self, run):
        run.return_value.returncode = 0
        self.assertTrue(handler.run_firewall_rule())
        script = run.call_args.args[0][-1]
        self.assertIn("localport=9876 profile=private remoteip=LocalSubnet", script)
        self.assertIn("-Verb RunAs", script)
        self.assertIn("exit $proc.ExitCode", script)
