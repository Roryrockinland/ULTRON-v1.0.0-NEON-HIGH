"""
Remote control channel: let the CONNECTED AI drive ULTRON's own tools.

ULTRON already sends a tool catalogue to the model and executes tags it
returns (see tool_invoker). That works, but it is one-shot: the model emits a
tag, ULTRON runs it, and the model sees the result only in the next reply.

This module adds the missing piece - a bounded agent loop:

    user asks -> model returns a plan of actions -> ULTRON executes them
    -> results are fed BACK to the model -> model produces the final answer.

That is what "ULTRON can be controlled by the AI it is connected to" means in
practice: the model is allowed to decide which of ULTRON's capabilities to
invoke, in what order, and to reason over the outcome.

Safety rules, non-negotiable:
  * Only actions in `ACTION_ALLOWLIST` can be driven remotely. They are all
    read-only or additive; nothing destructive (delete, shutdown, format,
    registry, arbitrary shell) is reachable through this channel.
  * At most `max_steps` rounds. A looping model stops instead of spinning.
  * Every action result is passed to the caller for logging.
  * If no provider is configured, `is_available()` is False and the router
    simply does not use this path - the offline library keeps working.
"""

from __future__ import annotations

import json
import re
from typing import Any, Callable, Dict, List, Optional

# Actions the remote model may invoke. Each maps to a callable supplied by the
# router, so this module never imports the PC-control layer directly.
ACTION_ALLOWLIST = {
    "open_app": "Open an installed application by name.",
    "open_url": "Open a URL or website in the default browser.",
    "search_web": "Search the web for a query and return links/titles.",
    "screenshot": "Capture the screen to captures/shots.",
    "system_status": "Read CPU/RAM/disk/network telemetry.",
    "list_windows": "List currently open application windows.",
    "read_clipboard": "Read the current clipboard text.",
    "set_volume": "Set or change the system volume (percent).",
    "media": "Control media playback: play_pause, next, prev, stop.",
    "learn_fact": "Store a verified fact in ULTRON's long-term memory.",
    "solve_math": "Solve an arithmetic/algebra expression.",
    "time_now": "Read the local date and time.",
}

MAX_STEPS_DEFAULT = 3

# The model is asked to emit a JSON array of actions between these fences.
_ACTIONS_FENCE = re.compile(r"```ultron_actions\s*([\s\S]*?)```", re.IGNORECASE)


def action_spec_prompt() -> str:
    """Prompt block teaching the connected model the remote-control protocol."""
    lines = [
        "REMOTE CONTROL PROTOCOL (you may drive ULTRON directly):",
        "When a request needs live machine state or a real action, you may emit a fenced block",
        "```ultron_actions",
        '[{"action": "<name>", "args": {...}}]',
        "```",
        "ULTRON executes the listed actions in order and sends you the results, then you answer.",
        "Use at most 3 actions per block. Available actions:",
    ]
    for name, desc in ACTION_ALLOWLIST.items():
        lines.append(f"  - {name}: {desc}")
    lines.append(
        "Never invent an action outside this list. Destructive operations are intentionally "
        "not reachable this way; tell the user to run those themselves."
    )
    return "\n".join(lines)


def parse_actions(text: str) -> List[Dict[str, Any]]:
    """Extract a validated action list from a model reply."""
    if not text:
        return []
    match = _ACTIONS_FENCE.search(text)
    if not match:
        return []
    raw = match.group(1).strip()
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return []
    if isinstance(data, dict):
        data = [data]
    if not isinstance(data, list):
        return []
    actions: List[Dict[str, Any]] = []
    for item in data[:MAX_STEPS_DEFAULT]:
        if not isinstance(item, dict):
            continue
        name = str(item.get("action", "")).strip()
        if name not in ACTION_ALLOWLIST:
            continue
        args = item.get("args") or {}
        if not isinstance(args, dict):
            args = {"value": args}
        actions.append({"action": name, "args": args})
    return actions


def strip_action_blocks(text: str) -> str:
    """Remove the protocol block so it never leaks into the user-facing reply."""
    return _ACTIONS_FENCE.sub("", text or "").strip()


class RemoteController:
    """
    Executes allow-listed actions on behalf of the connected model.

    `handlers` maps action name -> callable(args: dict) -> str. Missing handlers
    are reported as "unavailable" rather than raising, so a partially wired
    install still works.
    """

    def __init__(self, handlers: Dict[str, Callable[[Dict[str, Any]], str]],
                 max_steps: int = MAX_STEPS_DEFAULT) -> None:
        self.handlers = {k: v for k, v in handlers.items() if k in ACTION_ALLOWLIST and callable(v)}
        self.max_steps = max(1, min(6, int(max_steps)))

    def is_available(self) -> bool:
        return bool(self.handlers)

    def run(self, actions: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        results: List[Dict[str, Any]] = []
        for item in actions[: self.max_steps]:
            name = item.get("action")
            args = item.get("args") or {}
            handler = self.handlers.get(name)
            if handler is None:
                results.append({"action": name, "ok": False, "output": "unavailable in this install"})
                continue
            try:
                output = handler(args)
                results.append({"action": name, "ok": True, "output": str(output)[:1500]})
            except Exception as exc:  # never let a tool crash the turn
                results.append({"action": name, "ok": False, "output": f"{type(exc).__name__}: {exc}"})
        return results

    @staticmethod
    def format_results(results: List[Dict[str, Any]]) -> str:
        if not results:
            return ""
        lines = ["[ULTRON ACTION RESULTS]"]
        for r in results:
            flag = "OK" if r["ok"] else "FAILED"
            lines.append(f"- {r['action']} ({flag}): {r['output']}")
        return "\n".join(lines)
