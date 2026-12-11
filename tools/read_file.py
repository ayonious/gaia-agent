import base64
import functools
import io
import time
from pathlib import Path

import pandas as pd
import requests

from .debug_log import debug

FILES = (Path(__file__).parent.parent / "files").resolve()
FILES_URL = "https://agents-course-unit4-scoring.hf.space/files/"
AUDIO = (".mp3", ".wav", ".m4a", ".flac", ".ogg", ".aiff")
VIDEO = (".mp4", ".mov", ".mkv", ".webm", ".avi")
IMAGES = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp")
MAX_CHARS = 20000  # shortcut: longer text is cut, read in parts if answers need the rest
FRAMES = 4  # shortcut: a video is only sampled, so short moments can be missed


def attach(name: str) -> str:
    """Returns the note that tells the agent about a task's file, or "" if the file cannot be had."""
    path = FILES / Path(name).name
    if path.exists():
        debug("attach", f"attach: {path.name} is already in {FILES} ({path.stat().st_size} bytes)", file=path.name, cached=True)
    else:
        url = FILES_URL + path.stem
        debug("attach", f"attach: {path.name} is not in {FILES}, GET {url}", file=path.name, cached=False, url=url, files_folder=listing())
        try:
            reply = requests.get(url, timeout=60)
            debug("attach", f"attach: HTTP {reply.status_code}, {reply.headers.get('content-type')}, {len(reply.content)} bytes"
                  + ("" if reply.ok else f", body: {reply.text[:200]}"), file=path.name, status=reply.status_code,
                  content_type=reply.headers.get("content-type"), size=len(reply.content), body=None if reply.ok else reply.text[:200])
            reply.raise_for_status()
        except requests.RequestException as e:
            debug("attach", f"attach: failed, {type(e).__name__}: {e}", file=path.name, error=f"{type(e).__name__}: {e}")
            return ""
        FILES.mkdir(exist_ok=True)
        path.write_bytes(reply.content)
        debug("attach", f"attach: saved {path}", file=path.name, path=str(path))
    return f"\n(Attached file: {path.name})"


def listing() -> list[str]:
    """What is in the files folder, for the debug log."""
    return [f"{p.name} ({p.stat().st_size} bytes)" for p in sorted(FILES.glob("*")) if p.is_file()] if FILES.exists() else []


@functools.cache
def _whisper():
    from faster_whisper import WhisperModel  # slow to import, and only needed for sound

    return WhisperModel("small", compute_type="int8")  # downloads about 500 MB the first time


def _transcribe(path: Path) -> str:
    started = time.monotonic()
    segments, info = _whisper().transcribe(str(path))
    text = " ".join(s.text.strip() for s in segments) or "(no speech heard)"
    debug("transcribe", f"transcribe: {path.name}, language {info.language}, {info.duration:.0f}s of sound, {len(text)} characters, {time.monotonic() - started:.1f}s",
          file=path.name, language=info.language, sound_seconds=info.duration, chars=len(text), seconds=time.monotonic() - started, text=text[:500])
    return text


def _describe(image: bytes) -> str:
    started = time.monotonic()
    reply = requests.post("http://127.0.0.1:11434/api/generate", timeout=300, json={
        "model": "qwen2.5vl:3b",
        "prompt": "Describe what is going on in this picture and copy out all of its text.",
        "images": [base64.b64encode(image).decode()],
        "stream": False,
    })
    debug("describe", f"describe: picture of {len(image)} bytes, HTTP {reply.status_code}, {time.monotonic() - started:.1f}s",
          bytes=len(image), status=reply.status_code, seconds=time.monotonic() - started, body=None if reply.ok else reply.text[:200])
    reply.raise_for_status()
    text = reply.json()["response"]
    debug("describe", f"describe: {len(text)} characters", chars=len(text), text=text[:500])
    return text


def _video(path: Path) -> str:
    import av  # installed with faster-whisper

    parts = []
    with av.open(str(path)) as video:
        has_sound = bool(video.streams.audio)
        debug("video", f"video: {path.name}, {(video.duration or 0) / av.time_base:.0f}s, sound: {has_sound}, picture streams: {len(video.streams.video)}",
              file=path.name, seconds=(video.duration or 0) / av.time_base, has_sound=has_sound)
        for i in range(FRAMES):
            second = (video.duration or 0) / av.time_base * (i + 0.5) / FRAMES
            video.seek(int(second * av.time_base))
            frame = next((f for f in video.decode(video=0) if f.time is None or f.time >= second), None)
            debug("video", f"video: frame {i + 1}/{FRAMES} at {second:.0f}s: {'found' if frame is not None else 'none'}", frame=i + 1, second=second, found=frame is not None)
            if frame is not None:
                picture = io.BytesIO()
                frame.to_image().save(picture, "JPEG")
                parts.append(f"At {second:.0f}s: {_describe(picture.getvalue())}")
    if has_sound:
        parts.insert(0, f"Speech: {_transcribe(path)}")
    return "\n\n".join(parts)


def read_file(name: str) -> str:
    """Reads an attached file and returns what is in it: speech from audio, speech and pictures from video, text from images, Excel sheets, code and text files. Pass the file name."""
    path = (FILES / name).resolve()
    debug("read_file", f"read_file: asked for {name!r} -> {path}, exists: {path.is_file()}, files folder: {listing()}",
          requested=name, resolved=str(path), exists=path.is_file(), available=listing())
    if not path.is_relative_to(FILES):  # the model reads web pages: it must not read your other files
        return "Only attached files can be read."
    if not path.is_file():
        return f"No attached file named {name}."
    started = time.monotonic()
    kind = path.suffix.lower()
    if kind in AUDIO:
        text = _transcribe(path)
    elif kind in VIDEO:
        text = _video(path)
    elif kind in IMAGES:
        text = _describe(path.read_bytes())
    elif kind in (".xlsx", ".xls"):
        sheets = pd.read_excel(path, sheet_name=None)
        debug("read_file", "read_file: sheets " + ", ".join(f"{n} ({len(t)} rows, columns {list(t.columns)})" for n, t in sheets.items()),
              sheets={n: {"rows": len(t), "columns": [str(c) for c in t.columns]} for n, t in sheets.items()})
        text = "\n\n".join(f"Sheet {n}:\n{t.to_csv(index=False)}" for n, t in sheets.items())
    else:
        text = path.read_text(errors="replace")
    debug("read_file", f"read_file: {path.name} read as {kind or 'text'}, {len(text)} characters{' (cut)' if len(text) > MAX_CHARS else ''}, {time.monotonic() - started:.1f}s",
          file=path.name, suffix=kind, chars=len(text), cut=len(text) > MAX_CHARS, seconds=time.monotonic() - started, text=text[:500])
    return text if len(text) <= MAX_CHARS else text[:MAX_CHARS] + "\n(cut: the file is longer)"


# Self-check without models or network: python -m tools.read_file
if __name__ == "__main__":
    import tempfile

    FILES = Path(tempfile.mkdtemp()).resolve()
    (FILES / "a.py").write_text("print(1)")
    (FILES / "long.txt").write_text("x" * 30000)
    pd.DataFrame({"item": ["burger"], "sales": [5]}).to_excel(FILES / "s.xlsx", index=False)
    assert read_file("a.py") == "print(1)"
    assert "item,sales\nburger,5" in read_file("s.xlsx")
    assert read_file("long.txt").endswith("(cut: the file is longer)")
    assert read_file("../a.py") == read_file("/etc/hosts") == "Only attached files can be read."
    assert read_file("none.txt").startswith("No attached file")
    assert attach("../../a.py") == "\n(Attached file: a.py)"

    # the fetch is traced: a server that has no file for the task (404) gives no note and a log entry
    import json
    from types import SimpleNamespace

    from . import debug_log

    debug_log.DEBUG, debug_log.LOG = True, FILES / "debug.jsonl"
    reply = SimpleNamespace(status_code=404, headers={"content-type": "application/json"}, content=b"{}", ok=False, text='{"detail":"No file path"}')
    def refuse():
        raise requests.HTTPError("404 Client Error")
    reply.raise_for_status = refuse
    real_get, requests.get = requests.get, lambda url, timeout: reply
    try:
        assert attach("zzz.py") == ""
    finally:
        requests.get = real_get
    logged = [json.loads(line) for line in debug_log.LOG.read_text().splitlines()]
    assert [e.get("status") for e in logged] == [None, 404, None], logged
    assert logged[1]["body"] == '{"detail":"No file path"}' and logged[2]["error"].startswith("HTTPError"), logged
    print("OK")
