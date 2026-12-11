from smolagents.local_python_executor import LocalPythonExecutor


def apply_rule(code: str) -> str:
    """Runs Python code to apply a rule to data and returns the result. Use it for any operation: math, counting, sorting, filtering, comparing, dates, reversing or changing text, checking tables. Put the data from the question or search results into the code and end with the result."""
    # The model reads web pages, so no plain exec(): this interpreter blocks files, os and most imports.
    # shortcut: not a real sandbox, use a smolagents remote executor if untrusted people can ask questions
    run = LocalPythonExecutor(additional_authorized_imports=[])
    run.send_tools({})
    try:
        done = run(code)
    except Exception as e:  # returned as text so the agent can fix its code
        return f"Code failed: {e}"
    return f"{done.logs}{'' if done.output is None else done.output}".strip() or "No result: end the code with the value you want."


# Self-check: python -m tools.apply_rule
if __name__ == "__main__":
    assert apply_rule("2 + 2") == "4"
    assert apply_rule("'tfel'[::-1]") == "left"
    assert apply_rule("', '.join(sorted(x for x in ['plum', 'celery', 'basil'] if x != 'plum'))") == "basil, celery"
    assert apply_rule("import math\nprint(round(math.pi * 7**2, 2))") == "153.94"
    for bad in ("import os", "open('/etc/hosts').read()", "().__class__", "exec('1')", "1/0"):
        assert apply_rule(bad).startswith("Code failed"), bad
    print("OK")
