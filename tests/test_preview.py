from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch
from zipfile import ZipFile

import pypdfium2 as pdfium

from partab import handler, preview


class PreviewTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        change = patch.object(preview, "UPLOAD_DIR", self.root)
        change.start()
        self.addCleanup(change.stop)

    def get(self, name, headers=None, allowed=True):
        req = handler.Handler.__new__(handler.Handler)
        req.path = "/preview/" + name
        req.headers = headers or {}
        req.wfile = BytesIO()
        req._security_allows_request = Mock(return_value=allowed)
        req.send_response = Mock()
        req.end_headers = Mock()
        self.headers = {}
        req.send_header = self.headers.__setitem__
        req.do_GET()
        req.send_response.assert_called_once()
        self.status = req.send_response.call_args.args[0]
        return req.wfile.getvalue()

    def test_approval_and_paths(self):
        (self.root / "private.txt").write_bytes(b"private")
        self.get("private.txt", allowed=False)
        self.assertEqual(self.status, 403)
        for path in ["..%2Fprivate.txt", "..%5Cprivate.txt", "missing.jpg", "foo%00.txt"]:
            self.get(path)
            self.assertEqual(self.status, 404)
        (self.root / "file.exe").touch()
        self.get("file.exe")
        self.assertEqual(self.status, 415)

    def test_text_is_inert_and_bounded(self):
        (self.root / "a b.HTML").write_bytes(b"<b>test</b>" + b"x" * 80000)
        data = self.get("a%20b.HTML")
        self.assertTrue(data.startswith(b"<b>test</b>"))
        self.assertLess(len(data), 66000)
        self.assertEqual(self.headers["Content-Type"], "text/plain; charset=utf-8")
        self.assertEqual(self.headers["X-Content-Type-Options"], "nosniff")

    def test_streams_and_ranges(self):
        for ext, mime in [("png", "image/png"), ("mp4", "video/mp4"), ("mp3", "audio/mpeg"),
                          ("MKV", "video/x-matroska"), ("avi", "video/x-msvideo"),
                          ("m4v", "video/mp4"), ("ogv", "video/ogg")]:
            name = "test." + ext
            self.assertEqual(preview.preview_kind(self.root / name), mime.split("/")[0])
            (self.root / name).write_bytes(b"0123456789")
            self.assertEqual(self.get(name), b"0123456789")
            self.assertEqual(self.headers["Content-Type"], mime)
            self.assertEqual(self.get(name, {"Range": "bytes=1-3"}), b"123")
            self.assertEqual(self.status, 206)
            self.assertEqual(self.headers["Content-Range"], "bytes 1-3/10")
            self.assertEqual(self.get(name, {"Range": "bytes=-2"}), b"89")
            self.assertEqual(self.get(name, {"Range": "bytes=7-"}), b"789")
            self.get(name, {"Range": "bytes=10-"})
            self.assertEqual(self.status, 416)

    def test_pdf_pages(self):
        with pdfium.PdfDocument.new() as doc:
            doc.new_page(200, 300).close()
            doc.new_page(300, 200).close()
            doc.save(str(self.root / "test.pdf"))
        first = self.get("test.pdf")
        self.assertTrue(first.startswith(b"\x89PNG"))
        self.assertEqual(self.headers["X-Page-Count"], "2")
        self.assertNotEqual(first, self.get("test.pdf?page=2"))
        self.assertEqual(self.status, 200)
        self.get("test.pdf?page=3")
        self.assertEqual(self.status, 422)

    def test_office_excerpts(self):
        for ext, member, xml in [
            ("docx", "word/document.xml", "<p><t>Hello</t></p>"),
            ("pptx", "ppt/slides/slide1.xml", "<p><t>Hello</t></p>"),
            ("xlsx", "xl/worksheets/sheet1.xml", "<row><c><v>Hello</v></c></row>"),
        ]:
            with ZipFile(self.root / ("test." + ext), "w") as archive:
                archive.writestr(member, '<root xmlns="urn:test">' + xml + '</root>')
            self.assertIn(b"Hello", self.get("test." + ext))
        (self.root / "broken.docx").write_bytes(b"bad")
        self.get("broken.docx")
        self.assertEqual(self.status, 422)
