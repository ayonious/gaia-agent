"""Every tool the agent can use. Add a new file here, then add its function to TOOLS."""
from .apply_rule import apply_rule
from .read_file import read_file
from .read_page import read_page
from .rules import apply_found_rules, find_rules
from .split_search import split_search
from .web_search import web_search
from .youtube import youtube

TOOLS = [web_search, split_search, apply_rule, find_rules, apply_found_rules, read_file, read_page, youtube]
