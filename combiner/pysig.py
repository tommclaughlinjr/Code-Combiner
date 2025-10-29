"""
Python signature renderer: produce outlines of class/function signatures (names only).
"""

import ast


def render_python_signatures(src_text, rel_path):
    """
    Return a simple outline of Python class/function signatures (no types/defaults).
    """
    try:
        tree = ast.parse(src_text, filename=rel_path)
    except SyntaxError:
        return f"# SyntaxError parsing {rel_path}\n"

    lines = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef):
            args = format_args(node.args)
            lines.append(f"def {node.name}({args}): ...")
        elif isinstance(node, ast.AsyncFunctionDef):
            args = format_args(node.args)
            lines.append(f"async def {node.name}({args}): ...")
        elif isinstance(node, ast.ClassDef):
            lines.append(f"class {node.name}:")
            meths = _collect_class_methods(node)
            if not meths:
                lines.append("    ...")
            else:
                lines.extend(meths)

    if not lines:
        return "# (no top-level classes or functions found)\n"
    return "\n".join(lines) + "\n"


def format_args(a):
    """
    Format arguments from an ast.arguments into a compact signature string.
    """
    parts = []
    if getattr(a, "posonlyargs", None):
        for arg in a.posonlyargs:
            parts.append(arg.arg)
        if a.posonlyargs:
            parts.append("/")
    for arg in a.args:
        parts.append(arg.arg)
    if a.vararg:
        parts.append("*" + a.vararg.arg)
    else:
        if a.kwonlyargs:
            parts.append("*")
    for arg in a.kwonlyargs:
        parts.append(arg.arg)
    if a.kwarg:
        parts.append("**" + a.kwarg.arg)
    return ", ".join(parts)


def _collect_class_methods(class_node):
    """
    Collect and format methods from a class node.
    """
    meths = []
    for b in class_node.body:
        if isinstance(b, ast.FunctionDef):
            args = format_args(b.args)
            meths.append(f"    def {b.name}({args}): ...")
        elif isinstance(b, ast.AsyncFunctionDef):
            args = format_args(b.args)
            meths.append(f"    async def {b.name}({args}): ...")
    return meths
