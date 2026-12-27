import unittest
from unittest.mock import Mock, patch

from partab import handler


@patch.object(handler.state, "ip", "192.168.1.8")
@patch.object(handler.state, "port", 8889)
class OpenUploadsTests(unittest.TestCase):
    def setUp(self):
        self.req = handler.Handler.__new__(handler.Handler)
        self.req.client_address = ("127.0.0.1", 50000)
        self.req.path = "/api/system/open-uploads?path=ignored"
        self.req.headers = {
            "Host": "localhost:8889",
            "Origin": "http://localhost:8889",
            "X-ParTab-Host-Action": "open-uploads",
        }
        self.req._respond_json = Mock()

    @patch.object(handler.sys, "platform", "win32")
    @patch.object(handler.os, "startfile", create=True)
    def test_windows_opens_only_uploads(self, start):
        self.req.do_POST()
        start.assert_called_once_with(str(handler.UPLOAD_DIR), "explore")
        self.req._respond_json.assert_called_once_with(200, {"ok": True, "explorer": True})

    @patch.object(handler.sys, "platform", "linux")
    @patch.object(handler.subprocess, "run")
    def test_lan_host_and_opener_failure(self, run):
        self.req.client_address = ("192.168.1.8", 50000)
        self.req.headers.update(Host="192.168.1.8:8889", Origin="http://192.168.1.8:8889")
        run.side_effect = OSError()
        self.req.do_POST()
        run.assert_called_once_with(["xdg-open", str(handler.UPLOAD_DIR)], check=True, timeout=10)
        self.req._respond_json.assert_called_once_with(500, {"error": "open_failed"})

    @patch.object(handler.sys, "platform", "win32")
    @patch.object(handler.os, "startfile", create=True)
    def test_remote_and_invalid_requests_denied(self, start):
        for key in self.req.headers.copy():
            with patch.dict(self.req.headers, {key: "invalid"}):
                self.req.do_POST()
                self.assertEqual(self.req._respond_json.call_args.args[0], 403)
        self.req.client_address = ("192.168.1.9", 50000)
        self.assertFalse(self.req._can_open_uploads())
        self.req.do_POST()
        self.assertEqual(self.req._respond_json.call_args.args[0], 403)
        start.assert_not_called()
