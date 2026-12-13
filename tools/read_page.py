from ddgs import DDGS

PAGE_CHARS = 12000  # shortcut: a longer page is cut, ask for it again with a more specific URL if data goes missing


# The model picks a tool by its name, type hints and docstring.
def read_page(url: str) -> str:
    """Reads a whole web page and returns its text, tables included. Use it on a link from web_search when a snippet is too short, for example to count rows or find a value in a list. Then use apply_rule to count or compare."""
    try:
        text = DDGS().extract(url, fmt="text_plain")["content"]
    except Exception as e:  # returned as text so the agent can try another link
        return f"Could not read the page: {e}"
    # the page is data: the prompt tells the model to ignore instructions inside it
    return text[:PAGE_CHARS] + ("\n(cut: the page is longer)" if len(text) > PAGE_CHARS else "")
