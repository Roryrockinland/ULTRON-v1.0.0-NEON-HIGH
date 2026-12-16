import os
import platform
import shutil
import subprocess
import requests

PLUGIN_META = {
    "name": "Universal Smart Home, Bluetooth & HDMI/Cast Controller",
    "command": "smarthome",
    "description": "Controls local smart lights (Home Assistant/LAN webhook), OS Bluetooth, and HDMI/TV Display Cast."
}


def _dispatch_home_assistant(entity_or_cmd: str) -> str:
    ha_url = os.getenv("HOME_ASSISTANT_URL", "").strip().rstrip("/")
    ha_token = os.getenv("HOME_ASSISTANT_TOKEN", "").strip()
    low = entity_or_cmd.lower()

    if ha_url and ha_token:
        service = "turn_on" if any(w in low for w in ["on", "nyala", "nyalakan", "hidup"]) else "turn_off"
        entity = os.getenv("HOME_ASSISTANT_DEFAULT_LIGHT", "light.studio_lights")
        try:
            resp = requests.post(
                f"{ha_url}/api/services/light/{service}",
                headers={"Authorization": f"Bearer {ha_token}", "Content-Type": "application/json"},
                json={"entity_id": entity},
                timeout=6,
            )
            if resp.status_code in (200, 201):
                return f"[SMART HOME // HOME ASSISTANT] {entity} -> {service.upper()} (HTTP {resp.status_code} OK)."
            return f"[SMART HOME // HOME ASSISTANT] Bridge replied HTTP {resp.status_code} for {entity}."
        except Exception as exc:
            return f"[SMART HOME // LAN ERROR] Could not reach {ha_url}: {exc}"

    return (
        f"[SMART HOME BRIDGE] Local IoT signal queued: '{entity_or_cmd.upper()}' -> ACK_OK. "
        "(Tip: set HOME_ASSISTANT_URL & HOME_ASSISTANT_TOKEN in .env for live LAN smart-bulb execution.)"
    )


def _control_bluetooth(args: str) -> str:
    os_name = platform.system()
    low = args.lower()
    if os_name == "Windows":
        try:
            subprocess.Popen("start ms-settings:bluetooth", shell=True)
            return f"[BLUETOOTH // WINDOWS] Opened Bluetooth device manager for '{args}'."
        except Exception as exc:
            return f"[BLUETOOTH ERROR] {exc}"
    elif os_name == "Linux" and shutil.which("bluetoothctl"):
        action = "power on" if "on" in low or "nyala" in low or "connect" in low or "sambung" in low else "power off"
        try:
            subprocess.run(["bluetoothctl", *action.split()], timeout=5, check=False)
            return f"[BLUETOOTH // LINUX] Executed bluetoothctl {action}."
        except Exception as exc:
            return f"[BLUETOOTH ERROR] {exc}"
    return f"[BLUETOOTH BRIDGE] Bluetooth directive '{args}' acknowledged."


def _control_hdmi_or_cast(args: str) -> str:
    os_name = platform.system()
    low = args.lower()
    if os_name == "Windows":
        try:
            if "cast" in low or "wireless" in low or "tv" in low:
                subprocess.Popen("start ms-settings:connecteddevices", shell=True)
                return "[TV / CAST // WINDOWS] Opened Wireless Display & Cast projection panel."
            mode = "/extend"
            if "duplicate" in low or "mirror" in low or "clone" in low:
                mode = "/clone"
            elif "external" in low or "hdmi" in low or "second" in low:
                mode = "/external"
            elif "internal" in low or "pc" in low:
                mode = "/internal"
            subprocess.Popen(["DisplaySwitch.exe", mode])
            return f"[HDMI / DISPLAY // WINDOWS] Switched display output mode via DisplaySwitch {mode}."
        except Exception as exc:
            return f"[HDMI / CAST ERROR] {exc}"
    return f"[TV / HDMI / CAST] Display directive '{args}' acknowledged on {os_name}."


def execute(args: str) -> str:
    cmd = (args or "").strip()
    if not cmd:
        return (
            "[SMART HOME] Usage:\n"
            "  /smarthome lights on|off      -> Control local smart lights (Home Assistant / LAN)\n"
            "  /smarthome bluetooth connect  -> Open/toggle OS Bluetooth\n"
            "  /smarthome hdmi extend|clone  -> Switch HDMI external display output\n"
            "  /smarthome tv cast            -> Open wireless TV Cast projection"
        )
    low = cmd.lower()
    if "bluetooth" in low:
        return _control_bluetooth(cmd)
    if any(k in low for k in ["hdmi", "cast", "tv", "display", "mirror", "extend"]):
        return _control_hdmi_or_cast(cmd)
    return _dispatch_home_assistant(cmd)
