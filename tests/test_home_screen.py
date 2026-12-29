from io import BytesIO
import json
import unittest
from unittest.mock import Mock

from PIL import Image

from partab.handler import Handler


class HomeScreenTests(unittest.TestCase):
    def get(self, path, status=200):
        req = Handler.__new__(Handler)
        req.path = path
        req.headers = {}
        req.wfile = BytesIO()
        req._security_allows_request = Mock(return_value=False)
        req.send_response = Mock()
        req.end_headers = Mock()
        headers = {}
        req.send_header = headers.__setitem__
        req.do_GET()
        req.send_response.assert_called_once_with(status)
        return headers["Content-Type"], req.wfile.getvalue()

    def test_installer_assets_without_session(self):
        mime, data = self.get("/manifest.webmanifest")
        self.assertEqual(mime, "application/manifest+json")
        manifest = json.loads(data)
        self.assertEqual(manifest["start_url"], "/")
        self.assertEqual(manifest["display"], "standalone")
        self.assertEqual([i["sizes"] for i in manifest["icons"]], ["192x192", "512x512"])
        for icon in manifest["icons"] + [{"src": "/assets/icon-180.png", "sizes": "180x180"}]:
            mime, data = self.get(icon["src"])
            self.assertEqual(mime, "image/png")
            with Image.open(BytesIO(data)) as image:
                self.assertEqual(image.size, tuple(map(int, icon["sizes"].split("x"))))
        for path in ("/api/files", "/download/test.pdf", "/assets/icon-999.png"):
            self.get(path, 403)
