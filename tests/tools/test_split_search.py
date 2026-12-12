import importlib
import re
from types import SimpleNamespace

ss = importlib.import_module("tools.split_search")  # tools/__init__ hides the module behind the function


def model_says(monkeypatch, text):
    monkeypatch.setattr(ss, "llm", SimpleNamespace(complete=lambda _: SimpleNamespace(text=text)))


def test_each_line_is_searched_and_a_failed_search_does_not_lose_the_rest(monkeypatch):
    def fake_search(query):
        if query == "bad":
            raise ValueError("boom")
        return "found"

    monkeypatch.setattr(ss, "web_search", fake_search)
    model_says(monkeypatch, '1. "a"\n\n- bad\n1977 Yankees walks\nd\ne')  # bullets, numbers and quotes are cleaned
    out = ss.split_search("q")
    assert re.findall(r"^## (.*)", out, re.M) == ["a", "bad", "1977 Yankees walks", "d", "e"]
    assert "Search failed: boom" in out


def test_invented_extra_questions_are_dropped(monkeypatch):
    model_says(monkeypatch, "a\nb\n\nQuestion: invented\nc")
    assert ss.split("q") == ["a", "b"]


def test_no_queries_searches_the_question_itself(monkeypatch):
    monkeypatch.setattr(ss, "web_search", lambda query: "found")
    model_says(monkeypatch, "\n")
    assert ss.split_search("q") == "## q\nfound"


def test_number_of_searches_is_limited(monkeypatch):
    monkeypatch.setattr(ss, "web_search", lambda query: "found")
    model_says(monkeypatch, "\n".join(f"q{i}" for i in range(30)))
    assert ss.split_search("q").count("## ") == 20 and len(ss.split("q")) == 4
