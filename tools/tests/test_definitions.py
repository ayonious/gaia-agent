import importlib
from types import SimpleNamespace

df = importlib.import_module("tools.definitions") 


def model(monkeypatch, terms, fixed="Claus"):
    """A fake model: the term list for the first question, the rewritten draft for the second. Returns the prompts it got."""
    asked = []

    def complete(prompt):
        asked.append(prompt)
        return SimpleNamespace(text=terms if prompt.startswith("List") else fixed)

    monkeypatch.setattr(df, "llm", SimpleNamespace(complete=complete))
    monkeypatch.setattr(df, "web_search", lambda q: f"meaning of {q}")
    return asked


def test_terms_are_looked_up_and_the_draft_is_rewritten(monkeypatch):
    asked = model(monkeypatch, '- "first name"\n- nationality\nthird term')
    assert df.apply_definitions("What is the first name?", "Claus Peter") == "Claus"
    meanings = asked[1]
    assert "meaning of first name meaning definition" in meanings and "meaning of nationality" in meanings and "third term" not in meanings


def test_no_terms_keeps_the_draft_without_a_search(monkeypatch):
    asked = model(monkeypatch, "None")
    assert df.apply_definitions("2+2?", "4") == "4" and len(asked) == 1


def test_a_failure_keeps_the_draft(monkeypatch):
    model(monkeypatch, "first name")
    monkeypatch.setattr(df, "web_search", lambda q: 1 / 0)
    assert df.apply_definitions("q", "draft") == "draft"


def test_an_answer_with_words_not_in_the_draft_is_rejected(monkeypatch):
    model(monkeypatch, "first name", fixed="Weikert")
    assert df.apply_definitions("q", "Claus Peter") == "Claus Peter"
