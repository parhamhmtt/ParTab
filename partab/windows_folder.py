"""Open a folder and activate its matching Explorer window on Windows."""

import ctypes
from ctypes import wintypes
import os
from pathlib import Path
import subprocess
import time


# Explorer may reuse a window. Match the directory, never just the window title.
_FIND_EXPLORER = r"""
$shell = New-Object -ComObject Shell.Application -ErrorAction Stop
for ($i = 0; $i -lt 25; $i++) {
    foreach ($window in $shell.Windows()) {
        try {
            if ([IO.Path]::GetFileName($window.FullName) -ieq 'explorer.exe' -and
                $window.Document.Folder.Self.Path -ieq $env:PARTAB_UPLOAD_FOLDER) {
                [long]$window.HWND
                exit 0
            }
        } catch { continue }
    }
    Start-Sleep -Milliseconds 100
}
"""


def _explorer_handle(folder):
    system = Path(os.environ["SystemRoot"]) / "System32"
    powershell = system / "WindowsPowerShell" / "v1.0" / "powershell.exe"
    result = subprocess.run(
        [str(powershell), "-NoProfile", "-NonInteractive", "-Command", _FIND_EXPLORER],
        env={**os.environ, "PARTAB_UPLOAD_FOLDER": str(folder)},
        cwd=system, capture_output=True, timeout=5, check=True,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    return int(result.stdout.strip() or 0)


def _activate(user32, hwnd):
    if not hwnd or not user32.IsWindow(hwnd):
        return
    if user32.IsIconic(hwnd):
        user32.ShowWindowAsync(hwnd, 9)  # SW_RESTORE
        for _ in range(20):
            if not user32.IsIconic(hwnd):
                break
            time.sleep(0.025)

    if not user32.SetForegroundWindow(hwnd):
        # If focus is restricted, request a raise without moving or resizing.
        flags = 0x0001 | 0x0002 | 0x0040 | 0x4000  # NOSIZE, NOMOVE, SHOWWINDOW, ASYNC
        user32.SetWindowPos(hwnd, 0, 0, 0, 0, 0, flags)  # HWND_TOP


def open_windows_folder(folder):
    os.startfile(str(folder), "explore", show_cmd=1)  # SW_SHOWNORMAL
    try:
        hwnd = _explorer_handle(folder)
        _activate(ctypes.windll.user32, wintypes.HWND(hwnd))
    except (OSError, subprocess.SubprocessError, ValueError, KeyError):
        # Opening already succeeded, even if Explorer automation is unavailable.
        return
