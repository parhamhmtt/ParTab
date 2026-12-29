# ParTab 🛸

![Python](https://img.shields.io/badge/Python-3.10%2B-blue)
![License](https://img.shields.io/badge/License-MIT-green)
![Platform](https://img.shields.io/badge/Platform-Windows%20%7C%20Linux-lightgrey)

Send files between your computer, phone, and tablet over local Wi-Fi.
Start ParTab on your computer, scan the QR code, and open the file list
in your browser. No account, cloud storage, or mobile app required.

## ⬇️ Download for Windows

[**Get ParTab from GitHub Releases**](https://github.com/parhamhmtt/ParTab/releases)

1. Download and run the Windows `.exe`. Python is already included.
2. If Windows asks, allow ParTab on your private network.
3. Keep the host page open and scan its QR code from a device on the same Wi-Fi.

> **Trying resumable uploads and the new queue controls?** Use the
> [source setup](#run-from-source) below. Released executables may have different features.

## 📸 Screenshot

![ParTab desktop interface with the upload area and shared file list](assets/desktop.png)

## ✨ Features

- 📂 Drag and drop multiple files and remove individual items before uploading.
- ⏯️ Resume interrupted uploads from the bytes already saved on the computer.
- 👀 Preview media, PDF pages, text, and Office excerpts before downloading.
- 📊 Follow upload progress and see the file list update on connected devices.
- 👥 Send and receive files from multiple devices at once.
- 🔐 Choose whether new devices need approval from the host.

## 🚀 Quick Start

### Run from source

On the computer that will host ParTab, install Git and Python 3.10 or later.
Open a terminal and run these commands to install and start ParTab.

```bash
git clone https://github.com/parhamhmtt/ParTab.git
cd ParTab
python -m pip install -r requirements.txt
python ParTab.py
```

If your system uses `python3`, use it for both Python commands.

### Connect another device

ParTab opens the host page in your browser. On another device connected to
the same Wi-Fi, scan the QR code or enter the **Mobile URL** printed in
the terminal, for example `http://192.168.1.42:8889`.

Use the address shown on your computer. The **Local URL** only works on
the host itself.

### 📲 Add ParTab to your home screen

Open the Mobile URL on your phone and tap **Add to Home Screen** above the
upload area. Accept the installation prompt if one appears, or follow the guide:

- **Android (Chrome):** Tap **⋮ → Add to Home screen**, then confirm the shortcut or installation.
- **iPhone or iPad (Safari):** Tap **Share → Add to Home Screen → Add**.

On local HTTP addresses, expect a shortcut that may open in your browser.
The icon connects to the saved host address. Keep ParTab running on the computer
and re-add the icon if its IP address or port changes.

## 📱 Using ParTab

### Upload files

1. Select **Tap to choose files** or drag files into the drop area.
2. Review the queue. Select **×** beside a file to leave it out of this batch.
   The original stays on your device.
3. Select **Upload Files**. The × buttons disappear while the upload runs.

Completed files appear in the shared list and in the host’s `uploads/`
folder beside the executable or project. Partial files stay hidden.

### Resume an interrupted upload

**Keep the uploading tab open.** If Wi-Fi drops, ParTab shows
**Upload paused · Reconnecting…**. Reconnect to the same network with
the host still running at the same address. ParTab checks how much data
the host saved and automatically continues from that point.

If retries stop, select **Upload Files** again with the same queue.
Completed files have already been removed, so only unfinished files retry.

Refreshing or closing the tab, or reselecting files, starts a new transfer.
Partial uploads expire after 24 hours of inactivity.

### Quick Preview

Hold a supported file in the shared list for half a second, then release.
On a keyboard, focus the file row and hold **Space**. Tap outside the
preview or press **Esc** to close it.

| File type | Controls |
| --- | --- |
| Images | Hold to view the image. |
| Audio and video | Use the browser’s playback controls. |
| PDFs | Swipe sideways, scroll the wheel, or use the arrow keys to turn pages. |
| Text, DOCX, XLSX, PPTX | Scroll through the text excerpt. Download the original for full formatting. |

Movie playback depends on the browser’s support for both the file format
and the codecs inside it. If an MKV, MOV, or other video won’t play,
choose **Download video** to open the original in a local player.

### Download or delete

- Tap a file or its download button to save a copy.
- On a connected device, use the download **All** button to request every file.
  On the local Windows host, this button opens the uploads folder.
- Use the trash button for one file or the trash **All** button for the whole list.
  **Deleting a shared file removes it from the host for everyone.**

### End a session

On the host, select **Exit** and confirm, or press **Ctrl+C** in the terminal.
If the host tab disconnects for roughly 90 seconds, ParTab shuts down
automatically, even if a phone is still connected.

## 🔐 Security & Privacy

Files travel directly over your local network. Once ParTab is installed,
ordinary transfers work without internet access.

| Host setting | Who can access the shared files? |
| --- | --- |
| `INSECURE` | Anyone who can reach the ParTab address. |
| `SECURED` | Devices the host approves through **Requests**. |

Only the host can change modes or approve and reject requests. After a
restart, devices may need approval again.

**Use a trusted private network.** Device approval controls access, but
ParTab uses HTTP and does not encrypt file transfers.

## 🛠 Troubleshooting

| Problem | What to try |
| --- | --- |
| QR code won’t connect | Check that both devices are on the same Wi-Fi and enter the current Mobile URL manually. |
| Mobile URL shows `127.0.0.1` | Check the host’s network adapter and VPN settings, then restart ParTab. |
| Windows blocks the connection | Allow ParTab on the private network using the port shown in the terminal. The default is `8889`. |
| Device is waiting for approval | Open **Requests** on the host and approve the device. |
| Upload stopped after reconnecting | Keep the same tab open and select **Upload Files** again. |
| Server stopped unexpectedly | Keep the host tab open throughout the transfer. |

## 🧑‍💻 For developers

[Project structure and tests](DEVELOPMENT.md) · [Build a Windows executable](BUILD.md)

## 📜 License

ParTab is released under the [MIT License](LICENSE).
