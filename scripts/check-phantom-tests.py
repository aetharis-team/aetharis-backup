#!/usr/bin/env python3
"""Detect phantom tests: test functions that contain no assertions.

A phantom test is a test_* function with no:
- assert statement
- pytest.raises context manager
- Mock assertion (assert_called*, assert_awaited*, assert_has_calls, etc.)

False positive exclusions:
- Function name contains: does_not_raise, no_error, no_crash, smoke, no_exception
- Docstring/comments contain: "should not raise", "does not raise", "no error"
"""

import ast
import sys
from pathlib import Path

# Mock assertion method patterns
MOCK_ASSERT_METHODS = {
    "assert_called",
    "assert_called_once",
    "assert_called_with",
    "assert_called_once_with",
    "assert_any_call",
    "assert_has_calls",
    "assert_not_called",
    "assert_awaited",
    "assert_awaited_once",
    "assert_awaited_with",
    "assert_awaited_once_with",
    "assert_any_await",
    "assert_has_awaits",
    "assert_not_awaited",
}

# Function name patterns that indicate intentional no-assert tests
FP_NAME_PATTERNS = {
    "does_not_raise", "does_not_crash", "no_error", "no_crash",
    "smoke", "no_exception",
}

# Docstring/comment patterns (lowercase)
FP_DOC_PATTERNS = {
    "should not raise", "does not raise", "does not crash",
    "no error", "no exception", "can have", "should succeed",
}


def _is_fixture(node: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
    """Check if a function is decorated with @pytest.fixture."""
    for dec in node.decorator_list:
        # @pytest.fixture
        if isinstance(dec, ast.Attribute) and dec.attr == "fixture":
            if isinstance(dec.value, ast.Name) and dec.value.id == "pytest":
                return True
        # @pytest.fixture(...)
        if isinstance(dec, ast.Call):
            func = dec.func
            if isinstance(func, ast.Attribute) and func.attr == "fixture":
                if isinstance(func.value, ast.Name) and func.value.id == "pytest":
                    return True
        # @fixture (direct import)
        if isinstance(dec, ast.Name) and dec.id == "fixture":
            return True
    return False


def has_assertion(node: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
    """Check if a function body contains any assertion-like statement."""
    for child in ast.walk(node):
        # assert statement
        if isinstance(child, ast.Assert):
            return True
        # pytest.raises(...) as context manager
        if isinstance(child, ast.With):
            for item in child.items:
                ctx = item.context_expr
                if isinstance(ctx, ast.Call) and _is_pytest_raises(ctx):
                    return True
        # async with pytest.raises(...)
        if isinstance(child, ast.AsyncWith):
            for item in child.items:
                ctx = item.context_expr
                if isinstance(ctx, ast.Call) and _is_pytest_raises(ctx):
                    return True
        # Any method/function call whose name starts with "assert_"
        # Catches mock assertions, pd.testing.assert_frame_equal, etc.
        if isinstance(child, ast.Call):
            func = child.func
            if isinstance(func, ast.Attribute) and func.attr.startswith("assert_"):
                return True
            if isinstance(func, ast.Name) and func.id.startswith("assert_"):
                return True
    return False


def _is_pytest_raises(call: ast.Call) -> bool:
    """Check if a Call node is pytest.raises(...)."""
    func = call.func
    if isinstance(func, ast.Attribute) and func.attr == "raises":
        if isinstance(func.value, ast.Name) and func.value.id == "pytest":
            return True
    return False


def is_false_positive(node: ast.FunctionDef | ast.AsyncFunctionDef, source_lines: list[str]) -> bool:
    """Check if a test function is an expected false positive."""
    name = node.name.lower()
    for pattern in FP_NAME_PATTERNS:
        if pattern in name:
            return True

    # Check docstring
    docstring = ast.get_docstring(node)
    if docstring:
        doc_lower = docstring.lower()
        for pattern in FP_DOC_PATTERNS:
            if pattern in doc_lower:
                return True

    # Check inline comments in the function body range
    start = node.lineno - 1
    end = node.end_lineno if node.end_lineno else start + 1
    for line in source_lines[start:end]:
        line_lower = line.lower().strip()
        if line_lower.startswith("#"):
            for pattern in FP_DOC_PATTERNS:
                if pattern in line_lower:
                    return True

    return False


def scan_file(filepath: Path) -> list[tuple[str, int]]:
    """Scan a test file for phantom tests. Returns list of (func_name, lineno)."""
    try:
        source = filepath.read_text()
        tree = ast.parse(source, filename=str(filepath))
    except (SyntaxError, UnicodeDecodeError):
        return []

    source_lines = source.splitlines()
    phantoms = []

    # Collect top-level and class-level test functions only (not nested)
    test_funcs: list[ast.FunctionDef | ast.AsyncFunctionDef] = []
    for node in ast.iter_child_nodes(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            test_funcs.append(node)
        elif isinstance(node, ast.ClassDef):
            for child in ast.iter_child_nodes(node):
                if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    test_funcs.append(child)

    for node in test_funcs:
        if not node.name.startswith("test_"):
            continue
        if _is_fixture(node):
            continue
        if is_false_positive(node, source_lines):
            continue
        if not has_assertion(node):
            phantoms.append((node.name, node.lineno))

    return phantoms


def main() -> int:
    count_only = "--count-only" in sys.argv
    test_dir = Path("backend/tests")

    if not test_dir.exists():
        print(f"[ERROR] {test_dir} not found", file=sys.stderr)
        return 1

    all_phantoms: list[tuple[Path, str, int]] = []

    for test_file in sorted(test_dir.rglob("test_*.py")):
        phantoms = scan_file(test_file)
        for func_name, lineno in phantoms:
            all_phantoms.append((test_file, func_name, lineno))

    if count_only:
        print(len(all_phantoms))
        return 0

    if all_phantoms:
        print(f"Phantom tests found: {len(all_phantoms)}\n")
        for filepath, func_name, lineno in all_phantoms:
            print(f"  {filepath}:{lineno}  {func_name}")
        print()
    else:
        print("No phantom tests found.")

    return 0


if __name__ == "__main__":
    sys.exit(main())
