import importlib
from types import SimpleNamespace

rp = importlib.import_module("tools.read_page")


def test_the_page_text_is_returned_and_cut_when_long(monkeypatch):
    monkeypatch.setattr(rp, "DDGS", lambda: SimpleNamespace(extract=lambda url, fmt: {"content": "x" * (rp.PAGE_CHARS + 5)}))
    text = rp.read_page("https://example.org")
    assert text.startswith("x" * rp.PAGE_CHARS) and text.endswith("(cut: the page is longer)")


def test_an_unreadable_page_is_reported_as_text(monkeypatch):
    def refuse(url, fmt):
        raise RuntimeError("403")

    monkeypatch.setattr(rp, "DDGS", lambda: SimpleNamespace(extract=refuse))
    assert rp.read_page("https://example.org") == "Could not read the page: 403"
