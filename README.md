# Combiner

Combine project files into a single snapshot with two sections: DIRECTORY TREE and COMBINED CODE. Reads a local `combiner.toml` and the repository `.gitignore`. Run via `python -m combiner`. No CLI flags.

## Requirements

- Python 3.8+
- On Python < 3.11, `tomli` is auto-installed. `pathspec` is used for `.gitignore` support.

## Install

From your local checkout:

```bash
pip install -e .
```

To upgrade after edits:

```bash
pip install -e . --upgrade
```

Uninstall:

```bash
pip uninstall combiner
```

## Quick start

In any project directory:

1. First run (creates config, then exits):
   ```bash
   python -m combiner
   ```
   Output: `Created combiner.toml in the current directory. Edit it, then run python -m combiner again.`

2. Edit `combiner.toml` (see Config below).

3. Run again to produce the snapshot:
   ```bash
   python -m combiner
   ```

4. The snapshot (default `combined_code.txt`) will contain:
   - A DIRECTORY TREE section (independent of `.gitignore`).
   - A COMBINED CODE section (honors `.gitignore` + your rules).

## Configuration (combiner.toml)

On first run, a default `combiner.toml` is created. Edit it to control behavior.

### Minimal example

```toml
[common]
strip_docstrings = false

[combine]
output_file  = "combined_code.txt"
include_exts = [".py", ".md", ".toml", ".yaml", ".yml", ".json", ".js", ".ts", ".tsx", ".css", ".html", ".txt", ".sh", ".cfg", ".ini"]
skip_binary  = true

# Ordered, deepest-prefix-wins rules. Paths are POSIX-style prefixes.
# Modes: "full", "py_signatures", "skip"
[[combine.rules]]
path = "src"
mode = "full"

[[combine.rules]]
path = "services"
mode = "py_signatures"

[[combine.rules]]
path = "legacy"
mode = "skip"

[tree]
enabled         = true
include_hidden  = true
follow_symlinks = false
max_depth       = 0
show_counts     = false
exclude_dirs    = [".git", ".venv", "node_modules", "__pycache__", "dist", "build"]
exclude_files   = ["combined_code.txt", "*.pyc", "*.pyo", "*.swp", "*.tmp", "*.log"]
```

### Rules and modes

- `full`: include file contents if the filename ends with any `combine.include_exts` entry.
- `py_signatures`: for `.py` files only, include an outline of classes/functions (names and arg names; no types/defaults). Non-`.py` files under this rule are skipped.
- `skip`: exclude everything under the prefix.
- Deepest-prefix-wins: among matching rules, the one with the longest `path` takes precedence.
- If no rule matches a file, `full` is used by default.

### Tree rendering

- The `[tree]` section controls only the DIRECTORY TREE.
- The tree does **not** use `.gitignore`; it uses `tree.exclude_dirs` and `tree.exclude_files`.
- `include_hidden=false` hides dotfiles/directories.
- `max_depth=0` means unlimited.

## Git ignore behavior

- The COMBINED CODE section honors the project’s `.gitignore` (and `.git/info/exclude`) if present.
- The DIRECTORY TREE section ignores `.gitignore` and uses `[tree]` filters instead (by design, so you can see structure even for ignored paths if you choose).

## Output details

- Deterministic file order.
- Binary-heuristic skip when `skip_binary=true` (null bytes or high non-text ratio).
- Optional Python docstring stripping in `full` mode when `common.strip_docstrings=true`.
- Summary printed to stdout: counts, bytes written, and SHA-256 of written content.

## Combine this repo itself

Yes. Ensure the output file is excluded to prevent self-ingestion loops.

1. Add to `.gitignore` or `tree.exclude_files`:
   ```
   /combined_code.txt
   ```
2. Optionally add a rule for this package:
   ```toml
   [[combine.rules]]
   path = "combiner"
   mode = "py_signatures"
   ```
3. Run:
   ```bash
   python -m combiner
   ```

## Tips

- Paths in rules are POSIX-style (use `/`), relative to the project root where you run the tool.
- `include_exts` is only consulted for `full` mode; it has no effect on `py_signatures`.
- Consider excluding build artifacts (dist, build, egg-info) in `tree.exclude_dirs`.

## Troubleshooting

- `Error: Python 3.11+ tomllib or external tomli is required`
  - Your environment is missing both stdlib `tomllib` and the `tomli` backport. Reinstall the package (it declares `tomli` for `python_version<'3.11'`) or install `tomli` manually.

- Snapshot file appears in the output again
  - Ensure `combined_code.txt` is ignored by `.gitignore` or `tree.exclude_files`.

## Development

- Editable install during development:
  ```bash
  pip install -e .
  ```
- Run the module in any project to generate its snapshot:
  ```bash
  python -m combiner
  ```
- Version is defined in `combiner/__init__.py`.

