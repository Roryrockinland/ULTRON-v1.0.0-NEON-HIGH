import ast
from pathlib import Path

PLUGIN_META = {
    "name": "Workspace Code Auditor & Syntax Verifier",
    "command": "code_audit",
    "description": "Audits workspace Python files for AST syntax integrity and project structure."
}


def execute(args: str) -> str:
    target_dir = Path((args or "workspace").strip() or "workspace")
    if not target_dir.exists():
        return f"[CODE AUDIT] Target path '{target_dir}' does not exist."

    py_files = list(target_dir.rglob("*.py")) if target_dir.is_dir() else [target_dir]
    if not py_files:
        return f"[CODE AUDIT] No Python files found under '{target_dir}'."

    passed = 0
    errors = []
    for f in py_files[:50]:
        try:
            ast.parse(f.read_text(encoding="utf-8"))
            passed += 1
        except SyntaxError as exc:
            errors.append(f"{f.name} (line {exc.lineno}): {exc.msg}")
        except Exception as exc:
            errors.append(f"{f.name}: {exc}")

    if not errors:
        return f"[CODE AUDIT // PASS] Verified {passed} Python file(s) in '{target_dir}' with zero syntax errors."
    return f"[CODE AUDIT // ISSUES] Passed: {passed} | Errors ({len(errors)}):\n- " + "\n- ".join(errors)
