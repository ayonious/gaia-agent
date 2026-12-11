import base64
import functools
import io
from pathlib import Path

import pandas as pd
import requests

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
    if not path.exists():
        try:
            reply = requests.get(FILES_URL + path.stem, timeout=60)
            reply.raise_for_status()
        except requests.RequestException:
            return ""
        FILES.mkdir(exist_ok=True)
        path.write_bytes(reply.content)
    return f"\n(Attached file: {path.name})"


@functools.cache
def _whisper():
    from faster_whisper import WhisperModel  # slow to import, and only needed for sound

    return WhisperModel("small", compute_type="int8")  # downloads about 500 MB the first time


def _transcribe(path: Path) -> str:
    segments, _ = _whisper().transcribe(str(path))
    return " ".join(s.text.strip() for s in segments) or "(no speech heard)"


def _describe(image: bytes) -> str:
    reply = requests.post("http://127.0.0.1:11434/api/generate", timeout=300, json={
        "model": "qwen2.5vl:3b",
        "prompt": "Describe what is going on in this picture and copy out all of its text.",
        "images": [base64.b64encode(image).decode()],
        "stream": False,
    })
    reply.raise_for_status()
    return reply.json()["response"]


def _video(path: Path) -> str:
    import av  # installed with faster-whisper

    parts = []
    with av.open(str(path)) as video:
        has_sound = bool(video.streams.audio)
        for i in range(FRAMES):
            second = (video.duration or 0) / av.time_base * (i + 0.5) / FRAMES
            video.seek(int(second * av.time_base))
            frame = next((f for f in video.decode(video=0) if f.time is None or f.time >= second), None)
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
    if not path.is_relative_to(FILES):  # the model reads web pages: it must not read your other files
        return "Only attached files can be read."
    if not path.is_file():
        return f"No attached file named {name}."
    kind = path.suffix.lower()
    if kind in AUDIO:
        text = _transcribe(path)
    elif kind in VIDEO:
        text = _video(path)
    elif kind in IMAGES:
        text = _describe(path.read_bytes())
    elif kind in (".xlsx", ".xls"):
        text = "\n\n".join(f"Sheet {n}:\n{t.to_csv(index=False)}" for n, t in pd.read_excel(path, sheet_name=None).items())
    else:
        text = path.read_text(errors="replace")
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
    print("OK")
