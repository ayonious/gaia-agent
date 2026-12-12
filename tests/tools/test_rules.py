from types import SimpleNamespace

import pytest

from tools import rules


@pytest.fixture
def web(monkeypatch):
    """A fake search with four result pages, the first of which refuses to be read."""
    def extract(url, fmt):
        if url == "blocked":
            raise ValueError("403")
        return {"content": f"rules from {url}"}

    pages = [{"href": h} for h in ("blocked", "a", "b", "c")]
    monkeypatch.setattr(rules, "DDGS", lambda: SimpleNamespace(text=lambda query, max_results: pages, extract=extract))
    monkeypatch.setattr(rules, "llm", SimpleNamespace(complete=lambda prompt: SimpleNamespace(text=prompt)))
    monkeypatch.setattr(rules, "memory", [])
    return pages


def test_rules_are_needed_before_applying(web):
    assert rules.apply_found_rules("x").startswith("No rules saved")


def test_find_then_apply(web):
    assert rules.find_rules("zorb").startswith("Saved the rules from a, b.")  # blocked page skipped, two pages kept
    out = rules.apply_found_rules("a red zorb lands")
    assert "rules from a" in out and "rules from b" in out and "a red zorb lands" in out


def test_nothing_found(web):
    web.clear()
    assert rules.find_rules("zorb").startswith("No rules found")
