import unittest
from unittest.mock import Mock, patch

from partab import handler, windows_folder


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
    @patch.object(handler, "open_windows_folder")
    def test_windows_opens_only_uploads(self, start):
        self.req.do_POST()
        start.assert_called_once_with(handler.UPLOAD_DIR)
        self.req._respond_json.assert_called_once_with(200, {"ok": True})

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
    @patch.object(handler, "open_windows_folder")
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


class ExplorerTests(unittest.TestCase):
    def test_restore_then_focus(self):
        api = Mock()
        api.IsIconic.side_effect = [True, False]
        windows_folder._activate(api, 42)
        api.ShowWindowAsync.assert_called_once_with(42, 9)
        api.SetForegroundWindow.assert_called_once_with(42)
        api.SetWindowPos.assert_not_called()

    def test_visible_window_and_focus_denied(self):
        api = Mock()
        api.IsIconic.return_value = False
        api.SetForegroundWindow.return_value = False
        windows_folder._activate(api, 42)
        api.ShowWindowAsync.assert_not_called()
        api.SetWindowPos.assert_called_once_with(42, 0, 0, 0, 0, 0, 0x4043)

    def test_no_matching_folder(self):
        api = Mock()
        windows_folder._activate(api, 0)
        self.assertFalse(api.mock_calls)

    @patch.object(windows_folder, "_explorer_handle", side_effect=OSError())
    @patch.object(windows_folder.os, "startfile", create=True)
    def test_open_when_lookup_unavailable(self, start, lookup):
        windows_folder.open_windows_folder(handler.UPLOAD_DIR)
        start.assert_called_once_with(str(handler.UPLOAD_DIR), "explore", show_cmd=1)
