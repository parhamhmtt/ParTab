# ParTab development

[Back to ParTab](README.md) · [Windows build](BUILD.md)

## Project structure

```text
ParTab/
│
├── ParTab.py                  # Entry point
│
├── partab/
│   ├── __init__.py
│   ├── events.py              # SSE event broker
│   ├── files.py               # File listing / size helpers
│   ├── handler.py             # HTTP routes, uploads, downloads, API
│   ├── network.py             # Local IP / port handling
│   ├── page.py                # HTML template loading
│   ├── paths.py               # Runtime/resource paths
│   ├── preview.py             # Media streaming, PDF pages, and text previews
│   ├── qr.py                  # QR generation
│   ├── security.py            # Secure mode & approval state
│   ├── server.py              # Threaded server lifecycle
│   ├── state.py               # Shared runtime state
│   └── transfers.py           # Resumable upload sessions and saved offsets
│
├── templates/
│   ├── index.html             # Main web interface
│   └── waiting.html           # Secure-mode waiting page
│
├── assets/
│   ├── desktop.png
│   ├── app.ico
│   └── logo.png
│
├── uploads/                   # Created at runtime, ignored by Git
├── .gitignore
├── requirements.txt
├── LICENSE
├── tests/                     # Python and JavaScript tests
├── BUILD.md
├── DEVELOPMENT.md
└── README.md
```

## Uploads and live updates

The browser sends files in 2 MiB chunks over HTTP. The routes in
`partab/handler.py` delegate session storage to `partab/transfers.py`.

| POST endpoint | Purpose |
| --- | --- |
| `/api/uploads/init` | Create or recover a session for the selected file. |
| `/api/uploads/chunk` | Append bytes at the expected offset. |
| `/api/uploads/status` | Check the saved byte count and whether the file is complete. |
| `/api/uploads/complete` | Publish the finished file or return its previous completion result. |

The browser keeps the session key with the selected file in memory.
The host stores partial files and session metadata under
`uploads/.partab_tmp/sessions/`. Startup and subsequent upload activity
clean up expired sessions. The older multipart `/upload` endpoint remains available.

Server-Sent Events carry notifications, including `upload_started`,
`upload_progress`, `upload_completed`, `upload_aborted`, and `files_changed`.
File contents travel through the HTTP upload and download routes.

## Tests

Install the Python dependencies as described in the [source setup](README.md#run-from-source).
Use Python 3.11+ for the test suite and a recent Node.js release for the browser logic tests.
Run from the repository root:

```bash
python -m unittest discover -s tests
node --test tests/test_preview.js tests/test_resume.js tests/test_home_screen.js
```

For a manual reconnect test, start uploading a large file from a second device.
Disconnect it briefly after progress appears, then reconnect without refreshing.
Check that the transfer resumes, only one file appears, and its contents match the original.
