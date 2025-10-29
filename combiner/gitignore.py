"""
Matcher for .gitignore in the working directory. Uses pathspec if available, else a conservative fallback.
"""

import fnmatch
import os

try:
    import pathspec
except Exception:
    pathspec = None


class NoopMatcher:
    """
    Matcher that never ignores anything.
    """

    def __call__(self, posix_rel_path):
        """
        Always return False for any path.
        """
        return False


class PathspecMatcher:
    """
    Matcher backed by the pathspec library using gitwildmatch semantics.
    """

    def __init__(self, spec):
        """
        Initialize with a compiled spec.
        """
        self.spec = spec

    def __call__(self, posix_rel_path):
        """
        Return True if the path matches the ignore spec.
        """
        return self.spec.match_file(posix_rel_path)


class FallbackMatcher:
    """
    Simple gitignore-like matcher using fnmatch with negations and last-wins semantics.
    """

    def __init__(self, compiled):
        """
        Initialize with compiled pattern tuples.
        """
        self.compiled = compiled

    def __call__(self, posix_rel_path):
        """
        Return True if the path matches the fallback rules.
        """
        return _match_fallback(self.compiled, posix_rel_path)


def build_ignore_matcher(root):
    """
    Build and return a callable that takes a POSIX-style relative path and returns True if it is ignored.
    Only the .gitignore in the given root and .git/info/exclude are considered.
    """
    patterns = _load_patterns(root)
    if pathspec is not None and patterns:
        spec = pathspec.PathSpec.from_lines("gitwildmatch", patterns)
        return PathspecMatcher(spec)
    if not patterns:
        return NoopMatcher()
    compiled = _compile_fallback(patterns)
    return FallbackMatcher(compiled)


def _load_patterns(root):
    """
    Load ignore lines from .gitignore and .git/info/exclude in the root directory.
    """
    patterns = []
    p1 = os.path.join(root, ".gitignore")
    p2 = os.path.join(root, ".git", "info", "exclude")
    for p in (p1, p2):
        if os.path.exists(p):
            with open(p, "r", encoding="utf-8", errors="replace") as fh:
                for line in fh:
                    s = line.strip("\n")
                    if not s.strip():
                        continue
                    if s.lstrip().startswith("#"):
                        continue
                    patterns.append(s)
    return patterns


def _compile_fallback(patterns):
    """
    Compile fallback patterns into a structure that preserves negations and order.
    """
    compiled = []
    for pat in patterns:
        neg = False
        raw = pat.strip()
        if raw.startswith("!"):
            neg = True
            raw = raw[1:].strip()
        compiled.append((neg, raw))
    return compiled


def _match_fallback(compiled, posix_rel_path):
    """
    Simple gitignore-like matcher using fnmatch and last-wins semantics with negations.
    This is not fully spec-compliant but works reasonably for typical patterns.
    """
    matched = False
    for neg, pat in compiled:
        if not pat:
            continue
        candidate = posix_rel_path[:-1] if posix_rel_path.endswith("/") and not pat.endswith("/") else posix_rel_path
        if pat.endswith("/"):
            folder_pat = pat + "**"
            if fnmatch.fnmatch(candidate, folder_pat) or fnmatch.fnmatch(candidate + "/", pat):
                matched = not neg
        else:
            if fnmatch.fnmatch(candidate, pat):
                matched = not neg
    return matched
