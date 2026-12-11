from pathlib import Path
from urllib.parse import urlparse

from yt_dlp import YoutubeDL

from .read_file import FILES, MAX_CHARS, _video

MAX_MINUTES = 30  # shortcut: longer videos are refused, as listening to them on a laptop takes too long


def youtube(url: str) -> str:
    """Gets what is in a YouTube video: its title, the speech in it and descriptions of a few of its pictures. Pass the video link."""
    url = url.strip().rstrip("?.,)")
    host = urlparse(url).hostname or ""
    if not (host in ("youtu.be", "youtube.com") or host.endswith(".youtube.com")):  # the model reads web pages: no other sites
        return "Only YouTube links can be read."
    # one file with sound and picture, so no ffmpeg is needed to join them
    options = {"format": "18/worst[ext=mp4]/worst", "outtmpl": str(FILES / "youtube_%(id)s.%(ext)s"), "quiet": True, "noprogress": True}
    try:
        with YoutubeDL(options) as ydl:
            info = ydl.extract_info(url, download=False)
            if (info.get("duration") or 0) > MAX_MINUTES * 60:
                return f"The video is too long to read (more than {MAX_MINUTES} minutes)."
            found = lambda: next((p for p in FILES.glob(f"youtube_{info['id']}.*") if p.suffix != ".part"), None)
            if not found():
                FILES.mkdir(exist_ok=True)
                ydl.download([url])
            text = f"Title: {info['title']}\n\n{_video(found())}"
    except Exception as e:  # returned as text so the agent can say it could not read the video
        return f"Could not read the video: {e}"
    return text if len(text) <= MAX_CHARS else text[:MAX_CHARS] + "\n(cut: the video is longer)"


# Self-check without network or models: python -m tools.youtube
if __name__ == "__main__":
    import tempfile

    FILES = Path(tempfile.mkdtemp()).resolve()
    downloads = []
    video = {"id": "abc", "title": "A title", "duration": 60}

    class FakeYDL:
        def __init__(self, options): pass
        def __enter__(self): return self
        def __exit__(self, *exc): pass
        def extract_info(self, url, download): return video
        def download(self, urls): downloads.append(urls) or (FILES / "youtube_abc.mp4").write_bytes(b"x")

    YoutubeDL = FakeYDL
    _video = lambda path: f"speech from {path.name}"
    assert youtube("https://www.youtube.com/watch?v=abc?") == "Title: A title\n\nspeech from youtube_abc.mp4"
    assert youtube("https://youtu.be/abc").startswith("Title: A title") and len(downloads) == 1, "second read uses the saved file"
    for other in ("https://example.com/watch", "https://evilyoutube.com/x", "file:///etc/hosts"):
        assert youtube(other) == "Only YouTube links can be read.", other
    video = {"id": "long", "title": "t", "duration": 3600}
    assert "too long" in youtube("https://youtu.be/long")
    FakeYDL.extract_info = lambda self, url, download: 1 / 0
    assert youtube("https://youtu.be/abc").startswith("Could not read the video")
    print("OK")
