"""Verify the standalone ParTab executable in a fresh writable directory."""
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from urllib.request import build_opener, ProxyHandler, Request

import pypdfium2 as pdfium


def check(binary):
    http = build_opener(ProxyHandler({}))

    def request(path, data=None, headers=None):
        req = Request("http://127.0.0.1:8889" + path, data=data, headers=headers or {})
        with http.open(req, timeout=10) as response:
            return response.read()

    with tempfile.TemporaryDirectory() as folder:
        exe = Path(shutil.copy2(binary, folder))
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 8889))
        env = os.environ.copy()
        for key in ("PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV"):
            env.pop(key, None)
        if os.name == "nt":
            root = os.environ["SystemRoot"]
            env["PATH"] = os.pathsep.join([root, os.path.join(root, "System32")])
        process = subprocess.Popen([str(exe)], cwd=folder, env=env)
        try:
            for _ in range(120):
                if process.poll() is not None:
                    raise RuntimeError(f"App exited during startup: {process.returncode}")
                try:
                    page = request("/")
                    break
                except OSError:
                    time.sleep(0.5)
            else:
                raise TimeoutError("App did not start")
            assert b"setupQuickPreview" in page and b"uploadFile" in page
            assert json.loads(request("/manifest.webmanifest"))["name"] == "ParTab"
            for url in ("/qr.png", "/assets/logo.png", "/assets/icon-180.png",
                        "/assets/icon-192.png", "/assets/icon-512.png"):
                assert request(url).startswith(b"\x89PNG"), url
            sample = Path(folder) / "uploads" / "sample.pdf"
            with pdfium.PdfDocument.new() as doc:
                doc.new_page(200, 300).close()
                doc.new_page(300, 200).close()
                doc.save(str(sample))
            assert request("/preview/sample.pdf?page=2").startswith(b"\x89PNG")
            headers = {"X-Upload-Key": "a" * 32, "X-ParTab-Transfer-ID": "smoke"}

            def upload(action, body=b""):
                return json.loads(request("/api/uploads/" + action, body, headers))

            info = upload("init", b'{"name":"sample.txt","size":6}')
            headers["X-Upload-ID"] = info["upload_id"]
            headers["X-Upload-Offset"] = "0"
            upload("chunk", b"abc")
            assert upload("status")["offset"] == 3
            headers["X-Upload-Offset"] = "3"
            upload("chunk", b"def")
            assert upload("complete")["complete"]
            assert request("/download/sample.txt") == b"abcdef"
            assert request("/preview/sample.txt") == b"abcdef"
            request("/api/system/exit", b'{"confirm":"shutdown"}', {"X-ParTab-Host-Action": "shutdown"})
            assert process.wait(timeout=20) == 0
            print("Standalone executable checks passed")
        finally:
            if process.poll() is None:
                if os.name == "nt":
                    subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], check=False)
                else:
                    process.kill()
                process.wait(timeout=10)


if __name__ == "__main__":
    check(sys.argv[1])
