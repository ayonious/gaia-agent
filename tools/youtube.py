import time
from pathlib import Path
from urllib.parse import urlparse

from yt_dlp import YoutubeDL, version

from . import debug_log
from .debug_log import debug
from .read_file import FILES, MAX_CHARS, _video

MAX_MINUTES = 30  # shortcut: longer videos are refused, as listening to them on a laptop takes too long


def formats(url: str):
    """For the debug log when a download fails: the formats the site offered."""
    if not debug_log.DEBUG:
        return None
    try:
        with YoutubeDL({"quiet": True, "no_color": True}) as ydl:
            raw = ydl.extract_info(url, download=False, process=False)
        return [{"id": f.get("format_id"), "ext": f.get("ext"), "size": f.get("resolution") or f.get("format_note"),
                 "video": f.get("vcodec"), "audio": f.get("acodec"), "protocol": f.get("protocol")} for f in raw.get("formats", [])]
    except Exception as e:
        return f"could not list formats: {type(e).__name__}: {e}"


def youtube(url: str) -> str:
    """Gets what is in a YouTube video: its title, the speech in it and descriptions of a few of its pictures. Pass the video link."""
    given = url
    url = url.strip().rstrip("?.,)")
    host = urlparse(url).hostname or ""
    debug("youtube", f"youtube: asked for {given!r}, host {host!r}, yt-dlp {version.__version__}", given=given, url=url, host=host, yt_dlp=version.__version__)
    if not (host in ("youtu.be", "youtube.com") or host.endswith(".youtube.com")):  # the model reads web pages: no other sites
        debug("youtube", "youtube: refused, not a YouTube link (the model may have shortened the link)", refused=True)
        return "Only YouTube links can be read."
    # one file with sound and picture, so no ffmpeg is needed to join them
    options = {"format": "18/worst[ext=mp4]/worst", "outtmpl": str(FILES / "youtube_%(id)s.%(ext)s"), "quiet": True, "noprogress": True, "no_color": True}
    started = time.monotonic()
    try:
        with YoutubeDL(options) as ydl:
            info = ydl.extract_info(url, download=False)
            debug("youtube", f"youtube: {info.get('id')!r} {info.get('title')!r}, {info.get('duration')}s, chosen format {info.get('format_id')} ({info.get('ext')}, {info.get('format_note') or info.get('resolution')})",
                  id=info.get("id"), title=info.get("title"), duration=info.get("duration"), format_id=info.get("format_id"), ext=info.get("ext"),
                  filesize=info.get("filesize") or info.get("filesize_approx"), seconds=time.monotonic() - started)
            if (info.get("duration") or 0) > MAX_MINUTES * 60:
                return f"The video is too long to read (more than {MAX_MINUTES} minutes)."
            found = lambda: next((p for p in FILES.glob(f"youtube_{info['id']}.*") if p.suffix != ".part"), None)
            if found():
                debug("youtube", f"youtube: already downloaded as {found().name}", cached=True, file=found().name)
            else:
                FILES.mkdir(exist_ok=True)
                ydl.download([url])
                debug("youtube", f"youtube: downloaded {found() and found().name} ({found() and found().stat().st_size} bytes), {time.monotonic() - started:.1f}s",
                      cached=False, file=found() and found().name, seconds=time.monotonic() - started)
            text = f"Title: {info['title']}\n\n{_video(found())}"
    except Exception as e:  # returned as text so the agent can say it could not read the video
        debug("youtube", f"youtube: failed, {type(e).__name__}: {e}", error=f"{type(e).__name__}: {e}", formats=formats(url))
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
        def extract_info(self, url, download, **kw): return video
        def download(self, urls): downloads.append(urls) or (FILES / "youtube_abc.mp4").write_bytes(b"x")

    YoutubeDL = FakeYDL
    _video = lambda path: f"speech from {path.name}"
    assert youtube("https://www.youtube.com/watch?v=abc?") == "Title: A title\n\nspeech from youtube_abc.mp4"
    assert youtube("https://youtu.be/abc").startswith("Title: A title") and len(downloads) == 1, "second read uses the saved file"
    for other in ("https://example.com/watch", "https://evilyoutube.com/x", "file:///etc/hosts"):
        assert youtube(other) == "Only YouTube links can be read.", other
    video = {"id": "long", "title": "t", "duration": 3600}
    assert "too long" in youtube("https://youtu.be/long")
    FakeYDL.extract_info = lambda self, url, download, **kw: 1 / 0
    assert youtube("https://youtu.be/abc").startswith("Could not read the video")
    print("OK")
