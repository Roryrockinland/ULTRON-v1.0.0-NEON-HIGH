from __future__ import annotations

import ast
import operator
import re
from typing import Any, Dict

from core.engine.module_loader import BaseCoreModule

_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
    ast.Mod: operator.mod,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}


def _safe_eval_expr(expr: str) -> float:
    node = ast.parse(expr, mode="eval").body

    def _eval(n: ast.AST) -> float:
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return float(n.value)
        if isinstance(n, ast.BinOp) and type(n.op) in _OPS:
            return _OPS[type(n.op)](_eval(n.left), _eval(n.right))
        if isinstance(n, ast.UnaryOp) and type(n.op) in _OPS:
            return _OPS[type(n.op)](_eval(n.operand))
        raise ValueError("Unsupported math expression")

    return _eval(node)


class TutorSolverModule(BaseCoreModule):
    name = "tutor_solver"
    description = "Safe step-by-step arithmetic and linear equation solver (no eval() security risk)."
    commands = ("/solve",)

    def health_check(self) -> Dict[str, Any]:
        return {"module": self.name, "status": "OK", "detail": "ast_math_ready"}

    def handle(self, command: str, args: str, chat_id: str = "default", lang: str = "en") -> str:
        expr = (args or "").strip()
        if not expr:
            return "[TutorSolver] Usage: /solve <expression or ax + b = c>"

        # Re-space operators. `shlex.split` (used by every other module's
        # argument parser) and casual typing both strip the spaces around +/-,
        # so "2x + 3 = 11" arrives as "2x 3 11" and "2x+3=11" as "2x+3=11".
        # Normalising here means the equation is understood however it was typed.
        expr = re.sub(r"\s*([+\-*/=])\s*", r" \1 ", expr)
        expr = re.sub(r"\s+", " ", expr).strip()

        m = re.match(r"^\s*([+-]?\d*(?:\.\d+)?)\s*x\s*([+-]\s*\d+(?:\.\d+)?)?\s*=\s*([+-]?\d+(?:\.\d+)?)\s*$", expr, re.IGNORECASE)
        if m:
            a_str = m.group(1)
            a = 1.0 if a_str in {"", "+"} else (-1.0 if a_str == "-" else float(a_str))
            b = float((m.group(2) or "0").replace(" ", ""))
            c = float(m.group(3))
            if a == 0:
                return "[TutorSolver] Division by zero (a = 0)."
            x = (c - b) / a
            return (
                f"[TutorSolver] Step 1: {a:g}x = {c:g} - ({b:g}) = {c - b:g}\n"
                f"Step 2: x = {c - b:g} / {a:g} = {x:g}"
            )

        # Division form: "x/2 = 7" or "3x/4 = 6" -> x = c * den / num.
        d = re.match(r"^\s*([+-]?\d*(?:\.\d+)?)\s*x\s*/\s*(\d+(?:\.\d+)?)\s*=\s*([+-]?\d+(?:\.\d+)?)\s*$", expr, re.IGNORECASE)
        if d:
            num_s, den_s, c_s = d.groups()
            num = 1.0 if num_s in {"", "+"} else (-1.0 if num_s == "-" else float(num_s))
            den, c = float(den_s), float(c_s)
            if den == 0:
                return "[TutorSolver] Division by zero (denominator = 0)."
            x = c * den / num
            return (
                f"[TutorSolver] Step 1: {num:g}x = {c:g} * {den:g} = {c * den:g}\n"
                f"Step 2: x = {c * den:g} / {num:g} = {x:g}"
            )

        try:
            val = _safe_eval_expr(expr.replace("^", "**"))
            return f"[TutorSolver] {expr} = {val:g}"
        except Exception as exc:
            return f"[TutorSolver] Could not solve '{expr}': {exc}"


def create_module(context: Dict[str, Any]) -> BaseCoreModule:
    return TutorSolverModule(context)
