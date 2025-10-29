"""
Directory tree rendering for combiner.
"""

import fnmatch
import os


def _is_hidden(name):
    """
    Return True if name looks hidden (dotfile or dotdir).
    """
    return name.startswith(".")


def _filter_names(names, patterns, include_hidden, auto_file_excludes):
    """
    Filter a list of names by hidden, glob patterns, and automatic file excludes.
    """
    result = []
    for n in names:
        if n in auto_file_excludes:
            continue
        if not include_hidden and _is_hidden(n):
            continue
        skip = False
        for pat in patterns or []:
            if fnmatch.fnmatch(n, pat):
                skip = True
                break
        if not skip:
            result.append(n)
    return result


def _sorted_casefold(items):
    """
    Sort items case-insensitively with stable order.
    """
    return sorted(items, key=lambda s: s.casefold())


def _scandir_children(path, cfg):
    """
    Return (dirs, files) at path after applying filters.
    """
    include_hidden = bool(cfg["tree"]["include_hidden"])
    exclude_dirs = set(cfg["tree"]["exclude_dirs"] or [])
    exclude_files = cfg["tree"]["exclude_files"] or []

    # Always exclude the configured output file and combiner.toml from the tree.
    auto_file_excludes = set(x for x in [cfg["combine"]["output_file"], "combiner.toml"] if x)

    dirs = []
    files = []
    try:
        with os.scandir(path) as it:
            for entry in it:
                name = entry.name
                if entry.is_dir(follow_symlinks=bool(cfg["tree"]["follow_symlinks"])):
                    if name in exclude_dirs:
                        continue
                    if not include_hidden and _is_hidden(name):
                        continue
                    dirs.append(name)
                else:
                    files.append(name)
    except OSError:
        return [], []

    dirs = _sorted_casefold(_filter_names(dirs, [], include_hidden, set()))
    files = _sorted_casefold(_filter_names(files, exclude_files, include_hidden, auto_file_excludes))
    return dirs, files


def _format_dir_label(name, path, cfg):
    """
    Format a directory label, optionally with immediate child counts.
    """
    if not cfg["tree"]["show_counts"]:
        return f"{name}/"
    try:
        d, f = _scandir_children(path, cfg)
        return f"{name}/ ({len(d)} dirs, {len(f)} files)"
    except Exception:
        return f"{name}/"


def _build_tree_lines(root, rel, prefix, lines, cfg, depth):
    """
    Recursively build tree lines with proper ASCII branches.
    """
    max_depth = int(cfg["tree"]["max_depth"] or 0)
    full_path = os.path.join(root, rel) if rel else root
    if max_depth and depth > max_depth:
        return
    dirs, files = _scandir_children(full_path, cfg)
    entries = [(d, True) for d in dirs] + [(f, False) for f in files]
    for idx, (name, is_dir) in enumerate(entries):
        is_last = idx == len(entries) - 1
        branch = "└─ " if is_last else "├─ "
        if is_dir:
            sub_path = os.path.join(full_path, name)
            label = _format_dir_label(name, sub_path, cfg)
        else:
            label = name
        lines.append(f"{prefix}{branch}{label}")
        if is_dir:
            next_rel = os.path.join(rel, name) if rel else name
            next_prefix = f"{prefix}{'    ' if is_last else '│   '}"
            _build_tree_lines(root, next_rel, next_prefix, lines, cfg, depth + 1)


def render_tree(root, cfg):
    """
    Return the full directory tree as a single string.
    """
    root_name = os.path.basename(os.path.abspath(root))
    lines = []
    lines.append(f"{root_name}/")
    _build_tree_lines(root, "", "", lines, cfg, 1)
    return "\n".join(lines) + "\n"
