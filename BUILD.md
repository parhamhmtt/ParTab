# Build ParTab for Windows

[Back to ParTab](README.md) · [Development and tests](DEVELOPMENT.md)

Use Windows with Python 3.10 or later. Run these commands in PowerShell
from the repository root. The build uses a separate virtual environment.

```powershell
python -m venv .venv-build
.\.venv-build\Scripts\python.exe -m pip install -r requirements.txt pyinstaller
.\.venv-build\Scripts\python.exe -m PyInstaller --onefile --name ParTab --icon assets/app.ico --add-data "templates:templates" --add-data "assets:assets" --collect-all pypdfium2_raw ParTab.py
```

The expected output is `dist\ParTab.exe`. The console stays visible so the
host can read the connection URLs. The packaged app creates `uploads\`
beside the executable, so run it from a writable directory.

## Before distributing

1. Copy the executable to a clean folder on a Windows computer without Python.
2. Launch it and check that the host page, logo, and QR code load.
3. Connect a phone, upload a file, and check that a PDF preview renders.
4. Test an interrupted upload using the [reconnect test](DEVELOPMENT.md#tests).
5. Close the server with **Exit** and confirm the uploaded files remain.

To produce a checksum for the tested executable:

```powershell
Get-FileHash .\dist\ParTab.exe -Algorithm SHA256
```

Publish the tested executable and checksum together on [GitHub Releases](https://github.com/parhamhmtt/ParTab/releases).
