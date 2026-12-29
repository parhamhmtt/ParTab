"""Local, read-only previews for uploaded files."""

from io import BytesIO
from pathlib import Path
import re
import threading
import xml.etree.ElementTree as ET
from zipfile import BadZipFile, ZipFile

from .paths import UPLOAD_DIR


MEDIA = {
    ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png",
    ".webp": "image/webp", ".gif": "image/gif", ".avif": "image/avif",
    ".mp4": "video/mp4", ".webm": "video/webm", ".mov": "video/quicktime",
    ".m4v": "video/mp4", ".mkv": "video/x-matroska", ".avi": "video/x-msvideo",
    ".mpg": "video/mpeg", ".mpeg": "video/mpeg", ".ogv": "video/ogg",
    ".3gp": "video/3gpp", ".3g2": "video/3gpp2", ".wmv": "video/x-ms-wmv",
    ".mp3": "audio/mpeg", ".wav": "audio/wav", ".m4a": "audio/mp4",
    ".ogg": "audio/ogg",
}
TEXT = {".txt", ".json", ".py", ".md", ".csv", ".log", ".js", ".css", ".xml", ".html"}
OFFICE = {".docx", ".xlsx", ".pptx"}
TEXT_LIMIT = 65536
PDF_LOCK = threading.Lock()  # PDFium calls cannot overlap, even for different documents.


def preview_kind(path):
    ext = path.suffix.lower()
    if ext in MEDIA:
        return MEDIA[ext].split("/")[0]
    if ext in TEXT or ext in OFFICE:
        return "text"
    return "pdf" if ext == ".pdf" else ""


def _office_text(path):
    """Read a bounded text excerpt without running Office or extracting files."""
    if path.stat().st_size > 32 * 1024 * 1024:
        raise ValueError
    with ZipFile(path) as archive:
        def read_xml(name):
            info = archive.getinfo(name)
            if info.file_size > 4 * 1024 * 1024:
                raise ValueError
            raw = archive.read(info)
            if b'<!DOCTYPE' in raw or b'\x00' in raw:
                raise ValueError
            return ET.fromstring(raw)

        def text(node):
            return "".join(t.text or "" for t in node.iterfind(".//{*}t"))

        ext = path.suffix.lower()
        if ext == ".docx":
            root = read_xml("word/document.xml")
            return "\n".join(text(p) for p in root.iterfind(".//{*}p"))

        if ext == ".pptx":
            slides = sorted(int(m[1]) for name in archive.namelist()
                            if (m := re.fullmatch(r"ppt/slides/slide(\d+)\.xml", name)))
            blocks = []
            for n in slides[:5]:
                root = read_xml(f"ppt/slides/slide{n}.xml")
                blocks.append(f"Slide {n}\n" + "\n".join(text(p) for p in root.iterfind(".//{*}p")))
            return "\n\n".join(blocks)

        strings = []
        if "xl/sharedStrings.xml" in archive.namelist():
            strings = [text(s)[:1024] for s in read_xml("xl/sharedStrings.xml")]
        sheet = read_xml("xl/worksheets/sheet1.xml")
        lines = ["Sheet 1"]
        for row in sheet.findall(".//{*}row")[:100]:
            cells = []
            for cell in row.findall("{*}c")[:20]:
                value = cell.findtext("{*}v") or text(cell)
                if cell.get("t") == "s":
                    value = strings[int(value)]
                cells.append(value[:1024])
            lines.append("\t".join(cells))
        return "\n".join(lines)


def _pdf_page(path, number):
    import pypdfium2 as pdfium

    with PDF_LOCK, pdfium.PdfDocument(str(path)) as doc:
        if not 1 <= number <= len(doc):
            raise ValueError
        page = doc[number - 1]
        try:
            scale = min(2, 1600 / max(page.get_size()))
            bitmap = page.render(scale=scale)
            try:
                buf = BytesIO()
                bitmap.to_pil().save(buf, format="PNG")
                return buf.getvalue(), len(doc)
            finally:
                bitmap.close()
        finally:
            page.close()


def _range(header, size):
    if not header:
        return 0, size
    match = re.fullmatch(r"bytes=(\d*)-(\d*)", header)
    if not match or not any(match.groups()):
        raise ValueError
    first, last = match.groups()
    if not first:
        start, stop = max(0, size - int(last)), size
    else:
        start = int(first)
        stop = min(size, int(last) + 1) if last else size
    if start >= stop:
        raise ValueError
    return start, stop


def _headers(request, status, mime, length, **extra):
    request.send_response(status)
    request.send_header("Content-Type", mime)
    request.send_header("Content-Length", str(length))
    request.send_header("Cache-Control", "no-store")
    request.send_header("X-Content-Type-Options", "nosniff")
    request.send_header("Cross-Origin-Resource-Policy", "same-origin")
    request.send_header("Content-Security-Policy", "sandbox; default-src 'none'")
    for key, value in extra.items():
        request.send_header(key, str(value))
    request.end_headers()


def serve_preview(request, name, page):
    if not name or any(c in name for c in "/\\:\x00") or Path(name).name != name:
        return request._not_found()
    path = UPLOAD_DIR / name
    if not path.is_file() or path.is_symlink() or path.resolve().parent != UPLOAD_DIR.resolve():
        return request._not_found()
    kind = preview_kind(path)
    ext = path.suffix.lower()
    if not kind:
        return request._respond_json(415, {"error": "unsupported_preview"})
    try:
        if kind == "text":
            if ext in OFFICE:
                value = _office_text(path).strip()
                if not value:
                    raise ValueError
            else:
                with path.open("rb") as stream:
                    value = stream.read(TEXT_LIMIT + 1).decode("utf-8-sig", "replace")
            data = (value[:TEXT_LIMIT] + ("\n…" if len(value) > TEXT_LIMIT else "")).encode()
            _headers(request, 200, "text/plain; charset=utf-8", len(data))
            request.wfile.write(data)
        elif kind == "pdf":
            try:
                data, count = _pdf_page(path, int(page))
            except Exception:
                return request._respond_json(422, {"error": "unreadable_pdf"})
            _headers(request, 200, "image/png", len(data), **{"X-Page-Count": count})
            request.wfile.write(data)
        else:
            with path.open("rb") as stream:
                size = path.stat().st_size
                header = request.headers.get("Range")
                try:
                    start, stop = _range(header, size)
                except ValueError:
                    return _headers(request, 416, "text/plain", 0, **{"Content-Range": f"bytes */{size}"})
                headers = {"Accept-Ranges": "bytes"}
                if header:
                    headers["Content-Range"] = f"bytes {start}-{stop - 1}/{size}"
                _headers(request, 206 if header else 200, MEDIA[ext], stop - start, **headers)
                stream.seek(start)
                remaining = stop - start
                while remaining:
                    chunk = stream.read(min(65536, remaining))
                    if not chunk:
                        break
                    request.wfile.write(chunk)
                    remaining -= len(chunk)
    except (BrokenPipeError, ConnectionResetError):
        request.close_connection = True
    except (BadZipFile, ET.ParseError, KeyError, ValueError, IndexError, RuntimeError):
        request._respond_json(422, {"error": "unreadable_preview"})
