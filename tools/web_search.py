import itertools
import time

from ddgs import DDGS

MAX_SEARCHES = 20  # per question, the searches made by split_search included
searches = itertools.count()
TIMEOUT = 30  # seconds per request, the default 5 timed out half the time
WAITS = (2, 10, 60)  # seconds to wait before each retry, so 4 tries at most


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
    for wait in (*WAITS, None):
        try:
            results = DDGS(timeout=TIMEOUT).text(query, max_results=5)
            break
        except Exception:
            if wait is None:
                raise  # the model sees the error and can answer without the search
            time.sleep(wait)
    return "\n\n".join(f"{r['title']}\n{r['body']}\n{r['href']}" for r in results) or "No results found."

