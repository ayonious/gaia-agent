import importlib

import pytest

yt = importlib.import_module("tools.youtube")  # tools/__init__ hides the module behind the function


@pytest.fixture
def site(monkeypatch, tmp_path):
    """A fake YouTube: what yt-dlp reports is `site.video`, and `site.downloads` lists what was fetched."""
    class Site:
        video = {"id": "abc", "title": "A title", "duration": 60}
        downloads = []

    class FakeYDL:
        def __init__(self, options): pass
        def __enter__(self): return self
        def __exit__(self, *exc): pass
        def extract_info(self, url, download, **kw): return Site.video
        def download(self, urls): Site.downloads.append(urls) or (yt.FILES / "youtube_abc.mp4").write_bytes(b"x")

    Site.ydl = FakeYDL
    monkeypatch.setattr(yt, "FILES", tmp_path.resolve())
    monkeypatch.setattr(yt, "YoutubeDL", FakeYDL)
    monkeypatch.setattr(yt, "_video", lambda path: f"speech from {path.name}")
    return Site


def test_video_is_downloaded_once_and_read(site):
    assert yt.youtube("https://www.youtube.com/watch?v=abc?") == "Title: A title\n\nspeech from youtube_abc.mp4"
    assert yt.youtube("https://youtu.be/abc").startswith("Title: A title")
    assert len(site.downloads) == 1, "the second read uses the saved file"


@pytest.mark.parametrize("url", ["https://example.com/watch", "https://evilyoutube.com/x", "file:///etc/hosts"])
def test_only_youtube_links_are_read(site, url):
    assert yt.youtube(url) == "Only YouTube links can be read."


def test_long_video_is_refused(site):
    site.video = {"id": "long", "title": "t", "duration": 3600}
    assert "too long" in yt.youtube("https://youtu.be/long")


def test_failure_is_returned_as_text(site, monkeypatch):
    monkeypatch.setattr(site.ydl, "extract_info", lambda self, url, download, **kw: 1 / 0)
    assert yt.youtube("https://youtu.be/abc").startswith("Could not read the video")
