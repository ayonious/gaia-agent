import importlib
from types import SimpleNamespace

ws = importlib.import_module("tools.web_search")  # tools/__init__ hides the module behind the function
LIMIT = "Search limit reached. Answer with what you already found."


def test_searches_are_limited_per_question(monkeypatch):
    monkeypatch.setattr(ws, "DDGS", lambda: SimpleNamespace(text=lambda query, max_results: []))
    ws.reset_searches()
    assert [ws.web_search("q") for _ in range(21)] == ["No results found."] * 20 + [LIMIT]
    ws.reset_searches()
    assert ws.web_search("q") == "No results found."
