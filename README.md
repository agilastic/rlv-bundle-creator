# RLV Bundle Creator

Small cross-platform tool to create an Incyclist-style Real Life Video bundle from:

- MP4/MOV video
- GPX track
- generated XML metadata
- optional ZIP package

Target platforms:

- macOS
- Windows
- Linux

No Electron. Simple Qt UI via PySide6.

## Current MVP

This first version:

- selects a video file
- selects a GPX file
- probes video metadata with `ffprobe`
- generates an XML metadata file
- optionally creates a ZIP bundle
- keeps filenames simple and Incyclist-friendly

## Requirements

Install FFmpeg first.

macOS:

```bash
brew install ffmpeg
```

Python 3.10+ recommended.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m rlv_bundle_creator
```

## Build native app later

```bash
pip install pyinstaller
pyinstaller --windowed --name "RLV Bundle Creator" src/rlv_bundle_creator/app.py
```

## Notes

This app does not yet auto-sync video and GPX. It assumes video and GPX belong to the same ride.
