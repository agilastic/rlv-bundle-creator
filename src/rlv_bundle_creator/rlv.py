from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable
import json
import shutil
import subprocess
import uuid
import xml.etree.ElementTree as ET
from xml.dom import minidom
from zipfile import ZipFile, ZIP_STORED

from rlv_bundle_creator.ffmpeg import get_ffprobe_path

ProgressCallback = Callable[[int, str], None]  # (percent, message)


VIDEO_EXTENSIONS = {".mp4", ".mov", ".m4v"}


@dataclass
class VideoInfo:
    path: Path
    duration_seconds: float | None
    fps: float | None
    codec: str | None
    width: int | None
    height: int | None


def _parse_fraction(value: str | None) -> float | None:
    if not value or value == "0/0":
        return None
    if "/" in value:
        left, right = value.split("/", 1)
        try:
            denominator = float(right)
            if denominator == 0:
                return None
            return float(left) / denominator
        except ValueError:
            return None
    try:
        return float(value)
    except ValueError:
        return None


def probe_video(path: str | Path) -> VideoInfo:
    video_path = Path(path).expanduser().resolve()
    if not video_path.exists():
        raise FileNotFoundError(video_path)
    if video_path.suffix.lower() not in VIDEO_EXTENSIONS:
        raise ValueError(f"Unsupported video extension: {video_path.suffix}")

    cmd = [
        get_ffprobe_path(),
        "-v", "error",
        "-select_streams", "v:0",
        "-show_entries", "stream=codec_name,width,height,r_frame_rate,duration",
        "-show_entries", "format=duration",
        "-of", "json",
        str(video_path),
    ]

    try:
        result = subprocess.run(cmd, check=True, text=True, capture_output=True)
    except FileNotFoundError as exc:
        raise RuntimeError("ffprobe not found. Install FFmpeg first.") from exc
    except subprocess.CalledProcessError as exc:
        raise RuntimeError(exc.stderr.strip() or "ffprobe failed") from exc

    data = json.loads(result.stdout)
    stream = (data.get("streams") or [{}])[0]
    fmt = data.get("format") or {}

    duration = stream.get("duration") or fmt.get("duration")
    try:
        duration_seconds = float(duration) if duration else None
    except ValueError:
        duration_seconds = None

    return VideoInfo(
        path=video_path,
        duration_seconds=duration_seconds,
        fps=_parse_fraction(stream.get("r_frame_rate")),
        codec=stream.get("codec_name"),
        width=stream.get("width"),
        height=stream.get("height"),
    )


def safe_stem(name: str) -> str:
    allowed = []
    for char in name.strip().lower():
        if char.isalnum():
            allowed.append(char)
        elif char in {" ", "-", "_", "."}:
            allowed.append("-")
    cleaned = "".join(allowed)
    while "--" in cleaned:
        cleaned = cleaned.replace("--", "-")
    return cleaned.strip("-") or "ride"


def create_rlv_xml(
    output_xml: str | Path,
    title: str,
    video_filename: str,
    gpx_filename: str,
    country: str = "DE",
    framerate: float | None = None,
    ride_id: str | None = None,
) -> Path:
    output_path = Path(output_xml).expanduser().resolve()
    ride_id = ride_id or str(uuid.uuid4())

    root = ET.Element("gpx-import")
    ET.SubElement(root, "name").text = safe_stem(title)
    ET.SubElement(root, "id").text = ride_id
    ET.SubElement(root, "country").text = country
    ET.SubElement(root, "title").text = title
    ET.SubElement(root, "video-file-path").text = video_filename
    ET.SubElement(root, "gpx-file-path").text = gpx_filename
    if framerate:
        ET.SubElement(root, "framerate").text = f"{framerate:.3f}".rstrip("0").rstrip(".")

    rough = ET.tostring(root, encoding="utf-8")
    pretty = minidom.parseString(rough).toprettyxml(indent="    ", encoding="utf-8")

    output_path.write_bytes(pretty)
    return output_path


def _copy_with_progress(
    src: Path,
    dst: Path,
    on_progress: ProgressCallback | None,
    base_percent: int,
    percent_range: int,
    message: str,
) -> None:
    """Copy a file with progress reporting."""
    if on_progress is None:
        shutil.copy2(src, dst)
        return

    total_size = src.stat().st_size
    copied = 0
    chunk_size = 1024 * 1024  # 1MB chunks

    with open(src, "rb") as fsrc, open(dst, "wb") as fdst:
        while True:
            chunk = fsrc.read(chunk_size)
            if not chunk:
                break
            fdst.write(chunk)
            copied += len(chunk)
            percent = base_percent + int((copied / total_size) * percent_range)
            on_progress(percent, message)

    # Preserve metadata
    shutil.copystat(src, dst)


def create_bundle(
    video_path: str | Path,
    gpx_path: str | Path,
    output_dir: str | Path,
    title: str,
    country: str = "DE",
    make_zip: bool = True,
    on_progress: ProgressCallback | None = None,
) -> tuple[Path, Path | None]:
    video = Path(video_path).expanduser().resolve()
    gpx = Path(gpx_path).expanduser().resolve()
    out = Path(output_dir).expanduser().resolve()

    if not video.exists():
        raise FileNotFoundError(video)
    if not gpx.exists():
        raise FileNotFoundError(gpx)

    if on_progress:
        on_progress(0, "Analyzing video...")

    info = probe_video(video)
    bundle_name = safe_stem(title)
    bundle_dir = out / bundle_name
    bundle_dir.mkdir(parents=True, exist_ok=True)

    video_name = f"{bundle_name}{video.suffix.lower()}"
    gpx_name = f"{bundle_name}.gpx"
    xml_name = f"{bundle_name}.xml"

    if on_progress:
        on_progress(5, "Copying video...")

    # Video copy: 5% to 70%
    _copy_with_progress(
        video, bundle_dir / video_name, on_progress, 5, 65, "Copying video..."
    )

    if on_progress:
        on_progress(70, "Copying GPX...")

    shutil.copy2(gpx, bundle_dir / gpx_name)

    if on_progress:
        on_progress(75, "Creating XML...")

    xml_path = create_rlv_xml(
        output_xml=bundle_dir / xml_name,
        title=title,
        video_filename=video_name,
        gpx_filename=gpx_name,
        country=country,
        framerate=info.fps,
    )

    zip_path = None
    if make_zip:
        if on_progress:
            on_progress(80, "Creating ZIP...")

        zip_path = out / f"{bundle_name}.zip"
        files_to_zip = [bundle_dir / video_name, bundle_dir / gpx_name, xml_path]
        total_size = sum(f.stat().st_size for f in files_to_zip)
        written = 0
        chunk_size = 1024 * 1024  # 1MB chunks

        with ZipFile(zip_path, "w", ZIP_STORED) as zf:
            for file in files_to_zip:
                arcname = f"{bundle_name}/{file.name}"
                file_size = file.stat().st_size

                with zf.open(arcname, "w") as dest, open(file, "rb") as src:
                    while True:
                        chunk = src.read(chunk_size)
                        if not chunk:
                            break
                        dest.write(chunk)
                        written += len(chunk)
                        if on_progress:
                            percent = 80 + int((written / total_size) * 18)
                            on_progress(percent, f"Zipping {file.name}...")

    if on_progress:
        on_progress(100, "Done!")

    return bundle_dir, zip_path
