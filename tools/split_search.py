import re

from llama_index.llms.ollama import Ollama

from .web_search import MAX_SEARCHES, web_search

llm = Ollama(model="qwen2:7b", base_url="http://127.0.0.1:11434", request_timeout=120.0, temperature=0)

SPLIT = """Split the question into at most {limit} short web search queries, each looking up one single fact. Write only as many as the question needs.
Every query must name its subject. Write one query per line, with no labels and nothing else.

Question: Which is taller, the Eiffel Tower or the Statue of Liberty?
Eiffel Tower height
Statue of Liberty height

Question: """


def split(prompt: str, limit: int = 4) -> list[str]:
    """Asks the model for a list and returns up to `limit` of its lines, without bullets or numbers."""
    # a small model often goes on to invent more "Question:" examples: drop them
    lines = llm.complete(prompt).text.strip().split("Question:")[0].splitlines()
    return [q for line in lines if (q := re.sub(r"^\s*(?:[-*•]|\d+[.)])\s+", "", line).strip(' "'))][:limit]


def split_search(question: str) -> str:
    """Splits a question that needs several facts into single web searches and returns the results of each. Pass the full question."""
    queries = split(SPLIT.format(limit=MAX_SEARCHES) + question, MAX_SEARCHES)
    results = []
    for query in queries or [question]:
        try:
            found = web_search(query)
        except Exception as e:  # one failed search must not lose the others
            found = f"Search failed: {e}"
        results.append(f"## {query}\n{found}")
    return "\n\n".join(results)

