import importlib

import pytest

apply_rule = importlib.import_module("tools.apply_rule").apply_rule  # tools/__init__ hides the module behind the function


@pytest.mark.parametrize("code, expected", [
    ("2 + 2", "4"),
    ("'tfel'[::-1]", "left"),
    ("', '.join(sorted(x for x in ['plum', 'celery', 'basil'] if x != 'plum'))", "basil, celery"),
    ("import math\nprint(round(math.pi * 7**2, 2))", "153.94"),
])
def test_runs_code(code, expected):
    assert apply_rule(code) == expected


@pytest.mark.parametrize("code", ["import os", "open('/etc/hosts').read()", "().__class__", "exec('1')", "1/0"])
def test_blocked_or_broken_code_is_reported_not_raised(code):
    assert apply_rule(code).startswith("Code failed")
