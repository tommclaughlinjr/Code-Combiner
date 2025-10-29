"""
Configuration loading, defaults, and normalization for combiner.
"""

import os

try:
    import tomllib
except Exception:
    tomllib = None

try:
    import tomli
except Exception:
    tomli = None

_DEFAULT_TOML = """# combiner.toml

[common]
# When true, remove Python docstrings in FULL mode output.
strip_docstrings = false

[combine]
# Output file written in the current working directory.
output_file = "combined_code.txt"

# Extensions included when a path is handled in FULL mode.
include_exts = [".py", ".md", ".toml", ".yaml", ".yml", ".json", ".js", 
                ".ts", ".tsx", ".css", ".html", ".txt", ".sh", ".cfg", ".ini"]

# Skip likely-binary files (heuristic).
skip_binary = true

# Ordered, deepest-prefix-wins rules for handling paths.
# Path is a POSIX-style prefix relative to project root.
# Modes:
#   full          → include file content (subject to include_exts)
#   py_signatures → outline of Python classes/functions for .py
#   skip          → skip everything under this prefix
# Uncomment and edit as needed:
# [[combine.rules]]
# path = "src"
# mode = "full"
#
# [[combine.rules]]
# path = "services"
# mode = "py_signatures"
#
# [[combine.rules]]
# path = "legacy"
# mode = "skip"

[tree]
# Tree rendering is independent of .gitignore.
enabled = true
include_hidden = true
follow_symlinks = false
max_depth = 0
show_counts = false
exclude_dirs = [".git", ".venv", "node_modules", "__pycache__", "dist", "build"]
exclude_files = ["*.pyc", "*.pyo", "*.swp", "*.tmp", "*.log"]
"""


def ensure_project_config(root):
    """
    Ensure a combiner.toml exists at root, creating the default if missing.
    Returns True if created, False if already present.
    """
    path = os.path.join(root, "combiner.toml")
    if os.path.exists(path):
        return False
    with open(path, "w", encoding="utf-8", errors="replace", newline="\n") as fw:
        fw.write(_DEFAULT_TOML)
    return True


def load_effective_config(root):
    """
    Load the effective configuration by merging built-in defaults, user config, and project config.
    The result is normalized with expected keys and default values.
    """
    base = _parse_toml_text(_DEFAULT_TOML)
    user = _load_user_config()
    merged = _deep_merge(base, user)
    project = _load_project_config(root)
    final = _deep_merge(merged, project)
    return _normalize_config(final)


def _load_user_config():
    """
    Load user config from ~/.config/combiner/config.toml if present.
    """
    home = os.path.expanduser("~")
    path = os.path.join(home, ".config", "combiner", "config.toml")
    if not os.path.exists(path):
        return {}
    return _parse_toml_file(path)


def _load_project_config(root):
    """
    Load project config from <root>/combiner.toml if present.
    """
    path = os.path.join(root, "combiner.toml")
    if not os.path.exists(path):
        return {}
    return _parse_toml_file(path)


def _parse_toml_file(path):
    """
    Parse a TOML file to a dict using tomllib or tomli.
    """
    data = {}
    with open(path, "rb") as fh:
        content = fh.read()
    if tomllib is not None:
        data = tomllib.loads(content.decode("utf-8", errors="replace"))
    elif tomli is not None:
        data = tomli.loads(content.decode("utf-8", errors="replace"))
    else:
        raise RuntimeError("Python 3.11+ tomllib or external tomli is required to parse TOML")
    return data


def _parse_toml_text(text):
    """
    Parse a TOML string to a dict using tomllib or tomli.
    """
    if tomllib is not None:
        return tomllib.loads(text)
    if tomli is not None:
        return tomli.loads(text)
    raise RuntimeError("Python 3.11+ tomllib or external tomli is required to parse TOML")


def _deep_merge(base, override):
    """
    Deep-merge two dictionaries with last-writer-wins semantics.
    Lists are replaced by the override value rather than extended.
    """
    if not isinstance(base, dict) or not isinstance(override, dict):
        return override if override is not None else base
    result = dict(base)
    for key, val in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(val, dict):
            result[key] = _deep_merge(result[key], val)
        else:
            result[key] = val
    return result


def _normalize_config(cfg):
    """
    Ensure expected keys exist with sane defaults and correct types.
    """
    cfg = dict(cfg or {})
    cfg.setdefault("common", {})
    cfg.setdefault("combine", {})
    cfg.setdefault("tree", {})

    common = cfg["common"]
    combine = cfg["combine"]
    tree = cfg["tree"]

    common.setdefault("strip_docstrings", False)

    combine.setdefault("output_file", "combined_code.txt")
    combine.setdefault("include_exts", [])
    combine.setdefault("skip_binary", True)
    combine.setdefault("rules", [])

    tree.setdefault("enabled", True)
    tree.setdefault("include_hidden", True)
    tree.setdefault("follow_symlinks", False)
    tree.setdefault("max_depth", 0)
    tree.setdefault("show_counts", False)
    tree.setdefault("exclude_dirs", [])
    tree.setdefault("exclude_files", [])

    return cfg
