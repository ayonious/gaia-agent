import importlib

import pytest
from types import SimpleNamespace

ws = importlib.import_module("tools.web_search")  # tools/__init__ hides the module behind the function
LIMIT = "Search limit reached. Answer with what you already found."


def test_searches_are_limited_per_question(monkeypatch):
    monkeypatch.setattr(ws, "DDGS", lambda **kw: SimpleNamespace(text=lambda query, max_results: []))
    ws.reset_searches()
    assert [ws.web_search("q") for _ in range(21)] == ["No results found."] * 20 + [LIMIT]
    ws.reset_searches()
    assert ws.web_search("q") == "No results found."


def fail_times(monkeypatch, n):
    """Search fails n times, then works. Returns the list of seconds slept."""
    calls, slept = [], []

    def text(query, max_results):
        calls.append(1)
        if len(calls) <= n:
            raise TimeoutError("operation timed out")
        return [{"title": "T", "body": "B", "href": "H"}]

    monkeypatch.setattr(ws, "DDGS", lambda **kw: SimpleNamespace(text=text))
    monkeypatch.setattr(ws.time, "sleep", slept.append)
    ws.reset_searches()
    return slept


def test_failed_searches_are_retried_with_growing_waits(monkeypatch):
    slept = fail_times(monkeypatch, 3)
    assert ws.web_search("q") == "T\nB\nH" and slept == [2, 10, 60]


def test_the_error_comes_back_after_the_last_retry(monkeypatch):
    slept = fail_times(monkeypatch, 99)
    with pytest.raises(TimeoutError):
        ws.web_search("q")
    assert slept == [2, 10, 60]
