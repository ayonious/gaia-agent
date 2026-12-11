import itertools

from ddgs import DDGS

MAX_SEARCHES = 20  # per question, the searches made by split_search included
searches = itertools.count()


def reset_searches():
    global searches
    searches = itertools.count()


def search_allowed() -> bool:
    """Counts one search against this question's limit."""
    return next(searches) < MAX_SEARCHES


# The model picks a tool by its name, type hints and docstring.
def web_search(query: str) -> str:
    """Searches the web for a text query and returns the top results. Use it to look up facts."""
    if not search_allowed():
        return "Search limit reached. Answer with what you already found."
    results = DDGS().text(query, max_results=5)
    return "\n\n".join(f"{r['title']}\n{r['body']}\n{r['href']}" for r in results) or "No results found."


# Self-check without network: python -m tools.web_search
if __name__ == "__main__":
    from types import SimpleNamespace

    DDGS = lambda: SimpleNamespace(text=lambda query, max_results: [])
    assert [web_search("q") for _ in range(21)] == ["No results found."] * 20 + ["Search limit reached. Answer with what you already found."]
    reset_searches()
    assert web_search("q") == "No results found."
    print("OK")
