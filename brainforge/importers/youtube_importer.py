"""BF-007: import a single caption track, without downloading audio or video."""

import json
import re
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import parse_qs, urlsplit


def video_id(url: str) -> str:
    parts = urlsplit(url)
    key = ""
    if parts.hostname == "youtu.be":
        key = parts.path[1:]
    elif parts.hostname in {"youtube.com", "www.youtube.com", "m.youtube.com"}:
        if parts.path == "/watch":
            key = parse_qs(parts.query).get("v", [""])[0]
    if parts.scheme != "https" or not re.fullmatch(r"[\w-]{11}", key, re.ASCII):
        raise ValueError("Expected an HTTPS YouTube watch or youtu.be URL")
    return key


def fragments(track: dict) -> list[dict]:
    """Group whole caption events into roughly 30-second passages."""
    result = []
    previous = -1
    for event in track.get("events", []):
        text = "".join(seg.get("utf8", "") for seg in event.get("segs", []))
        text = " ".join(text.split())
        if not text:
            continue
        start = event.get("tStartMs")
        if type(start) is not int or start < 0 or start < previous:
            raise ValueError("Invalid or unordered caption timestamp")
        previous = start
        if not result or start - result[-1]["start_ms"] >= 30000:
            result.append({"start_ms": start, "text": text})
        else:
            result[-1]["text"] += " " + text
    if not result:
        raise ValueError("No usable captions")
    return result


def _download(key, folder, track, automatic):
    command = [
        "yt-dlp", "--ignore-config", "--no-playlist", "--skip-download",
        "--no-simulate", "--write-auto-subs" if automatic else "--write-subs",
        "--sub-langs", track, "--sub-format", "json3", "--no-progress",
        "--print", "%(.{id,title,channel,duration,upload_date})j",
        "-o", "video.%(ext)s", f"https://youtu.be/{key}",
    ]
    try:
        run = subprocess.run(command, cwd=folder, text=True, capture_output=True,
                             timeout=150, check=True)
    except subprocess.CalledProcessError as exc:
        raise ValueError(f"yt-dlp failed: {exc.stderr.strip().splitlines()[-1:]!s}") from exc
    except subprocess.TimeoutExpired as exc:
        raise ValueError("YouTube import timed out") from exc
    file = folder / f"video.{track}.json3"
    if not file.is_file():
        raise ValueError(f"Caption track {track} unavailable in the requested mode")
    return json.loads(run.stdout), file


class YouTubeImporter:
    def import_transcript(self, url: str, *, root: Path, language="en",
                          automatic=False) -> Path:
        key = video_id(url)
        if not re.fullmatch(r"[a-zA-Z]{2,3}(-[a-zA-Z]{2,4})?", language):
            raise ValueError("Invalid caption language")
        track = language + "-orig" if automatic else language
        mode = "automatic" if automatic else "manual"
        destination = root / f"{key}-{language}-{mode}"
        if destination.exists():
            load_asset(destination)
            return destination / "transcript.md"
        root.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=root) as tmp:
            folder = Path(tmp)
            info, raw = _download(key, folder, track, automatic)
            if info.get("id") != key or not info.get("title"):
                raise ValueError("Unexpected video metadata")
            passages = fragments(json.loads(raw.read_text(encoding="utf-8")))
            info.update(url=f"https://youtu.be/{key}", language=language,
                        caption_type=mode, track=track, speaker_verified=False,
                        starts_ms=[p["start_ms"] for p in passages], status="imported")
            raw.rename(folder / "captions.json3")
            text = "\n\n".join(p["text"] for p in passages)
            (folder / "transcript.md").write_text(text + "\n", encoding="utf-8")
            # JSON syntax is also valid YAML 1.2.
            (folder / "metadata.yaml").write_text(
                json.dumps(info, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            folder.rename(destination)
        return destination / "transcript.md"


def load_asset(folder: Path):
    info = json.loads((folder / "metadata.yaml").read_text(encoding="utf-8"))
    raw = json.loads((folder / "captions.json3").read_text(encoding="utf-8"))
    passages = fragments(raw)
    expected = "\n\n".join(p["text"] for p in passages) + "\n"
    if (info["starts_ms"] != [p["start_ms"] for p in passages]
            or (folder / "transcript.md").read_text(encoding="utf-8") != expected
            or video_id(info["url"]) != info["id"]
            or folder.name != f"{info['id']}-{info['language']}-{info['caption_type']}"):
        raise ValueError("Inconsistent transcript bundle")
    return info
