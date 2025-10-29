"""
Library API for building the combined code snapshot using configuration files.
"""

import hashlib
import io
import os
import sys
import traceback

from ast import parse, walk, Module, FunctionDef, AsyncFunctionDef, ClassDef, Expr, Constant, Str

from combiner.config import load_effective_config
from combiner.gitignore import build_ignore_matcher
from combiner.pysig import render_python_signatures
from combiner.utils import is_binary_bytes
from combiner.utils import normalize_posix
from combiner.utils import iter_files_deterministic


def write_snapshot(root):
    """
    Write a full snapshot file using config under the given root.
    Returns a summary dict with output_file, files_included, files_skipped, bytes_written, sha256.
    """
    cfg = load_effective_config(root)
    out_path = os.path.join(root, cfg["combine"]["output_file"])
    with open(out_path, "w", encoding="utf-8", errors="replace", newline="\n") as out:
        summary = combine_into_stream(root, out, cfg)
    summary["output_file"] = out_path
    return summary


def combine_into_stream(root, out, cfg):
    """
    Write the combined code section to an open text stream using the provided cfg.
    Honors .gitignore for files to consider and per-path rules for content selection.
    Returns a summary dict with files_included, files_skipped, bytes_written, sha256.
    """
    combine_cfg = cfg.get("combine", {})
    common_cfg = cfg.get("common", {})
    include_exts = list(combine_cfg.get("include_exts", []))
    rules = list(combine_cfg.get("rules", []))
    skip_binary = bool(combine_cfg.get("skip_binary", True))
    strip_docstrings = bool(common_cfg.get("strip_docstrings", False))
    include_hidden = bool(cfg.get("tree", {}).get("include_hidden", True))
    exclude_dirs = list(cfg.get("tree", {}).get("exclude_dirs", []))
    exclude_files = list(cfg.get("tree", {}).get("exclude_files", []))

    # Always exclude the configured output file and the project config from the snapshot.
    auto_excludes = set(x for x in [combine_cfg.get("output_file", ""), "combiner.toml"] if x)
    exclude_files = list(set(exclude_files).union(auto_excludes))

    ignore_matcher = build_ignore_matcher(root)

    files_included = 0
    files_skipped = 0
    bytes_written = 0
    hasher = hashlib.sha256()

    for rel_path, abs_path in iter_files_deterministic(root):
        if not _eligible_path(rel_path, include_hidden, exclude_dirs, exclude_files):
            files_skipped += 1
            continue
        if ignore_matcher(rel_path):
            files_skipped += 1
            continue

        mode = _pick_mode(rel_path, rules) or "full"
        if mode == "skip":
            files_skipped += 1
            continue

        try:
            with open(abs_path, "rb") as fh:
                head = fh.read(8192)
                if skip_binary and is_binary_bytes(head):
                    files_skipped += 1
                    continue
                fh.seek(0)
                content_bytes = fh.read()
            text = content_bytes.decode("utf-8", errors="replace")
        except Exception:
            files_skipped += 1
            _print_once_per_path(rel_path, traceback.format_exc())
            continue

        block_header = "===== BEGIN FILE " + rel_path + " =====\n"
        block_footer = "===== END FILE =====\n"

        if mode == "py_signatures":
            if not rel_path.lower().endswith(".py"):
                files_skipped += 1
                continue
            rendered = render_python_signatures(text, rel_path)
            _write_and_hash(out, hasher, block_header)
            _write_and_hash(out, hasher, rendered if rendered.endswith("\n") else rendered + "\n")
            _write_and_hash(out, hasher, block_footer)
            files_included += 1
            bytes_written += len((block_header + rendered + ("" if rendered.endswith("\n") else "\n") + block_footer).encode("utf-8"))
            continue

        if mode == "full":
            if not _should_include_by_ext(rel_path, include_exts):
                files_skipped += 1
                continue
            if rel_path.endswith(".py") and strip_docstrings:
                text = _strip_py_docstrings(text)
            normalized = text.replace("\r\n", "\n").replace("\r", "\n")
            _write_and_hash(out, hasher, block_header)
            _write_and_hash(out, hasher, normalized)
            if not normalized.endswith("\n"):
                _write_and_hash(out, hasher, "\n")
            _write_and_hash(out, hasher, block_footer)
            files_included += 1
            bytes_written += len((block_header + normalized + ("" if normalized.endswith("\n") else "\n") + block_footer).encode("utf-8"))
            continue

        files_skipped += 1

    summary = {
        "output_file": None,
        "files_included": files_included,
        "files_skipped": files_skipped,
        "bytes_written": bytes_written,
        "sha256": hasher.hexdigest(),
    }
    return summary


def _write_and_hash(out, hasher, text):
    """
    Write text to the stream and update the sha256 hasher.
    """
    out.write(text)
    hasher.update(text.encode("utf-8"))


def _eligible_path(rel_path, include_hidden, exclude_dirs, exclude_files):
    """
    Return True if the path passes hidden and include/exclude filters.
    Tree filters here are used solely to remove hidden and explicit excludes from the combined section.
    """
    if _has_hidden_component(rel_path) and not include_hidden:
        return False
    if _is_excluded_by_dir(rel_path, exclude_dirs):
        return False
    if _is_excluded_by_file(rel_path, exclude_files):
        return False
    return True


def _has_hidden_component(rel_path):
    """
    Return True if any component of rel_path (POSIX-like) is hidden (dot-prefixed).
    """
    parts = normalize_posix(rel_path).split("/")
    for part in parts:
        if part.startswith(".") and part not in (".", ".."):
            return True
    return False


def _is_excluded_by_dir(rel_path, patterns):
    """
    Return True if rel_path resides under any directory matched by patterns (glob).
    """
    if not patterns:
        return False
    posix = normalize_posix(rel_path)
    for pat in patterns:
        dir_pat = pat.rstrip("/") + "/**"
        if _fnmatch_any(posix, [dir_pat]) or _fnmatch_any(posix + "/", [pat]):
            return True
    return False


def _is_excluded_by_file(rel_path, patterns):
    """
    Return True if rel_path matches any file exclude pattern (glob).
    """
    if not patterns:
        return False
    posix = normalize_posix(rel_path)
    return _fnmatch_any(posix, patterns)


def _fnmatch_any(path, patterns):
    """
    Return True if path matches any of the glob patterns.
    """
    import fnmatch as _fnmatch  # local import to keep namespace minimal
    for pat in patterns:
        if _fnmatch.fnmatch(path, pat):
            return True
    return False


def _should_include_by_ext(rel_path, include_exts):
    """
    Return True if the rel_path ends with one of the configured extensions.
    """
    if not include_exts:
        return False
    lower = rel_path.lower()
    for ext in include_exts:
        if lower.endswith(ext.lower()):
            return True
    return False


def _pick_mode(rel_path, rules):
    """
    Return the mode for rel_path using deepest prefix match over `rules`.
    Each rule is a dict with keys: path, mode.
    """
    posix = normalize_posix(rel_path)
    best = None
    for rule in rules or []:
        raw = str(rule.get("path", "")).rstrip("/")
        if not raw:
            continue
        px = normalize_posix(raw)
        if posix == px or posix.startswith(px + "/"):
            if best is None or len(px) > len(best[0]):
                best = (px, rule.get("mode", "full"))
    return best[1] if best else None


def _strip_py_docstrings(source_text):
    """
    Remove module/class/function docstrings without altering other triple-quoted strings, using AST spans.
    """
    try:
        tree = parse(source_text)
    except Exception:
        return source_text

    lines = source_text.splitlines()
    spans = []
    _collect_docstring_spans(tree, spans)
    if not spans:
        return source_text

    keep = [True] * len(lines)
    for start, end in spans:
        s = max(1, start)
        e = max(s, end)
        i = s - 1
        while i < e and i < len(keep):
            keep[i] = False
            i += 1

    out_lines = []
    i = 0
    while i < len(lines):
        if keep[i]:
            out_lines.append(lines[i])
        i += 1
    return "\n".join(out_lines)


def _collect_docstring_spans(tree, spans):
    """
    Populate spans with (lineno, end_lineno) pairs for real docstrings.
    """
    for node in walk(tree):
        if isinstance(node, (Module, ClassDef, FunctionDef, AsyncFunctionDef)):
            if not node.body:
                continue
            first = node.body[0]
            if isinstance(first, Expr) and _is_string_expr(first):
                lineno = getattr(first, "lineno", None)
                end_lineno = getattr(first, "end_lineno", None)
                if lineno is not None and end_lineno is not None:
                    spans.append((lineno, end_lineno))


def _is_string_expr(expr_node):
    """
    Return True if expr_node.value is a string literal for Python 3.8+ AST variants.
    """
    value = getattr(expr_node, "value", None)
    if isinstance(value, Str):
        return True
    if isinstance(value, Constant) and isinstance(value.value, str):
        return True
    return False


_PRINTED = {}


def _print_once_per_path(rel_path, message):
    """
    Print a message once per relative path to avoid noisy repeated errors.
    """
    key = rel_path
    if key in _PRINTED:
        return
    _PRINTED[key] = True
    print("Warning for", rel_path, file=sys.stderr)
    print(message, file=sys.stderr)
