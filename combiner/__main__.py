"""
Module entrypoint for `python -m combiner`.
Creates combiner.toml on first run; otherwise reads config and writes a snapshot.
"""

import os
import sys

from combiner.api import combine_into_stream
from combiner.config import ensure_project_config, load_effective_config
from combiner.tree import render_tree


def _write_header(out, title):
    """
    Write a visible section header to the output stream.
    """
    out.write("\n")
    out.write("=" * 80 + "\n")
    out.write(f"{title}\n")
    out.write("=" * 80 + "\n\n")


def main():
    """
    Run the combiner in the current working directory.
    """
    root = os.getcwd()
    created = ensure_project_config(root)
    if created:
        print("Created combiner.toml in the current directory. Edit it, then run python -m combiner again.")
        sys.exit(1)

    cfg = load_effective_config(root)
    out_path = os.path.join(root, cfg["combine"]["output_file"])

    try:
        with open(out_path, "w", encoding="utf-8", newline="\n") as out:
            if cfg["tree"]["enabled"]:
                _write_header(out, "DIRECTORY TREE")
                out.write(render_tree(root, cfg))
            _write_header(out, "COMBINED CODE")
            summary = combine_into_stream(root, out, cfg)
    except OSError as exc:
        print(f"Error writing snapshot: {exc}", file=sys.stderr)
        sys.exit(1)

    print("Snapshot written.")
    print(f"Output file: {out_path}")
    print(f"Files included: {summary['files_included']}")
    print(f"Files skipped: {summary['files_skipped']}")
    print(f"Bytes written: {summary['bytes_written']}")
    print(f"SHA256: {summary['sha256']}")
    sys.exit(0)


if __name__ == "__main__":
    main()
