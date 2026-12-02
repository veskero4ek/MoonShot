<p align="center">
  <img src="assets/moonshot.svg" width="104" height="104" alt="MoonShot logo">
</p>

<h1 align="center">MoonShot</h1>
<p align="center">Screenshots, screen recording, instant replay, and clip editing for Windows.</p>
<p align="center"><strong>v1.1.0</strong> · Windows x64 · English / Русский / Français</p>

[Features](#features) · [Run from source](#run-from-source) · [Shortcuts](#keyboard-shortcuts) ·
[Recording and editing](#recording-and-editing) · [Build](#build-for-windows-x64) · [Changelog](CHANGELOG.md)

## Features

| Tool | What you can do |
|---|---|
| **Screen capture** | Capture a region, a window, or a display. Annotate with text, shapes, stickers, blur, pixelation, and solid redaction masks. |
| **Screen recorder** | Record MP4 with adjustable frame rate, quality, and cursor visibility. Mix desktop audio and microphone input with separate device and volume controls. |
| **Instant replay** | Keep a rolling buffer and save the last few seconds or minutes as a separate clip with a global shortcut. |
| **Video editor** | Preview, trim, split, and reorder sections of a video. Export a new MP4 with or without sound. |
| **Capture history** | Search, filter, and favorite screenshots, videos, and GIFs. Preview captures, manage files, or pin an image above other windows. |
| **MoonShot Studio** | Crop, resize, and adjust images. Use the color picker to sample colors and save them to a palette. |

MoonShot includes ten themes, a custom accent color, and light, dark, and system modes. You can switch between English, Russian, and French while the app is running. It also supports Windows startup, a system tray menu, and customizable global shortcuts.

## Run from source

Use 64-bit Python 3.12 on Windows. From the project folder in PowerShell, run the following commands.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

Add `--tray` to the last command to start in the system tray. If the tray is unavailable, MoonShot opens its main window.

## Keyboard shortcuts

| Action | Default shortcut |
|---|---|
| Toggle the replay buffer | `Ctrl+Shift+F5` |
| Start or stop screen recording | `Ctrl+Shift+F6` |
| Save a replay clip | `Ctrl+Shift+F7` |
| Capture the active window | `Ctrl+Shift+F8` |
| Capture a region | `Ctrl+Shift+F9` |
| Capture the display under the pointer | `Ctrl+Shift+F10` |
| Capture the last selected region again | `Ctrl+Shift+F11` |

Customize these shortcuts under **Settings → Hotkeys**.

## Recording and editing

**Desktop audio** is on by default. MoonShot captures playback through WASAPI loopback and microphone input through DirectShow. If sound plays through a different device, click **Scan** and select the headphones, speakers, or HDMI output you are using. Choose the microphone separately.

**Instant replay** starts when you turn on the buffer. Set the clip length under **Settings → Recording**. The buffer saves completed two-second segments. You can also save a recent clip while a full recording is running or after it ends.

**Edit video** opens the editor from the recorder or capture history. Press **Space** to play or pause, **I** and **O** to set the in and out points, and **S** to split at the playhead. Drag sections in the export list to reorder them. Export creates a separate MP4 and leaves the original intact.

## Local data and upgrades

MoonShot was previously called MoonPixel. It continues to use `%LOCALAPPDATA%\MoonPixel` and the existing Qt settings under `Moon/MoonPixel`, so capture history, preferences, palettes, and sticker collections remain available after an upgrade.

When history is enabled, MoonShot stores a local PNG if you skip exporting a screenshot. Clearing history removes its local copies and entries for exported files. To remove an exported file, select it and confirm **Delete**. Automatic cleanup keeps favorites, and the storage limit applies to the remaining local copies.

## Build for Windows x64

With the virtual environment already created, run these commands from the project folder. Use Inno Setup 6.3 or later and adjust the path to `ISCC.exe` if needed.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
.\.venv\Scripts\python.exe -m PyInstaller --clean --noconfirm MoonShot.spec
& "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe" installer\MoonShot.iss
```

PyInstaller creates `dist\MoonShot\MoonShot.exe` and its supporting files. Inno Setup creates `dist\installer\MoonShot-Setup.exe`.

Before upgrading an installed copy, finish any active recording and exit through the tray. The installer uses the same AppId as MoonPixel. Uninstalling through Windows Settings preserves user data. See [Third-party notices](THIRD_PARTY_NOTICES.md) for dependency licenses and distribution details.
