from __future__ import annotations

from dataclasses import dataclass, field
from importlib import import_module
from pathlib import Path
from typing import Any, Dict, List, Optional

CORE_MODULE_REGISTRY: List[str] = [
    "memory_core",
    "window_manager",
    "alarm_watcher",
    "ambient_watch",
    "writing_studio",
    "form_assistant",
    "tutor_solver",
    "screen_recorder",
    "vault_backup",
    "ai_installer",
    "dev_lab",
    "login_assistant",
    "gesture_hub",
    "clap_wake",
    "ocr_reader",
    "game_assist",
    "voice_engine",
    "vision_watch",
    "doctor_lab",
    "updater_lab",
    "file_agent_module",
    "screen_agent_module",
    "input_agent_module",
]


class BaseCoreModule:
    """Unified lifecycle & command contract for all 20 integrated ULTRON core modules."""

    name: str = "base"
    version: str = "1.0.0"
    description: str = "ULTRON integrated core module"
    commands: tuple[str, ...] = ()

    def __init__(self, context: Dict[str, Any]) -> None:
        self.ctx = context
        # Several modules do path arithmetic on `root_dir` (`self.root_dir / "captures"`),
        # so it must be a Path. It used to be whatever the caller passed in, which
        # was a plain string — every such module raised "unsupported operand
        # type(s) for /: 'str' and 'str'" during construction and was silently
        # dropped by the loader, so five of the twenty tools never existed.
        self.root_dir = Path(context["root_dir"])
        self.memory = context["memory"]
        self.guard = context["guard"]
        self.providers = context["providers"]
        self.scanner = context["scanner"]

    def health_check(self) -> Dict[str, Any]:
        return {"module": self.name, "status": "OK", "detail": "ready"}

    def handle(self, command: str, args: str, chat_id: str = "default", lang: str = "en") -> str:
        return f"[{self.name}] Command not implemented: {command} {args}"

    def tick(self) -> Optional[Dict[str, Any]]:
        """Optional lightweight background poller hook (must never block)."""
        return None

    def shutdown(self) -> None:
        pass


@dataclass
class ModuleLoadStatus:
    name: str
    loaded: bool
    commands: tuple[str, ...] = ()
    instance: Optional[BaseCoreModule] = None
    health: Dict[str, Any] = field(default_factory=dict)
    reason: str = "OK"


class CoreModuleLoader:
    """Loads all 20 integrated modules into RouterEngine with zero-crash isolation and command indexing."""

    def __init__(self, context: Dict[str, Any]) -> None:
        self.context = context
        self.statuses: List[ModuleLoadStatus] = []
        self.modules: Dict[str, BaseCoreModule] = {}
        self.command_map: Dict[str, BaseCoreModule] = {}

    def load_all(self) -> List[ModuleLoadStatus]:
        self.statuses.clear()
        self.modules.clear()
        self.command_map.clear()
        self.context["modules"] = self.modules

        for mod_name in CORE_MODULE_REGISTRY:
            try:
                py_mod = import_module(f"core.modules.{mod_name}")
                factory = getattr(py_mod, "create_module")
                instance: BaseCoreModule = factory(self.context)
                # A module's *health probe* must never decide whether the module
                # exists. Previously one raising health_check() dropped the whole
                # tool from the registry, so a diagnostics bug silently removed
                # a feature the user could still have used.
                try:
                    health = instance.health_check()
                except Exception as exc:
                    health = {"status": "DEGRADED", "detail": f"{type(exc).__name__}: {exc}"}
                self.modules[mod_name] = instance
                for cmd in instance.commands:
                    key = cmd.lstrip("/").lower().strip()
                    if key:
                        self.command_map[key] = instance
                self.statuses.append(
                    ModuleLoadStatus(
                        name=mod_name,
                        loaded=True,
                        commands=instance.commands,
                        instance=instance,
                        health=health,
                        reason=str(health.get("detail", "OK")),
                    )
                )
            except Exception as exc:
                self.statuses.append(
                    ModuleLoadStatus(
                        name=mod_name,
                        loaded=False,
                        instance=None,
                        health={"status": "ERROR"},
                        reason=f"{type(exc).__name__}: {exc}",
                    )
                )
        return self.statuses

    def dispatch_command(self, command_name: str, args: str, chat_id: str = "default", lang: str = "en") -> Optional[str]:
        key = command_name.lstrip("/").lower().strip()
        mod = self.command_map.get(key)
        if mod is None:
            return None
        try:
            return str(mod.handle(f"/{key}", args, chat_id=chat_id, lang=lang))
        except Exception as exc:
            return f"[CORE MODULE ERROR: {mod.name}] {exc}"

    def poll_ticks(self) -> List[Dict[str, Any]]:
        events: List[Dict[str, Any]] = []
        for mod in self.modules.values():
            try:
                ev = mod.tick()
                if ev:
                    events.append(ev)
            except Exception:
                continue
        return events

    def shutdown_all(self) -> None:
        for mod in self.modules.values():
            try:
                mod.shutdown()
            except Exception:
                pass
