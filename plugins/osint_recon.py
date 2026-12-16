import socket

PLUGIN_META = {
    "name": "OSINT Domain & Network Recon",
    "command": "osint",
    "description": "Resolves domain DNS records and checks basic host reachability."
}


def execute(args: str) -> str:
    target = (args or "").strip().replace("https://", "").replace("http://", "").split("/")[0]
    if not target:
        return "[OSINT PLUGIN] Usage: /osint <domain_or_hostname>"
    try:
        ip = socket.gethostbyname(target)
        fqdn = socket.getfqdn(target)
        return f"[OSINT RECON] Target: {target} | Resolved IP: {ip} | FQDN: {fqdn}"
    except Exception as exc:
        return f"[OSINT RECON] Failed to resolve '{target}': {exc}"
