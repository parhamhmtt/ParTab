import http.client
import json
from pathlib import Path
import socket
import tempfile
import threading
import unittest
from unittest.mock import patch

from partab import handler, transfers


class ResumeTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.enterContext(patch.multiple(transfers, UPLOAD_DIR=self.root,
                                         TRANSFER_DIR=self.root / "sessions"))
        self.enterContext(patch.object(transfers, "upload_manager", transfers.ResumableUploadManager()))
        server = handler.http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler.Handler)
        self.addCleanup(server.server_close)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        self.address = server.server_address
        self.headers = {"X-Upload-Key": "a" * 32, "X-ParTab-Transfer-ID": "test"}

    def post(self, action, body=b"", expected=200, **headers):
        conn = http.client.HTTPConnection(*self.address, timeout=5)
        try:
            conn.request("POST", "/api/uploads/" + action, body, self.headers | headers)
            if expected is None:
                conn.sock.shutdown(socket.SHUT_WR)
                self.assertEqual(conn.sock.recv(1), b"")
                return
            response = conn.getresponse()
            self.assertEqual(response.status, expected)
            return json.loads(response.read())
        finally:
            conn.close()

    def test_disconnect_restart_and_repeat_completion(self):
        info = self.post("init", json.dumps({"name": "sample.bin", "size": 6}))
        self.headers["X-Upload-ID"] = info["upload_id"]
        self.headers["X-Upload-Offset"] = "0"
        self.post("chunk", b"abc", None, **{"Content-Length": "6"})
        self.assertFalse((self.root / "sample.bin").exists())
        transfers.upload_manager = transfers.ResumableUploadManager()
        self.post("status", expected=403, **{"X-Upload-Key": "b" * 32})
        self.assertEqual(self.post("status")["offset"], 3)
        self.post("complete", expected=409)
        self.post("chunk", b"abc", 409)
        self.post("chunk", b"def", **{"X-Upload-Offset": "3"})
        self.assertTrue(self.post("complete")["complete"])
        self.assertTrue(self.post("status")["complete"])
        self.assertEqual(self.post("complete")["name"], "sample.bin")
        self.assertEqual((self.root / "sample.bin").read_bytes(), b"abcdef")
        self.assertEqual(len(list(self.root.glob("*.bin"))), 1)

    def test_empty_file_and_collision(self):
        (self.root / "empty").write_bytes(b"existing")
        info = self.post("init", b'{"name":"empty","size":0}')
        self.headers["X-Upload-ID"] = info["upload_id"]
        self.assertEqual(self.post("complete")["name"], "empty_1")
        self.assertEqual((self.root / "empty").read_bytes(), b"existing")
        self.assertEqual((self.root / "empty_1").read_bytes(), b"")
