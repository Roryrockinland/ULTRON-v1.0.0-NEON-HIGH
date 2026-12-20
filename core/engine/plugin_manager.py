import importlib.util
from pathlib import Path
from typing import Dict, Any, List, Optional


class PluginManager:
    """
    Dynamic Python Plugin Auto-Discovery Loader.
    Scans `plugins/*.py` for modules exposing `PLUGIN_META` and `execute(args: str) -> str`.
    """

    def __init__(self, plugins_dir: str = "plugins"):
        self.plugins_dir = Path(plugins_dir)
        self.plugins_dir.mkdir(parents=True, exist_ok=True)
        self.plugins: Dict[str, Any] = {}
        self.reload_plugins()

    def reload_plugins(self) -> List[Dict[str, str]]:
        self.plugins.clear()
        for py_file in sorted(self.plugins_dir.glob("*.py")):
            if py_file.name.startswith("_"):
                continue
            try:
                spec = importlib.util.spec_from_file_location(py_file.stem, str(py_file))
                if spec and spec.loader:
                    mod = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(mod)
                    meta = getattr(mod, "PLUGIN_META", None)
                    exec_fn = getattr(mod, "execute", None)
                    if isinstance(meta, dict) and callable(exec_fn):
                        cmd_name = meta.get("command", py_file.stem).lower().strip()
                        self.plugins[cmd_name] = {
                            "name": meta.get("name", py_file.stem),
                            "command": cmd_name,
                            "description": meta.get("description", "Custom ULTRON plugin"),
                            "execute": exec_fn
                        }
            except Exception:
                continue
        return self.list_plugins()

    def list_plugins(self) -> List[Dict[str, str]]:
        return [
            {
                "name": p["name"],
                "command": p["command"],
                "description": p["description"]
            }
            for p in self.plugins.values()
        ]

    def run_plugin(self, command_name: str, args: str = "") -> Optional[str]:
        plugin = self.plugins.get(command_name.lower().strip())
        if not plugin:
            return None
        try:
            return str(plugin["execute"](args))
        except Exception as exc:
            return f"[PLUGIN ERROR: {command_name}] {exc}"
